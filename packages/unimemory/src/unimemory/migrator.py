"""
UniMemory Historical Migration Utility
======================================
Idempotently and resumably migrates legacy facts and decisions from fragmented databases
(ucmf_production.db, temporal_memory.db, ucgm_substrate.db)
into the single unified SQLite WAL database (~/.unicortex/brain_memory.db).
"""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path
from typing import Any

from unimemory.db import db_transaction, init_db
from unimemory.episodic import EpisodicMemoryManager
from unimemory.semantic import SemanticGraphManager


def _ensure_legacy_ledger(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS legacy_migration_ledger (
            source_db TEXT NOT NULL,
            record_key TEXT NOT NULL,
            migrated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (source_db, record_key)
        );
    """)


def _open_legacy_ro(db_file: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"{db_file.resolve().as_uri()}?mode=ro", uri=True, timeout=10.0)
    conn.row_factory = sqlite3.Row
    return conn


def _parse_confidence(raw: Any) -> float:
    return float(raw) if raw is not None else 1.0


DEFAULT_LEGACY_DIR = Path.home() / ".unicortex" / "legacy_memory"


def migrate_legacy_databases(
    legacy_dir: Path | None = None,
    dest_db: sqlite3.Connection | None = None,
    batch_size: int = 500,
) -> dict[str, Any]:
    """Resumably and idempotently imports historical facts and decisions into UniMemory."""
    legacy_dir = legacy_dir or DEFAULT_LEGACY_DIR
    conn = dest_db or init_db()
    _ensure_legacy_ledger(conn)
    sem_mgr = SemanticGraphManager(conn)
    epi_mgr = EpisodicMemoryManager(conn)

    migrated_facts = 0
    migrated_episodes = 0
    skipped_duplicates = 0
    errors: list[str] = []

    def _already_migrated(source_db: str, record_key: str) -> bool:
        return bool(
            conn.execute(
                "SELECT 1 FROM legacy_migration_ledger WHERE source_db = ? AND record_key = ?",
                (source_db, record_key),
            ).fetchone()
        )

    def _mark_migrated(source_db: str, record_key: str) -> None:
        with db_transaction(conn):
            conn.execute(
                "INSERT OR IGNORE INTO legacy_migration_ledger (source_db, record_key) VALUES (?, ?)",
                (source_db, record_key),
            )

    # 1. Migrate ucmf_production.db
    ucmf_db = legacy_dir / "ucmf_production.db"
    if ucmf_db.exists():
        try:
            sconn = _open_legacy_ro(ucmf_db)
            if sconn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='ucmf_facts'").fetchone():
                offset = 0
                while True:
                    rows = sconn.execute(
                        "SELECT topic, domain, canonical_statement, confidence_score "
                        "FROM ucmf_facts WHERE status = 'ACTIVE' LIMIT ? OFFSET ?",
                        (batch_size, offset),
                    ).fetchall()
                    if not rows:
                        break
                    for r in rows:
                        topic = r["topic"] or "Architecture"
                        domain = r["domain"] or "General"
                        stmt = r["canonical_statement"] or ""
                        if not stmt:
                            continue
                        rkey = hashlib.sha256(f"ucmf_fact:{topic}:{domain}:{stmt}".encode()).hexdigest()[:20]
                        if _already_migrated("ucmf_production.db", rkey):
                            skipped_duplicates += 1
                            continue
                        sem_mgr.add_fact(
                            topic,
                            f"belongs_to_{domain}",
                            stmt,
                            confidence=_parse_confidence(r["confidence_score"]),
                            provenance="legacy_ucmf",
                        )
                        _mark_migrated("ucmf_production.db", rkey)
                        migrated_facts += 1
                    offset += len(rows)

            if sconn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='ucmf_decisions'").fetchone():
                offset = 0
                while True:
                    rows = sconn.execute(
                        "SELECT project_id, title, problem_statement, chosen_option, rationale, status "
                        "FROM ucmf_decisions LIMIT ? OFFSET ?",
                        (batch_size, offset),
                    ).fetchall()
                    if not rows:
                        break
                    for r in rows:
                        proj = r["project_id"] or "GLOBAL"
                        title = r["title"] or "Decision"
                        lesson = f"{r['chosen_option'] or ''}: {r['rationale'] or ''}"
                        raw_status = str(r["status"] or "SUCCESS").upper()
                        eff_status = raw_status if raw_status in ("SUCCESS", "FAILED", "PARTIAL", "BLOCKED", "SKIPPED") else "SUCCESS"
                        rkey = hashlib.sha256(f"ucmf_dec:{proj}:{title}:{lesson}".encode()).hexdigest()[:20]
                        if _already_migrated("ucmf_production.db", rkey):
                            skipped_duplicates += 1
                            continue
                        epi_mgr.record_episode(
                            project=proj,
                            goal=title,
                            steps_taken=[(r["problem_statement"] or "")[:150]],
                            errors_encountered=[],
                            root_cause_lesson=lesson[:300],
                            status=eff_status,
                        )
                        _mark_migrated("ucmf_production.db", rkey)
                        migrated_episodes += 1
                    offset += len(rows)
            sconn.close()
        except (sqlite3.Error, OSError) as exc:
            errors.append(f"ucmf_production.db: {exc}")

    # 2. Migrate temporal_memory.db
    temporal_db = legacy_dir / "temporal_memory.db"
    if temporal_db.exists():
        try:
            tconn = _open_legacy_ro(temporal_db)
            if tconn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='temporal_facts'").fetchone():
                offset = 0
                while True:
                    rows = tconn.execute(
                        "SELECT entity, attribute, value, confidence FROM temporal_facts WHERE status = 'ACTIVE' LIMIT ? OFFSET ?",
                        (batch_size, offset),
                    ).fetchall()
                    if not rows:
                        break
                    for r in rows:
                        s, p, o = r["entity"], r["attribute"], r["value"]
                        if not (s and p and o):
                            continue
                        rkey = hashlib.sha256(f"temp:{s}:{p}:{o}".encode()).hexdigest()[:20]
                        if _already_migrated("temporal_memory.db", rkey):
                            skipped_duplicates += 1
                            continue
                        sem_mgr.add_fact(
                            s,
                            p,
                            o,
                            confidence=_parse_confidence(r["confidence"]),
                            provenance="legacy_temporal",
                        )
                        _mark_migrated("temporal_memory.db", rkey)
                        migrated_facts += 1
                    offset += len(rows)
            tconn.close()
        except (sqlite3.Error, OSError) as exc:
            errors.append(f"temporal_memory.db: {exc}")

    # 3. Migrate ucgm_substrate.db edges
    ucgm_db = legacy_dir / "ucgm_substrate.db"
    if ucgm_db.exists():
        try:
            uconn = _open_legacy_ro(ucgm_db)
            if uconn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='memory_edges'").fetchone():
                offset = 0
                while True:
                    rows = uconn.execute(
                        "SELECT source_node, relation_type, target_node, weight FROM memory_edges LIMIT ? OFFSET ?",
                        (batch_size, offset),
                    ).fetchall()
                    if not rows:
                        break
                    for r in rows:
                        s, p, o = r["source_node"], r["relation_type"], r["target_node"]
                        if not (s and p and o):
                            continue
                        rkey = hashlib.sha256(f"ucgm:{s}:{p}:{o}".encode()).hexdigest()[:20]
                        if _already_migrated("ucgm_substrate.db", rkey):
                            skipped_duplicates += 1
                            continue
                        sem_mgr.add_fact(
                            s,
                            p,
                            o,
                            confidence=_parse_confidence(r["weight"]),
                            provenance="legacy_ucgm",
                        )
                        _mark_migrated("ucgm_substrate.db", rkey)
                        migrated_facts += 1
                    offset += len(rows)
            uconn.close()
        except (sqlite3.Error, OSError) as exc:
            errors.append(f"ucgm_substrate.db: {exc}")

    return {
        "status": "SUCCESS" if not errors else "PARTIAL",
        "migrated_facts": migrated_facts,
        "migrated_episodes": migrated_episodes,
        "skipped_duplicates": skipped_duplicates,
        "errors": errors,
    }
