"""
UniMemory Database Engine
=========================
Manages explicit SQLite connection modes, WAL pragma enforcement,
versioned schema migrations, atomic transactions, diagnostics, and FTS5 sync.
"""

from __future__ import annotations

import hashlib
import os
import random
import sqlite3
import time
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
            wal_path = Path(f"{target_path}-wal")
            has_live_wal = wal_path.exists() and wal_path.stat().st_size > 0
            q_params = "mode=ro" if has_live_wal else "mode=ro&immutable=1"
            uri_str = f"{target_path.resolve().as_uri()}?{q_params}"
            conn = sqlite3.connect(uri_str, uri=True, timeout=10.0, check_same_thread=False)
        except (sqlite3.Error, OSError) as exc:
            raise classify_sqlite_error(exc, f"Failed to open READ_ONLY connection to {target_path}") from exc
    else:
        if target_path.exists() and not os.access(target_path, os.W_OK):
            raise DatabasePermissionError(f"READ_WRITE target is not writable: {target_path}")
        try:
            target_path.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(str(target_path), timeout=10.0, check_same_thread=False)
        except (sqlite3.Error, OSError) as exc:
            raise classify_sqlite_error(exc, f"Failed to open READ_WRITE connection to {target_path}") from exc

    conn.row_factory = sqlite3.Row

    # Apply busy_timeout first so subsequent WAL/schema pragmas wait cleanly on contention
    cur = conn.cursor()
    cur.execute("PRAGMA busy_timeout = 5000;")
    for pragma_name, pragma_val in PRAGMAS.items():
        if effective_mode == ConnectionMode.READ_ONLY and pragma_name in ("journal_mode", "synchronous"):
            continue
        for attempt in range(3):
            try:
                cur.execute(f"PRAGMA {pragma_name} = {pragma_val};")
                break
            except sqlite3.Error as exc:
                msg = str(exc).lower()
                if attempt < 2 and ("locked" in msg or "busy" in msg):
                    time.sleep(0.05 * (attempt + 1) + random.uniform(0.0, 0.03))
                    continue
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
            begin_sql = "BEGIN IMMEDIATE;" if immediate else "BEGIN;"
            for attempt in range(15):
                try:
                    conn.execute(begin_sql)
                    break
                except sqlite3.OperationalError as exc:
                    msg = str(exc).lower()
                    if attempt < 14 and ("locked" in msg or "busy" in msg):
                        time.sleep(min(0.5, 0.05 * (attempt + 1)) + random.uniform(0.0, 0.03))
                        continue
                    raise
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


def upsert_fts_entry_fast(
    conn: sqlite3.Connection,
    doc_id: str,
    tier_name: str,
    entity_key: str,
    content_text: str,
    project: str,
    *,
    seq_order: int = 0,
    step_index: int = 0,
    created_at: str = "",
    content_sha256: str = "",
    summary: str = "",
) -> bool:
    """
    O(1) FTS5 upsert backed by `prompt_timeline`:
    - Skips in O(1) when `content_sha256` matches the stored watermark.
    - Deletes prior FTS5 row by `rowid` in O(1) when `fts_rowid is not None`.
    - Captures `cur.lastrowid` into `prompt_timeline` after insert.
    Returns True if memory_fts was inserted/updated, False if skipped.
    """
    effective_sha = content_sha256 or hashlib.sha256(
        f"{entity_key}\0{project}\0{content_text}".encode("utf-8")
    ).hexdigest()

    row = conn.execute(
        "SELECT content_sha256, fts_rowid FROM prompt_timeline WHERE doc_id = ? AND tier_name = ?",
        (doc_id, tier_name),
    ).fetchone()

    if row is not None and row["content_sha256"] and row["content_sha256"] == effective_sha:
        return False

    if row is not None:
        old_rowid = row["fts_rowid"]
        if old_rowid is not None:
            conn.execute("DELETE FROM memory_fts WHERE rowid = ?", (old_rowid,))
        else:
            conn.execute(
                "DELETE FROM memory_fts WHERE doc_id = ? AND tier_name = ?",
                (doc_id, tier_name),
            )

    cur = conn.execute(
        """
        INSERT INTO memory_fts (doc_id, tier_name, entity_key, content_text, project)
        VALUES (?, ?, ?, ?, ?)
        """,
        (doc_id, tier_name, entity_key, content_text, project),
    )
    new_rowid = cur.lastrowid

    conn.execute(
        """
        INSERT INTO prompt_timeline (
            doc_id, tier_name, entity_key, project,
            seq_order, step_index, created_at, content_sha256, summary, fts_rowid
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(doc_id, tier_name) DO UPDATE SET
            entity_key = excluded.entity_key,
            project = excluded.project,
            seq_order = excluded.seq_order,
            step_index = excluded.step_index,
            created_at = excluded.created_at,
            content_sha256 = excluded.content_sha256,
            summary = excluded.summary,
            fts_rowid = excluded.fts_rowid
        """,
        (
            doc_id,
            tier_name,
            entity_key,
            project,
            seq_order,
            step_index,
            created_at,
            effective_sha,
            summary[:120],
            new_rowid,
        ),
    )
    return True


