"""
UniMemory Database Engine
=========================
Manages explicit SQLite connection modes, WAL pragma enforcement,
versioned schema migrations, atomic transactions, diagnostics, and FTS5 sync.
"""

from __future__ import annotations

import hashlib
import os
import sqlite3
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from enum import Enum
from pathlib import Path
from typing import Any

from unimemory.config import BRAIN_MEMORY_DB, PRAGMAS
from unimemory.exceptions import (
    DatabaseCorruptionError,
    DatabaseLockError,
    DatabaseMigrationError,
    DatabasePermissionError,
    DatabaseSchemaError,
    UniMemoryDatabaseError,
)


class ConnectionMode(str, Enum):
    """Explicit database connection modes (no silent read-only fallback)."""

    READ_WRITE = "read_write"
    READ_ONLY = "read_only"


def classify_sqlite_error(exc: Exception, context: str = "") -> UniMemoryDatabaseError:
    """Maps raw sqlite3/OS errors to an explicit UniMemory database exception."""
    msg = str(exc).lower()
    prefix = f"{context}: " if context else ""
    if isinstance(exc, PermissionError) or any(
        token in msg for token in ("readonly", "read-only", "permission denied", "unable to open database file")
    ):
        return DatabasePermissionError(f"{prefix}{exc}")
    if any(token in msg for token in ("locked", "busy")):
        return DatabaseLockError(f"{prefix}{exc}")
    if any(token in msg for token in ("malformed", "corrupt", "not a database", "disk i/o error")):
        return DatabaseCorruptionError(f"{prefix}{exc}")
    return UniMemoryDatabaseError(f"{prefix}{exc}")


def get_db_connection(
    db_path: Path | None = None,
    read_only: bool = False,
    mode: ConnectionMode | None = None,
) -> sqlite3.Connection:
    """
    Opens a SQLite connection in an explicit READ_WRITE or READ_ONLY mode.
    Never silently falls back from READ_WRITE to READ_ONLY.
    """
    effective_mode = mode if mode is not None else (ConnectionMode.READ_ONLY if read_only else ConnectionMode.READ_WRITE)
    target_path = Path(db_path) if db_path else BRAIN_MEMORY_DB

    if effective_mode == ConnectionMode.READ_ONLY:
        if not target_path.exists():
            raise DatabasePermissionError(f"Read-only database target does not exist: {target_path}")
        try:
            uri_str = f"{target_path.resolve().as_uri()}?mode=ro"
            conn = sqlite3.connect(uri_str, uri=True, timeout=10.0)
        except (sqlite3.Error, OSError) as exc:
            raise classify_sqlite_error(exc, f"Failed to open READ_ONLY connection to {target_path}") from exc
    else:
        if target_path.exists() and not os.access(target_path, os.W_OK):
            raise DatabasePermissionError(f"READ_WRITE target is not writable: {target_path}")
        try:
            target_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(str(target_path), timeout=10.0)
        except (sqlite3.Error, OSError) as exc:
            raise classify_sqlite_error(exc, f"Failed to open READ_WRITE connection to {target_path}") from exc

    conn.row_factory = sqlite3.Row

    # Apply performance & integrity pragmas without silent swallowing
    cur = conn.cursor()
    for pragma_name, pragma_val in PRAGMAS.items():
        if effective_mode == ConnectionMode.READ_ONLY and pragma_name in ("journal_mode", "synchronous"):
            continue
        try:
            cur.execute(f"PRAGMA {pragma_name} = {pragma_val};")
        except sqlite3.Error as exc:
            conn.close()
            mapped = classify_sqlite_error(exc, f"PRAGMA {pragma_name}={pragma_val} failed")
            if type(mapped) is UniMemoryDatabaseError:
                raise DatabaseSchemaError(f"PRAGMA {pragma_name}={pragma_val} failed: {exc}") from exc
            raise mapped from exc

    # Verify writeability explicitly in READ_WRITE mode when database already exists
    if effective_mode == ConnectionMode.READ_WRITE:
        try:
            cur.execute("PRAGMA query_only;")
            row = cur.fetchone()
            if row and int(row[0]) == 1:
                conn.close()
                raise DatabasePermissionError(f"Database opened in query_only mode despite READ_WRITE request: {target_path}")
        except sqlite3.Error as exc:
            conn.close()
            raise classify_sqlite_error(exc, "Failed to verify READ_WRITE query_only state") from exc

    return conn


