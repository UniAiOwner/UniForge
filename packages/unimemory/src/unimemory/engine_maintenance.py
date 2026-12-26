"""
Health diagnostics, FTS5 index rebuild, episodic consolidation, and retention/decay
operations for UniMemoryEngine.
"""

from __future__ import annotations

import hashlib
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from unimemory.db import db_transaction, delete_fts_entry, upsert_fts_entry


def compute_doctor_report(
    conn: sqlite3.Connection,
    db_path: Path,
    active_beacon: Any,
    um_pie_diag: dict[str, Any],
) -> dict[str, Any]:
    """Run health checks, integrity verification, and counts across all tiers."""
    cur = conn.cursor()
    cur.execute("PRAGMA integrity_check;")
    integrity = cur.fetchone()[0]

    cur.execute("SELECT count(*) FROM working_context;")
    working_count = cur.fetchone()[0]

    cur.execute("SELECT count(*) FROM episodic_ledger;")
    episodic_count = cur.fetchone()[0]

    cur.execute("SELECT count(*) FROM semantic_triplets WHERE is_current = 1;")
    active_facts_count = cur.fetchone()[0]

    cur.execute("SELECT count(*) FROM codebase_symbols_vfs;")
    symbols_count = cur.fetchone()[0]

    cur.execute("SELECT count(*) FROM memory_fts;")
    fts_count = cur.fetchone()[0]

    cur.execute("SELECT count(*) FROM procedural_invariants WHERE status = 'ACTIVE';")
    procedural_count = cur.fetchone()[0]

    return {
        "database_path": str(db_path),
        "integrity_check": integrity,
        "is_healthy": (integrity == "ok"),
        "working_context_count": working_count,
        "episodic_records_count": episodic_count,
        "active_semantic_facts_count": active_facts_count,
        "indexed_symbols_count": symbols_count,
        "procedural_invariants_count": procedural_count,
        "fts5_indexed_documents": fts_count,
        "um_pie": um_pie_diag,
        "active_beacon": active_beacon.to_ambient_header() if active_beacon else "NONE",
    }


def rebuild_fts_index_records(conn: sqlite3.Connection) -> dict[str, int]:
    """Deterministically rebuild `memory_fts` from canonical tables inside a transaction."""
    counts = {
        "working": 0,
        "episodic": 0,
        "semantic": 0,
        "codebase_vfs": 0,
        "procedural": 0,
        "project_knowledge": 0,
    }
    with db_transaction(conn, immediate=True):
        conn.execute("DELETE FROM memory_fts;")
        for r in conn.execute("SELECT key, project_scope, value_json FROM working_context").fetchall():
            upsert_fts_entry(
                conn,
                doc_id=f"{r['project_scope']}:{r['key']}",
                tier_name="working",
                entity_key=r["key"],
                content_text=r["value_json"],
                project=r["project_scope"],
            )
            counts["working"] += 1

        for r in conn.execute(
            "SELECT episode_id, project, goal, failure_signature, root_cause_lesson FROM episodic_ledger"
        ).fetchall():
            upsert_fts_entry(
                conn,
                doc_id=r["episode_id"],
                tier_name="episodic",
                entity_key=r["failure_signature"] or r["goal"],
                content_text=f"{r['goal']} {r['failure_signature'] or ''} {r['root_cause_lesson']}",
                project=r["project"],
            )
            counts["episodic"] += 1

        for r in conn.execute(
            "SELECT fact_id, subject, predicate, object FROM semantic_triplets WHERE is_current = 1"
        ).fetchall():
            upsert_fts_entry(
                conn,
                doc_id=r["fact_id"],
                tier_name="semantic",
                entity_key=f"{r['subject']} {r['object']}",
                content_text=f"{r['subject']} {r['predicate']} {r['object']}",
                project="GLOBAL",
            )
            counts["semantic"] += 1

        for r in conn.execute(
            "SELECT symbol_id, project, file_path, symbol_name, symbol_type, doc_summary FROM codebase_symbols_vfs"
        ).fetchall():
            upsert_fts_entry(
                conn,
                doc_id=f"{r['project']}:{r['symbol_name']}:{r['file_path']}",
                tier_name="codebase_vfs",
                entity_key=r["symbol_name"],
                content_text=f"{r['symbol_type']} {r['symbol_name']} in {r['file_path']} {r['doc_summary'] or ''}",
                project=r["project"],
            )
            counts["codebase_vfs"] += 1

        for r in conn.execute(
            "SELECT rule_id, project_scope, category, title, rule_text FROM procedural_invariants WHERE status = 'ACTIVE'"
        ).fetchall():
            upsert_fts_entry(
                conn,
                doc_id=r["rule_id"],
                tier_name="procedural",
                entity_key=r["title"],
                content_text=f"{r['category']} {r['title']} {r['rule_text']}",
                project=r["project_scope"],
            )
            counts["procedural"] += 1

        for r in conn.execute(
            "SELECT knowledge_id, project_scope, entity_type, canonical_name, description, plan_status, implementation_status, verification_status FROM project_knowledge WHERE is_current = 1"
        ).fetchall():
            upsert_fts_entry(
                conn,
                doc_id=r["knowledge_id"],
                tier_name="project_knowledge",
                entity_key=r["canonical_name"],
                content_text=f"{r['entity_type']} {r['canonical_name']} {r['description']} Plan={r['plan_status']} Impl={r['implementation_status']} Ver={r['verification_status']}",
                project=r["project_scope"],
            )
            counts["project_knowledge"] += 1

    return counts