def delete_fts_entry(
    conn: sqlite3.Connection,
    doc_id: str,
    tier_name: str | None = None,
) -> None:
    """Removes a document entry from both memory_fts and prompt_timeline atomically."""
    if tier_name is not None:
        conn.execute("DELETE FROM memory_fts WHERE doc_id = ? AND tier_name = ?", (doc_id, tier_name))
        conn.execute("DELETE FROM prompt_timeline WHERE doc_id = ? AND tier_name = ?", (doc_id, tier_name))
    else:
        conn.execute("DELETE FROM memory_fts WHERE doc_id = ?", (doc_id,))
        conn.execute("DELETE FROM prompt_timeline WHERE doc_id = ?", (doc_id,))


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


def _migration_v6_um_pie_project_intelligence(conn: sqlite3.Connection) -> None:
    """UM-PIE: Project source registry, versioned project knowledge, conflicts, and runs."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS project_sources (
            source_id TEXT PRIMARY KEY,
            project_scope TEXT NOT NULL,
            source_type TEXT NOT NULL,
            relative_path TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            source_version TEXT NOT NULL DEFAULT '1.0',
            authority_level TEXT NOT NULL DEFAULT 'PROPOSAL',
            parser_version TEXT NOT NULL DEFAULT '1.0.0',
            status TEXT NOT NULL DEFAULT 'ACTIVE',
            error_message TEXT NOT NULL DEFAULT '',
            first_seen_at TEXT NOT NULL,
            last_seen_at TEXT NOT NULL,
            last_processed_at TEXT NOT NULL,
            deleted_at TEXT
        );
    """)
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS idx_proj_src_scope_path ON project_sources(project_scope, relative_path);")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS project_knowledge (
            knowledge_id TEXT PRIMARY KEY,
            project_scope TEXT NOT NULL,
            entity_type TEXT NOT NULL,
            canonical_name TEXT NOT NULL,
            description TEXT NOT NULL,
            source_id TEXT NOT NULL,
            source_section TEXT NOT NULL DEFAULT '',
            extraction_method TEXT NOT NULL DEFAULT 'deterministic',
            confidence REAL NOT NULL DEFAULT 1.0,
            plan_status TEXT NOT NULL DEFAULT 'PROPOSED',
            implementation_status TEXT NOT NULL DEFAULT 'NOT_STARTED',
            verification_status TEXT NOT NULL DEFAULT 'NOT_VERIFIED',
            deployment_status TEXT NOT NULL DEFAULT 'NOT_DEPLOYED',
            revision INTEGER NOT NULL DEFAULT 1,
            superseded_by TEXT,
            valid_from TEXT NOT NULL,
            valid_to TEXT,
            is_current INTEGER NOT NULL DEFAULT 1,
            tx_from TEXT NOT NULL,
            tx_to TEXT,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            FOREIGN KEY (source_id) REFERENCES project_sources(source_id)
        );
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_pk_scope_current ON project_knowledge(project_scope, is_current);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_pk_scope_name ON project_knowledge(project_scope, canonical_name);")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS project_conflicts (
            conflict_id TEXT PRIMARY KEY,
            project_scope TEXT NOT NULL,
            entity_name TEXT NOT NULL,
            conflict_type TEXT NOT NULL,
            existing_knowledge_id TEXT NOT NULL,
            incoming_knowledge_id TEXT NOT NULL,
            existing_source_id TEXT NOT NULL,
            incoming_source_id TEXT NOT NULL,
            details TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'OPEN',
            resolution_note TEXT NOT NULL DEFAULT '',
            resolved_by TEXT,
            created_at TEXT NOT NULL,
            resolved_at TEXT
        );
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_pconf_scope_status ON project_conflicts(project_scope, status);")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS project_processing_runs (
            run_id TEXT PRIMARY KEY,
            project_scope TEXT NOT NULL,
            project_root TEXT NOT NULL,
            status TEXT NOT NULL,
            discovered_count INTEGER NOT NULL DEFAULT 0,
            changed_count INTEGER NOT NULL DEFAULT 0,
            extracted_count INTEGER NOT NULL DEFAULT 0,
            conflict_count INTEGER NOT NULL DEFAULT 0,
            error_count INTEGER NOT NULL DEFAULT 0,
            started_at TEXT NOT NULL,
            completed_at TEXT,
            error_message TEXT NOT NULL DEFAULT ''
        );
    """)


def _migration_v7_upis_phase1_immutability(conn: sqlite3.Connection) -> None:
    """UPIS Phase 1: Immutable document version history & bitemporal index."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS project_source_versions (
            version_id TEXT PRIMARY KEY,
            source_id TEXT NOT NULL,
            project_scope TEXT NOT NULL,
            relative_path TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            source_version TEXT NOT NULL DEFAULT '1.0',
            authority_level TEXT NOT NULL DEFAULT 'PROPOSAL',
            parser_version TEXT NOT NULL DEFAULT '1.0.0',
            supersedes_version_id TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (source_id) REFERENCES project_sources(source_id)
        );
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_psv_source_created ON project_source_versions(source_id, created_at);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_psv_scope_path ON project_source_versions(project_scope, relative_path);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_pk_bitemporal ON project_knowledge(project_scope, valid_from, valid_to, tx_from, tx_to);")

    # Backfill existing project_sources into immutable project_source_versions
    existing = conn.execute("SELECT * FROM project_sources").fetchall()
    for row in existing:
        raw_key = f"{row['source_id']}:{row['content_hash']}"
        vid = f"ver-{hashlib.sha256(raw_key.encode()).hexdigest()[:16]}"
        conn.execute(
            """
            INSERT OR IGNORE INTO project_source_versions (
                version_id, source_id, project_scope, relative_path, content_hash,
                source_version, authority_level, parser_version, supersedes_version_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)
            """,
            (
                vid,
                row["source_id"],
                row["project_scope"],
                row["relative_path"],
                row["content_hash"],
                row["source_version"],
                row["authority_level"],
                row["parser_version"],
                row["first_seen_at"],
            ),
        )