@contextmanager
def db_transaction(conn: sqlite3.Connection, immediate: bool = True) -> Iterator[sqlite3.Connection]:
    """
    Explicit atomic transaction context manager.
    Commits on clean exit and rolls back deterministically on any exception.
    """
    started_here = not conn.in_transaction
    try:
        if started_here:
            conn.execute("BEGIN IMMEDIATE;" if immediate else "BEGIN;")
        yield conn
        if started_here and conn.in_transaction:
            conn.commit()
    except Exception:
        if started_here and conn.in_transaction:
            conn.rollback()
        raise


def upsert_fts_entry(
    conn: sqlite3.Connection,
    *,
    doc_id: str,
    tier_name: str,
    entity_key: str,
    content_text: str,
    project: str,
) -> None:
    """Deterministically replaces a single document entry in memory_fts."""
    conn.execute("DELETE FROM memory_fts WHERE doc_id = ? AND tier_name = ?", (doc_id, tier_name))
    conn.execute(
        """
        INSERT INTO memory_fts (doc_id, tier_name, entity_key, content_text, project)
        VALUES (?, ?, ?, ?, ?)
        """,
        (doc_id, tier_name, entity_key, content_text, project),
    )


def delete_fts_entry(
    conn: sqlite3.Connection,
    *,
    doc_id: str,
    tier_name: str | None = None,
) -> None:
    """Removes a document entry from memory_fts."""
    if tier_name is not None:
        conn.execute("DELETE FROM memory_fts WHERE doc_id = ? AND tier_name = ?", (doc_id, tier_name))
    else:
        conn.execute("DELETE FROM memory_fts WHERE doc_id = ?", (doc_id,))