def consolidate_recurring_episodes_records(
    conn: sqlite3.Connection,
    episodic: Any,
    procedural: Any,
    *,
    project: str | None = None,
    min_recurrence: int = 2,
    impact_level: str = "HIGH",
) -> dict[str, Any]:
    """Idempotently consolidate recurring failed episodes into candidate Procedural Invariants."""
    clusters = episodic.get_recurrence_clusters(project=project, min_count=min_recurrence)
    promoted = 0
    skipped = 0
    created_rule_ids: list[str] = []

    for c in clusters:
        sig = c["failure_signature"]
        existing = conn.execute(
            "SELECT target_id FROM memory_consolidation_log WHERE source_signature = ?",
            (sig,),
        ).fetchone()
        if existing:
            skipped += 1
            continue

        inv = procedural.register_invariant(
            category="recurrence_countermeasure",
            title=f"Guard: {c['sample_goal'][:80]}",
            rule_text=c["latest_lesson"] or f"Prevent recurring failure signature {sig}",
            project_scope=c["project"],
            authority="agent",
            provenance=f"episodic_cluster:{sig}",
            impact_level=impact_level,
        )
        cons_id = f"cons_{hashlib.sha256(sig.encode()).hexdigest()[:12]}"
        with db_transaction(conn):
            conn.execute(
                """
                INSERT OR IGNORE INTO memory_consolidation_log (
                    consolidation_id, source_signature, target_type, target_id, evidence_count
                ) VALUES (?, ?, 'procedural_invariant', ?, ?)
                """,
                (cons_id, sig, inv.rule_id, c["occurrence_count"]),
            )
        promoted += 1
        created_rule_ids.append(inv.rule_id)

    return {"promoted": promoted, "skipped_idempotent": skipped, "rule_ids": created_rule_ids}


def apply_retention_and_decay_pass(conn: sqlite3.Connection, semantic: Any) -> dict[str, int]:
    """Deterministic forgetting & archival pass for working_context and semantic_triplets."""
    now_str = datetime.now(UTC).isoformat()
    expired_working = 0
    decayed_facts = 0

    with db_transaction(conn):
        exp_rows = conn.execute(
            """
            SELECT project_scope, key FROM working_context
            WHERE memory_class != 'PINNED' AND expires_at IS NOT NULL AND expires_at <= ?
            """,
            (now_str,),
        ).fetchall()
        for r in exp_rows:
            conn.execute(
                "DELETE FROM working_context WHERE project_scope = ? AND key = ?",
                (r["project_scope"], r["key"]),
            )
            delete_fts_entry(conn, doc_id=f"{r['project_scope']}:{r['key']}", tier_name="working")
            expired_working += 1

        low_rows = conn.execute(
            "SELECT fact_id FROM semantic_triplets WHERE is_current = 1 AND confidence < 0.15"
        ).fetchall()
        for lr in low_rows:
            fid = str(lr["fact_id"])
            conn.execute(
                """
                UPDATE semantic_triplets
                SET is_current = 0, valid_to = COALESCE(valid_to, ?), tx_to = COALESCE(tx_to, ?)
                WHERE fact_id = ?
                """,
                (now_str, now_str, fid),
            )
            delete_fts_entry(conn, doc_id=fid, tier_name="semantic")
            decayed_facts += 1

    semantic.invalidate_cache()
    return {"expired_working_purged": expired_working, "low_confidence_facts_retired": decayed_facts}


__all__ = [
    "apply_retention_and_decay_pass",
    "compute_doctor_report",
    "consolidate_recurring_episodes_records",
    "rebuild_fts_index_records",
]