def _migration_v8_entity_resolution_candidates(conn: sqlite3.Connection) -> None:
    """UPIS Phase 2: Project-scoped entity resolution candidates (no silent auto-merge)."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS entity_resolution_candidates (
            candidate_id TEXT PRIMARY KEY,
            project_scope TEXT NOT NULL,
            source_name TEXT NOT NULL,
            target_knowledge_id TEXT NOT NULL,
            target_canonical_name TEXT NOT NULL,
            match_reason TEXT NOT NULL,
            similarity_score REAL NOT NULL DEFAULT 0.0,
            status TEXT NOT NULL DEFAULT 'PENDING' CHECK(status IN ('PENDING', 'ACCEPTED', 'REJECTED')),
            created_at TEXT NOT NULL,
            resolved_at TEXT,
            UNIQUE(project_scope, source_name, target_knowledge_id)
        );
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_erc_scope_status ON entity_resolution_candidates(project_scope, status);")


def _migration_v9_upis_phase3_proposals(conn: sqlite3.Connection) -> None:
    """UPIS Phase 3: Durable knowledge proposals, operations, approval records, and lifecycle events."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS knowledge_proposals (
            proposal_id TEXT PRIMARY KEY,
            project_scope TEXT NOT NULL,
            source_document_id TEXT NOT NULL,
            source_version_id TEXT NOT NULL,
            source_path TEXT NOT NULL,
            source_category TEXT NOT NULL,
            source_content_hash TEXT NOT NULL,
            proposal_type TEXT NOT NULL,
            lifecycle_status TEXT NOT NULL CHECK(
                lifecycle_status IN (
                    'DETECTED','ANALYZED','VALIDATED','PENDING_APPROVAL',
                    'APPROVED','REJECTED','DEFERRED','INTEGRATED','INDEXED'
                )
            ),
            impact_level TEXT NOT NULL DEFAULT 'I1',
            proposal_revision INTEGER NOT NULL DEFAULT 1,
            content_hash TEXT NOT NULL,
            summary TEXT NOT NULL,
            explanation_json TEXT NOT NULL,
            comparison_json TEXT NOT NULL,
            conflict_refs_json TEXT NOT NULL DEFAULT '[]',
            supersession_refs_json TEXT NOT NULL DEFAULT '[]',
            validation_json TEXT NOT NULL DEFAULT '{}',
            detected_at TEXT NOT NULL,
            analyzed_at TEXT,
            validated_at TEXT,
            submitted_at TEXT,
            resolved_at TEXT,
            integrated_at TEXT,
            indexed_at TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            last_error TEXT NOT NULL DEFAULT ''
        );
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_kp_scope_status ON knowledge_proposals(project_scope, lifecycle_status);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_kp_source_ver ON knowledge_proposals(source_document_id, source_version_id);")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS proposal_operations (
            operation_id TEXT PRIMARY KEY,
            proposal_id TEXT NOT NULL,
            project_scope TEXT NOT NULL,
            operation_order INTEGER NOT NULL,
            operation_type TEXT NOT NULL,
            target_knowledge_id TEXT,
            target_canonical_name TEXT NOT NULL,
            entity_type TEXT NOT NULL,
            classification TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'PENDING' CHECK(status IN ('PENDING','APPLIED','ROLLED_BACK','FAILED')),
            idempotency_key TEXT UNIQUE NOT NULL,
            applied_at TEXT,
            error_message TEXT NOT NULL DEFAULT '',
            FOREIGN KEY (proposal_id) REFERENCES knowledge_proposals(proposal_id)
        );
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_po_proposal ON proposal_operations(proposal_id, operation_order);")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS approval_records (
            approval_id TEXT PRIMARY KEY,
            proposal_id TEXT NOT NULL,
            project_scope TEXT NOT NULL,
            proposal_revision INTEGER NOT NULL,
            content_hash TEXT NOT NULL,
            decision TEXT NOT NULL CHECK(decision IN ('APPROVED','REJECTED','DEFERRED')),
            actor_id TEXT NOT NULL,
            actor_type TEXT NOT NULL CHECK(actor_type IN ('human','governor','founder')),
            rationale TEXT NOT NULL DEFAULT '',
            decided_at TEXT NOT NULL,
            FOREIGN KEY (proposal_id) REFERENCES knowledge_proposals(proposal_id)
        );
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_ar_proposal ON approval_records(proposal_id, decided_at);")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS proposal_lifecycle_events (
            event_id TEXT PRIMARY KEY,
            proposal_id TEXT NOT NULL,
            project_scope TEXT NOT NULL,
            from_status TEXT,
            to_status TEXT NOT NULL,
            actor_id TEXT NOT NULL,
            note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY (proposal_id) REFERENCES knowledge_proposals(proposal_id)
        );
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_ple_proposal ON proposal_lifecycle_events(proposal_id, created_at);")