def _migration_v1_core_schema(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        -- Tier 1: Working Context Memory
        CREATE TABLE IF NOT EXISTS working_context (
            key TEXT PRIMARY KEY,
            value_json TEXT NOT NULL,
            project_scope TEXT NOT NULL DEFAULT 'GLOBAL',
            priority INTEGER NOT NULL DEFAULT 1,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            expires_at DATETIME
        );

        -- Tier 2: Episodic Memory & Failure Reflections (Law-STARK)
        CREATE TABLE IF NOT EXISTS episodic_ledger (
            episode_id TEXT PRIMARY KEY,
            project TEXT NOT NULL,
            goal TEXT NOT NULL,
            steps_json TEXT NOT NULL,
            errors_json TEXT NOT NULL,
            root_cause_lesson TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'SUCCESS',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        -- Tier 3: Bi-Temporal Semantic Knowledge Graph
        CREATE TABLE IF NOT EXISTS semantic_triplets (
            fact_id TEXT PRIMARY KEY,
            subject TEXT NOT NULL,
            predicate TEXT NOT NULL,
            object TEXT NOT NULL,
            confidence REAL NOT NULL DEFAULT 1.0,
            valid_from DATETIME DEFAULT CURRENT_TIMESTAMP,
            valid_to DATETIME,
            is_current INTEGER NOT NULL DEFAULT 1
        );

        -- Tier 4: Codebase Symbols & AST Map (Zero-Guess VFS)
        CREATE TABLE IF NOT EXISTS codebase_symbols_vfs (
            symbol_id INTEGER PRIMARY KEY AUTOINCREMENT,
            project TEXT NOT NULL,
            symbol_name TEXT NOT NULL,
            symbol_type TEXT NOT NULL,
            file_path TEXT NOT NULL,
            line_number INTEGER NOT NULL,
            doc_summary TEXT,
            symbol_hash TEXT,
            indexed_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(project, symbol_name, file_path, line_number)
        );

        -- Tier 0: Sovereign Cognitive Beacons (Living Mission Anchor & Anti-Drift Sentinel)
        CREATE TABLE IF NOT EXISTS cognitive_beacons (
            beacon_id TEXT PRIMARY KEY,
            mission_name TEXT NOT NULL,
            parent_goal TEXT NOT NULL,
            active_milestone TEXT NOT NULL,
            in_scope_paths_json TEXT NOT NULL,
            forbidden_domains_json TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );

        -- Unified SQLite FTS5 Full-Text Index
        CREATE VIRTUAL TABLE IF NOT EXISTS memory_fts USING fts5(
            doc_id,
            tier_name,
            entity_key,
            content_text,
            project,
            tokenize = 'porter unicode61'
        );

        -- Indexes for fast lookups
        CREATE INDEX IF NOT EXISTS idx_symbols_name ON codebase_symbols_vfs(symbol_name);
        CREATE INDEX IF NOT EXISTS idx_symbols_project ON codebase_symbols_vfs(project);
        CREATE INDEX IF NOT EXISTS idx_triplets_subject ON semantic_triplets(subject, is_current);
        CREATE INDEX IF NOT EXISTS idx_triplets_object ON semantic_triplets(object, is_current);
        CREATE INDEX IF NOT EXISTS idx_episodic_project ON episodic_ledger(project, status);
        CREATE UNIQUE INDEX IF NOT EXISTS idx_active_beacon ON cognitive_beacons(status) WHERE status = 'ACTIVE';
    """)


def _migration_v2_vfs_generations(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS vfs_scan_generations (
            generation_id TEXT PRIMARY KEY,
            project TEXT NOT NULL,
            root_path TEXT NOT NULL,
            status TEXT NOT NULL,
            files_seen INTEGER NOT NULL DEFAULT 0,
            max_files_limit INTEGER NOT NULL DEFAULT 0,
            truncated INTEGER NOT NULL DEFAULT 0,
            started_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            finished_at DATETIME
        );
        CREATE INDEX IF NOT EXISTS idx_vfs_gen_project ON vfs_scan_generations(project, started_at);
    """)


def _migration_v3_bitemporal_and_aliases(conn: sqlite3.Connection) -> None:
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(semantic_triplets)").fetchall()}
    if "tx_from" not in cols:
        conn.execute("ALTER TABLE semantic_triplets ADD COLUMN tx_from DATETIME;")
    if "tx_to" not in cols:
        conn.execute("ALTER TABLE semantic_triplets ADD COLUMN tx_to DATETIME;")
    if "provenance" not in cols:
        conn.execute("ALTER TABLE semantic_triplets ADD COLUMN provenance TEXT NOT NULL DEFAULT 'system';")
    if "authority" not in cols:
        conn.execute("ALTER TABLE semantic_triplets ADD COLUMN authority TEXT NOT NULL DEFAULT 'agent';")

    conn.execute("UPDATE semantic_triplets SET tx_from = COALESCE(tx_from, valid_from) WHERE tx_from IS NULL;")
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS entity_aliases (
            alias TEXT PRIMARY KEY,
            canonical_entity TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_entity_aliases_canonical ON entity_aliases(canonical_entity);
        CREATE INDEX IF NOT EXISTS idx_triplets_tx ON semantic_triplets(tx_from, tx_to);
        CREATE INDEX IF NOT EXISTS idx_triplets_valid ON semantic_triplets(valid_from, valid_to);
    """)


def _migration_v4_phase3_memory_intelligence(conn: sqlite3.Connection) -> None:
    # 1. Tier 5: Procedural Invariants
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS procedural_invariants (
            rule_id TEXT PRIMARY KEY,
            project_scope TEXT NOT NULL DEFAULT 'GLOBAL',
            category TEXT NOT NULL,
            title TEXT NOT NULL,
            rule_text TEXT NOT NULL,
            authority TEXT NOT NULL DEFAULT 'agent',
            provenance TEXT NOT NULL DEFAULT 'system',
            impact_level TEXT NOT NULL DEFAULT 'MEDIUM',
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            approved_by TEXT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_proc_scope_status ON procedural_invariants(project_scope, status);

        CREATE TABLE IF NOT EXISTS memory_consolidation_log (
            consolidation_id TEXT PRIMARY KEY,
            source_signature TEXT UNIQUE NOT NULL,
            target_type TEXT NOT NULL,
            target_id TEXT NOT NULL,
            evidence_count INTEGER NOT NULL DEFAULT 1,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
    """)

    # 2. Episodic ledger recurrence & effectiveness columns
    ep_cols = {r["name"] for r in conn.execute("PRAGMA table_info(episodic_ledger)").fetchall()}
    if "failure_signature" not in ep_cols:
        conn.execute("ALTER TABLE episodic_ledger ADD COLUMN failure_signature TEXT;")
    if "effectiveness_score" not in ep_cols:
        conn.execute("ALTER TABLE episodic_ledger ADD COLUMN effectiveness_score REAL NOT NULL DEFAULT 0.0;")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_episodic_sig ON episodic_ledger(failure_signature);")

    # 3. Working context composite (project_scope, key) primary key + memory_class
    wc_cols = {r["name"] for r in conn.execute("PRAGMA table_info(working_context)").fetchall()}
    if "memory_class" not in wc_cols:
        conn.executescript("""
            CREATE TABLE working_context_v4 (
                key TEXT NOT NULL,
                value_json TEXT NOT NULL,
                project_scope TEXT NOT NULL DEFAULT 'GLOBAL',
                priority INTEGER NOT NULL DEFAULT 1,
                memory_class TEXT NOT NULL DEFAULT 'SESSION',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                expires_at DATETIME,
                PRIMARY KEY (project_scope, key)
            );
            INSERT OR REPLACE INTO working_context_v4 (key, value_json, project_scope, priority, memory_class, created_at, expires_at)
            SELECT key, value_json, project_scope, priority, 'SESSION', created_at, expires_at
            FROM working_context;
            DROP TABLE working_context;
            ALTER TABLE working_context_v4 RENAME TO working_context;
            CREATE INDEX IF NOT EXISTS idx_working_scope_exp ON working_context(project_scope, expires_at);
        """)


def _migration_v5_approval_audit_and_revocations(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS procedural_approval_audit (
            audit_id TEXT PRIMARY KEY,
            rule_id TEXT NOT NULL,
            approver_id TEXT NOT NULL,
            nonce TEXT UNIQUE NOT NULL,
            auth_source TEXT NOT NULL,
            provenance TEXT NOT NULL,
            signature_hash TEXT NOT NULL,
            approved_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_proc_audit_rule ON procedural_approval_audit(rule_id, approved_at);")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS procedural_revoked_approvers (
            approver_id TEXT PRIMARY KEY,
            revoked_reason TEXT NOT NULL DEFAULT 'policy_revocation',
            revoked_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
    """)
    conn.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_proc_audit_no_update
        BEFORE UPDATE ON procedural_approval_audit
        BEGIN
            SELECT RAISE(ABORT, 'procedural_approval_audit is append-only and immutable');
        END;
    """)
    conn.execute("""
        CREATE TRIGGER IF NOT EXISTS trg_proc_audit_no_delete
        BEFORE DELETE ON procedural_approval_audit
        BEGIN
            SELECT RAISE(ABORT, 'procedural_approval_audit is append-only and immutable');
        END;
    """)


MIGRATIONS: list[tuple[int, str, Callable[[sqlite3.Connection], None]]] = [
    (1, "core_schema_and_fts5", _migration_v1_core_schema),
    (2, "vfs_scan_generations", _migration_v2_vfs_generations),
    (3, "bitemporal_and_entity_aliases", _migration_v3_bitemporal_and_aliases),
    (4, "phase3_memory_intelligence", _migration_v4_phase3_memory_intelligence),
    (5, "approval_audit_and_revocations", _migration_v5_approval_audit_and_revocations),
]


def _ensure_migrations_table(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            checksum TEXT NOT NULL,
            applied_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
    """)


def get_schema_version(conn: sqlite3.Connection) -> int:
    """Returns the highest applied schema migration version, or 0 if uninitialized."""
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='schema_migrations'"
    ).fetchone()
    if not row:
        return 0
    ver_row = conn.execute("SELECT COALESCE(MAX(version), 0) FROM schema_migrations").fetchone()
    return int(ver_row[0]) if ver_row else 0


def run_migrations(conn: sqlite3.Connection) -> list[int]:
    """Applies all pending versioned schema migrations idempotently and returns newly applied versions."""
    _ensure_migrations_table(conn)
    applied_rows = conn.execute("SELECT version, checksum FROM schema_migrations").fetchall()
    applied = {int(r["version"]): str(r["checksum"]) for r in applied_rows}
    newly_applied: list[int] = []

    for version, name, fn in MIGRATIONS:
        checksum = hashlib.sha256(f"{version}:{name}".encode()).hexdigest()[:16]
        if version in applied:
            if applied[version] != checksum:
                raise DatabaseMigrationError(
                    f"Migration checksum mismatch for v{version} ({name}): expected {checksum}, got {applied[version]}"
                )
            continue
        try:
            with db_transaction(conn, immediate=True):
                fn(conn)
                conn.execute(
                    "INSERT INTO schema_migrations (version, name, checksum) VALUES (?, ?, ?)",
                    (version, name, checksum),
                )
            newly_applied.append(version)
        except Exception as exc:
            raise DatabaseMigrationError(f"Failed applying migration v{version} ({name}): {exc}") from exc

    return newly_applied


def run_integrity_diagnostics(conn: sqlite3.Connection) -> dict[str, Any]:
    """Runs SQLite quick_check, journal_mode, schema_version, and FTS5 table verification."""
    try:
        quick_rows = [r[0] for r in conn.execute("PRAGMA quick_check;").fetchall()]
        journal_mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        foreign_keys = int(conn.execute("PRAGMA foreign_keys;").fetchone()[0])
        schema_version = get_schema_version(conn)
        fts_exists = bool(
            conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='memory_fts'").fetchone()
        )
        return {
            "quick_check": quick_rows,
            "integrity_ok": quick_rows == ["ok"],
            "journal_mode": str(journal_mode),
            "foreign_keys": foreign_keys,
            "schema_version": schema_version,
            "fts_present": fts_exists,
        }
    except sqlite3.Error as exc:
        raise classify_sqlite_error(exc, "Integrity diagnostics failed") from exc


def backup_database(source_path: Path, backup_path: Path) -> dict[str, Any]:
    """Creates a consistent SQLite online backup and verifies PRAGMA quick_check on the backup."""
    src = Path(source_path)
    dst = Path(backup_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    src_conn = get_db_connection(src, mode=ConnectionMode.READ_ONLY)
    dst_conn = sqlite3.connect(str(dst), timeout=10.0)
    try:
        src_conn.backup(dst_conn)
        dst_conn.commit()
        check = [r[0] for r in dst_conn.execute("PRAGMA quick_check;").fetchall()]
        if check != ["ok"]:
            raise DatabaseCorruptionError(f"Backup quick_check failed: {check}")
        return {"status": "OK", "backup_path": str(dst), "integrity_ok": True, "size_bytes": dst.stat().st_size}
    finally:
        dst_conn.close()
        src_conn.close()


def restore_database(backup_path: Path, dest_path: Path) -> dict[str, Any]:
    """Verifies backup integrity and restores it into dest_path via SQLite online backup API."""
    bkp = Path(backup_path)
    dst = Path(dest_path)
    bkp_conn = get_db_connection(bkp, mode=ConnectionMode.READ_ONLY)
    try:
        check = [r[0] for r in bkp_conn.execute("PRAGMA quick_check;").fetchall()]
        if check != ["ok"]:
            raise DatabaseCorruptionError(f"Cannot restore corrupted backup {bkp}: {check}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst_conn = sqlite3.connect(str(dst), timeout=10.0)
        try:
            bkp_conn.backup(dst_conn)
            dst_conn.commit()
        finally:
            dst_conn.close()
        return {"status": "RESTORED", "dest_path": str(dst), "integrity_ok": True}
    finally:
        bkp_conn.close()


def init_db(db_path: Path | None = None) -> sqlite3.Connection:
    """Initializes tables, indexes, versioned migrations, and FTS5 virtual search structures."""
    conn = get_db_connection(db_path, mode=ConnectionMode.READ_WRITE)
    run_migrations(conn)
    return conn
