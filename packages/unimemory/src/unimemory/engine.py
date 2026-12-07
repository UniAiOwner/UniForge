"""
UniMemory Engine Facade
=======================
Primary high-level API for the UniMemory Substrate.
"""

import hashlib
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from unimemory.beacon import BeaconManager
from unimemory.codebase_vfs import CodebaseVFSManager
from unimemory.config import BRAIN_MEMORY_DB
from unimemory.db import (
    ConnectionMode,
    db_transaction,
    delete_fts_entry,
    get_db_connection,
    init_db,
)
from unimemory.episodic import EpisodicMemoryManager
from unimemory.models import BeaconDriftCheckResult, CognitiveBeacon, MemoryRecallResult
from unimemory.procedural import ProceduralMemoryManager
from unimemory.retriever import UnifiedRetriever
from unimemory.semantic import SemanticGraphManager
from unimemory.working import WorkingMemoryManager


class UniMemoryEngine:

    def __init__(self, db_path: Path | None = None, read_only: bool = False):
        self.db_path = db_path or BRAIN_MEMORY_DB
        if read_only:
            self.conn = get_db_connection(self.db_path, mode=ConnectionMode.READ_ONLY)
        else:
            self.conn = init_db(self.db_path)
        self.working = WorkingMemoryManager(self.conn)
        self.episodic = EpisodicMemoryManager(self.conn)
        self.semantic = SemanticGraphManager(self.conn)
        self.vfs = CodebaseVFSManager(self.conn)
        self.procedural = ProceduralMemoryManager(self.conn)
        self.retriever = UnifiedRetriever(self.conn)
        self.beacon = BeaconManager(db_conn=self.conn, db_path=self.db_path)

    def close(self) -> None:
        """Closes the underlying SQLite connection cleanly."""
        if getattr(self, "conn", None) is not None:
            self.conn.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    def recall(
        self,
        query: str,
        project_scope: str | None = None,
        top_k: int = 5
    ) -> MemoryRecallResult:
        """Sub-15ms multi-tier hybrid recall."""
        return self.retriever.recall(query=query, project_scope=project_scope, top_k=top_k)

    def store_fact(
        self,
        subject: str,
        predicate: str,
        target_object: str,
        confidence: float = 1.0
    ) -> dict[str, Any]:
        """Stores a bi-temporal semantic fact with automated edge evolution."""
        fact = self.semantic.add_fact(subject, predicate, target_object, confidence)
        return fact.model_dump()

    def record_episode(
        self,
        project: str,
        goal: str,
        steps_taken: list[str],
        errors_encountered: list[str],
        root_cause_lesson: str,
        status: str = "SUCCESS"
    ) -> dict[str, Any]:
        """Stores an episodic execution trace for Law-STARK failure blocking."""
        ep = self.episodic.record_episode(
            project=project,
            goal=goal,
            steps_taken=steps_taken,
            errors_encountered=errors_encountered,
            root_cause_lesson=root_cause_lesson,
            status=status
        )
        return ep.model_dump()

    def set_working(
        self,
        key: str,
        value: Any,
        project_scope: str = "GLOBAL",
        priority: int = 1
    ) -> dict[str, Any]:
        """Sets working memory context."""
        item = self.working.set(key, value, project_scope, priority)
        return item.model_dump()

    def sync_project(self, project_path: Path, project_name: str | None = None) -> dict[str, Any]:
        """Indexes source code symbols and AST elements for a project."""
        p_path = Path(project_path)
        p_name = project_name or p_path.name
        return self.vfs.index_project(project_name=p_name, project_path=p_path)

    def set_beacon(
        self,
        mission_name: str,
        parent_goal: str,
        active_milestone: str,
        in_scope_paths: list[str],
        forbidden_domains: list[str]
    ) -> CognitiveBeacon:
        """Sets and activates a new Cognitive Beacon anchor."""
        return self.beacon.set_active_beacon(
            mission_name=mission_name,
            parent_goal=parent_goal,
            active_milestone=active_milestone,
            in_scope_paths=in_scope_paths,
            forbidden_domains=forbidden_domains
        )

    def get_beacon(self) -> CognitiveBeacon | None:
        """Gets currently active Cognitive Beacon."""
        return self.beacon.get_active_beacon()

    def check_drift(
        self,
        target_path: str | None = None,
        intent_summary: str = "",
        *,
        strict_mode: bool = True,
        workspace_root: Path | None = None,
    ) -> BeaconDriftCheckResult:
        """Verifies if an action or file path aligns with the active beacon (fail-closed by default)."""
        return self.beacon.check_drift(
            target_path=target_path,
            intent_summary=intent_summary,
            strict_mode=strict_mode,
            workspace_root=workspace_root,
        )

    def beacon_header(self) -> str:
        """Returns compact < 35 token ambient beacon header."""
        return self.beacon.format_beacon_header()

    def complete_beacon(self) -> bool:
        """Completes active beacon."""
        return self.beacon.complete_beacon()

    def doctor(self) -> dict[str, Any]:
        """Runs health checks, integrity verification, and counts records across all tiers."""
        cur = self.conn.cursor()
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

        active_beacon = self.get_beacon()

        return {
            "database_path": str(self.db_path),
            "integrity_check": integrity,
            "is_healthy": (integrity == "ok"),
            "working_context_count": working_count,
            "episodic_records_count": episodic_count,
            "active_semantic_facts_count": active_facts_count,
            "indexed_symbols_count": symbols_count,
            "procedural_invariants_count": procedural_count,
            "fts5_indexed_documents": fts_count,
            "active_beacon": active_beacon.to_ambient_header() if active_beacon else "NONE"
        }

    def consolidate_recurring_episodes(
        self,
        project: str | None = None,
        min_recurrence: int = 2,
        impact_level: str = "HIGH",
    ) -> dict[str, Any]:
        """
        Idempotently consolidates recurring failed episodes into candidate Procedural Invariants.
        High-impact promotions enter PENDING_APPROVAL (Human Always Decides).
        """
        clusters = self.episodic.get_recurrence_clusters(project=project, min_count=min_recurrence)
        promoted = 0
        skipped = 0
        created_rule_ids: list[str] = []

        for c in clusters:
            sig = c["failure_signature"]
            existing = self.conn.execute(
                "SELECT target_id FROM memory_consolidation_log WHERE source_signature = ?",
                (sig,),
            ).fetchone()
            if existing:
                skipped += 1
                continue

            inv = self.procedural.register_invariant(
                category="recurrence_countermeasure",
                title=f"Guard: {c['sample_goal'][:80]}",
                rule_text=c["latest_lesson"] or f"Prevent recurring failure signature {sig}",
                project_scope=c["project"],
                authority="agent",
                provenance=f"episodic_cluster:{sig}",
                impact_level=impact_level,
            )
            cons_id = f"cons_{hashlib.sha256(sig.encode()).hexdigest()[:12]}"
            with db_transaction(self.conn):
                self.conn.execute(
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

    def apply_retention_and_decay(self) -> dict[str, int]:
        """
        Deterministic forgetting & archival pass:
        1. Removes expired non-PINNED working_context items and cleans their FTS5 entries.
        2. Retires obsolete low-confidence (< 0.15) active semantic facts into historical state.
        """
        now_str = datetime.now(UTC).isoformat()
        expired_working = 0
        decayed_facts = 0

        with db_transaction(self.conn):
            exp_rows = self.conn.execute(
                """
                SELECT project_scope, key FROM working_context
                WHERE memory_class != 'PINNED' AND expires_at IS NOT NULL AND expires_at <= ?
                """,
                (now_str,),
            ).fetchall()
            for r in exp_rows:
                self.conn.execute(
                    "DELETE FROM working_context WHERE project_scope = ? AND key = ?",
                    (r["project_scope"], r["key"]),
                )
                delete_fts_entry(self.conn, doc_id=f"{r['project_scope']}:{r['key']}", tier_name="working")
                expired_working += 1

            low_rows = self.conn.execute(
                "SELECT fact_id FROM semantic_triplets WHERE is_current = 1 AND confidence < 0.15"
            ).fetchall()
            for lr in low_rows:
                fid = str(lr["fact_id"])
                self.conn.execute(
                    """
                    UPDATE semantic_triplets
                    SET is_current = 0, valid_to = COALESCE(valid_to, ?), tx_to = COALESCE(tx_to, ?)
                    WHERE fact_id = ?
                    """,
                    (now_str, now_str, fid),
                )
                delete_fts_entry(self.conn, doc_id=fid, tier_name="semantic")
                decayed_facts += 1

        self.semantic.invalidate_cache()
        return {"expired_working_purged": expired_working, "low_confidence_facts_retired": decayed_facts}


# Singleton Accessor
_ENGINE_INSTANCE: UniMemoryEngine | None = None

def get_engine() -> UniMemoryEngine:
    global _ENGINE_INSTANCE
    if _ENGINE_INSTANCE is None:
        _ENGINE_INSTANCE = UniMemoryEngine()
    return _ENGINE_INSTANCE