def _migration_v10_upis_phase6_events(conn: sqlite3.Connection) -> None:
    """UPIS Phase 6: Durable signed event log, replay/sequence protection, and key revocation ledger."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS upis_event_log (
            event_id TEXT PRIMARY KEY,
            idempotency_key TEXT NOT NULL UNIQUE,
            event_type TEXT NOT NULL,
            schema_version TEXT NOT NULL DEFAULT '1.0',
            source_module TEXT NOT NULL,
            source_instance TEXT NOT NULL,
            project_id TEXT NOT NULL,
            aggregate_id TEXT NOT NULL DEFAULT '',
            sequence_number INTEGER,
            correlation_id TEXT NOT NULL DEFAULT '',
            causation_id TEXT NOT NULL DEFAULT '',
            payload_json TEXT NOT NULL,
            payload_hash TEXT NOT NULL,
            key_id TEXT NOT NULL DEFAULT '',
            signature_algorithm TEXT NOT NULL DEFAULT 'none',
            signature_status TEXT NOT NULL DEFAULT 'UNVERIFIED',
            processing_status TEXT NOT NULL DEFAULT 'RECEIVED' CHECK(
                processing_status IN (
                    'RECEIVED','AUTHENTICATED','VALIDATED','ACCEPTED','PROCESSED',
                    'REJECTED','DUPLICATE','INVALID_SIGNATURE','INVALID_SCHEMA',
                    'UNAUTHORIZED_PROJECT','PROCESSING_FAILED','RETRY_PENDING'
                )
            ),
            retry_count INTEGER NOT NULL DEFAULT 0,
            max_retries INTEGER NOT NULL DEFAULT 3,
            proposal_id TEXT NOT NULL DEFAULT '',
            error_code TEXT NOT NULL DEFAULT '',
            error_message TEXT NOT NULL DEFAULT '',
            provenance_json TEXT NOT NULL DEFAULT '{}',
            occurred_at TEXT NOT NULL,
            received_at TEXT NOT NULL,
            processed_at TEXT
        );
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_upis_evt_proj_status ON upis_event_log(project_id, processing_status);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_upis_evt_type ON upis_event_log(event_type, received_at);")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS upis_replay_nonces (
            source_key TEXT PRIMARY KEY,
            last_sequence_number INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL
        );
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS upis_event_key_revocations (
            key_id TEXT PRIMARY KEY,
            reason TEXT NOT NULL DEFAULT 'revoked',
            revoked_by TEXT NOT NULL DEFAULT 'founder',
            revoked_at TEXT NOT NULL
        );
    """)


def _migration_v11_semantic_predicate_policies(conn: sqlite3.Connection) -> None:
    """Define explicit cardinality policies for semantic predicates.

    Unknown predicates default to MULTI in the application layer so adding a
    second valid relationship cannot silently retire the first one.
    """
    conn.execute("""
        CREATE TABLE IF NOT EXISTS semantic_predicate_policies (
            predicate TEXT PRIMARY KEY COLLATE NOCASE,
            cardinality TEXT NOT NULL CHECK(cardinality IN ('FUNCTIONAL', 'MULTI')),
            description TEXT NOT NULL DEFAULT '',
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
    """)
    # Preserve the historical single-current-value behavior for the existing
    # version predicate. All other predicates are multi-valued unless opted in.
    conn.execute("""
        INSERT OR IGNORE INTO semantic_predicate_policies
            (predicate, cardinality, description)
        VALUES ('version', 'FUNCTIONAL', 'A subject has one current version value.')
    """)



def _migration_v12_legacy_functional_predicates(conn: sqlite3.Connection) -> None:
    """Preserve established single-current-value semantics for legacy predicates."""
    conn.execute(
        """
        INSERT OR IGNORE INTO semantic_predicate_policies
            (predicate, cardinality, description)
        VALUES (
            'uses_memory_architecture',
            'FUNCTIONAL',
            'Legacy architecture selection records one current architecture per subject.'
        )
        """
    )


def _migration_v13_prompt_timeline_and_watermarks(conn: sqlite3.Connection) -> None:
    """Add prompt_timeline for O(1) rowid FTS updates & ordered recall, plus rag_ingestion_watermarks."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS prompt_timeline (
            doc_id TEXT NOT NULL,
            tier_name TEXT NOT NULL,
            entity_key TEXT NOT NULL,
            project TEXT NOT NULL,
            seq_order INTEGER NOT NULL DEFAULT 0,
            step_index INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL DEFAULT '',
            content_sha256 TEXT NOT NULL DEFAULT '',
            summary TEXT NOT NULL DEFAULT '',
            fts_rowid INTEGER,
            PRIMARY KEY (doc_id, tier_name)
        );
        CREATE INDEX IF NOT EXISTS idx_timeline_order ON prompt_timeline(project, seq_order, step_index);
        CREATE TABLE IF NOT EXISTS rag_ingestion_watermarks (
            source_key TEXT PRIMARY KEY,
            content_sha256 TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """
    )


def _migration_v14_timeline_tier_index(conn: sqlite3.Connection) -> None:
    """Add composite index on prompt_timeline(project, tier_name, seq_order, step_index)."""
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_timeline_project_tier_seq "
        "ON prompt_timeline(project, tier_name, seq_order, step_index);"
    )


MIGRATIONS: list[tuple[int, str, Callable[[sqlite3.Connection], None]]] = [
    (1, "core_schema_and_fts5", _migration_v1_core_schema),
    (2, "vfs_scan_generations", _migration_v2_vfs_generations),
    (3, "bitemporal_and_entity_aliases", _migration_v3_bitemporal_and_aliases),
    (4, "phase3_memory_intelligence", _migration_v4_phase3_memory_intelligence),
    (5, "approval_audit_and_revocations", _migration_v5_approval_audit_and_revocations),
    (6, "um_pie_project_intelligence", _migration_v6_um_pie_project_intelligence),
    (7, "upis_phase1_immutability", _migration_v7_upis_phase1_immutability),
    (8, "upis_phase2_entity_resolution", _migration_v8_entity_resolution_candidates),
    (9, "upis_phase3_proposals", _migration_v9_upis_phase3_proposals),
    (10, "upis_phase6_events", _migration_v10_upis_phase6_events),
    (11, "semantic_predicate_cardinality_policies", _migration_v11_semantic_predicate_policies),
    (12, "legacy_functional_semantic_predicates", _migration_v12_legacy_functional_predicates),
    (13, "prompt_timeline_and_watermarks", _migration_v13_prompt_timeline_and_watermarks),
    (14, "timeline_tier_index", _migration_v14_timeline_tier_index),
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
    """Verifies backup integrity and atomically restores it into dest_path via staged SQLite backup."""
    bkp = Path(backup_path)
    dst = Path(dest_path)
    bkp_conn = get_db_connection(bkp, mode=ConnectionMode.READ_ONLY)
    try:
        check = [r[0] for r in bkp_conn.execute("PRAGMA quick_check;").fetchall()]
        if check != ["ok"]:
            raise DatabaseCorruptionError(f"Cannot restore corrupted backup {bkp}: {check}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        staged_tmp = dst.with_name(f".{dst.name}.{os.getpid()}.restore_tmp")
        if staged_tmp.exists():
            staged_tmp.unlink()
        dst_conn = sqlite3.connect(str(staged_tmp), timeout=10.0)
        try:
            bkp_conn.backup(dst_conn)
            dst_conn.commit()
            restored_check = [r[0] for r in dst_conn.execute("PRAGMA quick_check;").fetchall()]
            if restored_check != ["ok"]:
                raise DatabaseCorruptionError(f"Staged restore verification failed: {restored_check}")
        except Exception:
            dst_conn.close()
            if staged_tmp.exists():
                staged_tmp.unlink()
            raise
        dst_conn.close()
        for suffix in ("-wal", "-shm"):
            sidecar = Path(f"{dst}{suffix}")
            if sidecar.exists():
                sidecar.unlink()
        os.replace(staged_tmp, dst)
        return {"status": "RESTORED", "dest_path": str(dst), "integrity_ok": True}
    finally:
        bkp_conn.close()


def init_db(db_path: Path | None = None) -> sqlite3.Connection:
    """Initializes tables, indexes, versioned migrations, and FTS5 virtual search structures."""
    conn = get_db_connection(db_path, mode=ConnectionMode.READ_WRITE)
    run_migrations(conn)
    return conn
