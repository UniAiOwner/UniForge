"""
UniMemory Engine Facade
=======================
Primary high-level API for the UniMemory Substrate.
"""

import hashlib
import os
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
from unimemory.project_intelligence import ProjectIntelligenceEngine
from unimemory.retriever import UnifiedRetriever
from unimemory.semantic import SemanticGraphManager
from unimemory.working import WorkingMemoryManager


class UniMemoryEngine:

    def __init__(self, db_path: Path | None = None, read_only: bool = False):
        env_db = os.environ.get("UNICORTEX_BRAIN_MEMORY_DB")
        self.db_path = Path(db_path) if db_path is not None else (Path(env_db) if env_db else BRAIN_MEMORY_DB)
        if read_only:
            self.conn = get_db_connection(self.db_path, mode=ConnectionMode.READ_ONLY)
        else:
            self.conn = init_db(self.db_path)
        self.working = WorkingMemoryManager(self.conn)
        self.episodic = EpisodicMemoryManager(self.conn)
        self.semantic = SemanticGraphManager(self.conn)
        self.vfs = CodebaseVFSManager(self.conn)
        self.procedural = ProceduralMemoryManager(self.conn)
        self.project_intelligence = ProjectIntelligenceEngine(self.conn)
        self.retriever = UnifiedRetriever(self.conn)
        self.beacon = BeaconManager(db_conn=self.conn, db_path=self.db_path)
        if not read_only:
            self.project_intelligence.recover_incomplete_runs()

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
        um_pie_diag = self.project_intelligence.diagnostics()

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
            "um_pie": um_pie_diag,
            "active_beacon": active_beacon.to_ambient_header() if active_beacon else "NONE"
        }

    def sync_project_knowledge(
        self,
        project_path: Path | str,
        project_scope: str = "GLOBAL",
        *,
        target_files: list[str] | tuple[str, ...] | None = None,
    ) -> dict[str, Any]:
        """Synchronize project plans, ADRs, reports, and source files via UM-PIE."""
        return self.project_intelligence.sync_project_knowledge(
            project_path=project_path,
            project_scope=project_scope,
            target_files=target_files,
        )

    def get_project_state(self, project_scope: str = "GLOBAL"):
        return self.project_intelligence.get_project_state(project_scope=project_scope)

    def query_project_state_at(
        self,
        project_scope: str = "GLOBAL",
        valid_at: str | None = None,
        tx_at: str | None = None,
    ):
        return self.project_intelligence.query_state_at(
            project_scope=project_scope,
            valid_at=valid_at,
            tx_at=tx_at,
        )

    def get_document_versions(
        self,
        project_scope: str = "GLOBAL",
        relative_path: str | None = None,
    ):
        return self.project_intelligence.get_document_versions(
            project_scope=project_scope,
            relative_path=relative_path,
        )

    def resolve_project_entity(self, project_scope: str, name: str, *, fuzzy_threshold: float = 0.72):
        return self.project_intelligence.resolve_entity_name(
            project_scope=project_scope,
            name=name,
            fuzzy_threshold=fuzzy_threshold,
        )

    def list_entity_candidates(self, project_scope: str, status: str = "PENDING"):
        return self.project_intelligence.list_entity_candidates(project_scope=project_scope, status=status)

    def accept_entity_candidate(self, candidate_id: str):
        return self.project_intelligence.accept_entity_candidate(candidate_id)

    def reject_entity_candidate(self, candidate_id: str):
        return self.project_intelligence.reject_entity_candidate(candidate_id)

    def sync_unigov_plan(self, project_root: Path | str, project_scope: str = "GLOBAL"):
        return self.project_intelligence.sync_unigov_plan(project_root=project_root, project_scope=project_scope)

    def stage_knowledge_proposal(
        self,
        *,
        project_scope: str,
        project_root: Path | str,
        relative_path: str,
        actor_id: str = "um-pie-agent",
        as_of_valid_at: str | None = None,
        as_of_tx_at: str | None = None,
    ):
        return self.project_intelligence.stage_knowledge_proposal(
            project_scope=project_scope,
            project_root=project_root,
            relative_path=relative_path,
            actor_id=actor_id,
            as_of_valid_at=as_of_valid_at,
            as_of_tx_at=as_of_tx_at,
        )

    def decide_knowledge_proposal(
        self,
        *,
        proposal_id: str,
        project_scope: str,
        decision: str,
        actor_id: str,
        actor_type: str,
        rationale: str = "",
    ):
        return self.project_intelligence.decide_knowledge_proposal(
            proposal_id=proposal_id,
            project_scope=project_scope,
            decision=decision,
            actor_id=actor_id,
            actor_type=actor_type,
            rationale=rationale,
        )

    def reopen_deferred_proposal(
        self,
        *,
        proposal_id: str,
        project_scope: str,
        actor_id: str,
        note: str = "Reopened deferred proposal for review",
    ):
        return self.project_intelligence.reopen_deferred_proposal(
            proposal_id=proposal_id,
            project_scope=project_scope,
            actor_id=actor_id,
            note=note,
        )

    def integrate_knowledge_proposal(
        self,
        *,
        proposal_id: str,
        project_scope: str,
        project_root: Path | str | None = None,
        expected_revision: int | None = None,
        expected_content_hash: str | None = None,
        auto_index: bool = True,
        fail_at_stage: str | None = None,
    ):
        return self.project_intelligence.integrate_knowledge_proposal(
            proposal_id=proposal_id,
            project_scope=project_scope,
            project_root=project_root,
            expected_revision=expected_revision,
            expected_content_hash=expected_content_hash,
            auto_index=auto_index,
            fail_at_stage=fail_at_stage,
        )

    def get_knowledge_proposal(self, proposal_id: str, *, project_scope: str | None = None):
        return self.project_intelligence.get_knowledge_proposal(proposal_id, project_scope=project_scope)

    def list_knowledge_proposals(self, project_scope: str, *, lifecycle_status: str | None = None):
        return self.project_intelligence.list_knowledge_proposals(
            project_scope=project_scope,
            lifecycle_status=lifecycle_status,
        )

    def recall_project_context(
        self,
        *,
        project_scope: str,
        query: str,
        top_k: int = 10,
        as_of_valid_at: str | None = None,
        as_of_tx_at: str | None = None,
        max_graph_hops: int = 3,
        max_graph_edges: int = 200,
    ):
        """Phase 4: Assemble structured, evidence-backed ProjectContext via 7 deterministic layers."""
        return self.project_intelligence.recall_project_context(
            project_scope=project_scope,
            query=query,
            top_k=top_k,
            as_of_valid_at=as_of_valid_at,
            as_of_tx_at=as_of_tx_at,
            max_graph_hops=max_graph_hops,
            max_graph_edges=max_graph_edges,
        )

    def explain_project_decision(self, project_scope: str, entity_name: str) -> dict[str, Any]:
        """Reconstruct decision & supersession timeline for an entity ('Why did X change?')."""
        return self.project_intelligence.explain_decision_history(
            project_scope=project_scope,
            entity_name=entity_name,
        )

    def analyze_change_impact(
        self,
        *,
        project_scope: str,
        input_type: str,
        input_reference: str,
        raw_content: str | None = None,
        max_depth: int = 4,
        max_nodes: int = 250,
        max_edges: int = 500,
        max_paths: int = 100,
    ) -> Any:
        """Analyze deterministic direct/indirect change impact across 10 canonical UPIS dimensions."""
        return self.project_intelligence.analyze_change_impact(
            project_scope=project_scope,
            input_type=input_type,
            input_reference=input_reference,
            raw_content=raw_content,
            max_depth=max_depth,
            max_nodes=max_nodes,
            max_edges=max_edges,
            max_paths=max_paths,
        )

    def simulate_architecture_change(
        self,
        *,
        project_scope: str,
        proposed_changes: dict[str, Any],
    ) -> Any:
        """Run a non-mutating DRY_RUN architecture compatibility simulation on a project snapshot."""
        return self.project_intelligence.simulate_architecture_change(
            project_scope=project_scope,
            proposed_changes=proposed_changes,
        )

    def analyze_requirement_traceability(
        self,
        *,
        project_scope: str,
        project_root: Path | str | None = None,
        stale_after_hours: float | None = None,
    ) -> Any:
        """Compute verifiable requirement -> architecture -> code -> test traceability report."""
        return self.project_intelligence.analyze_requirement_traceability(
            project_scope=project_scope,
            project_root=project_root,
            stale_after_hours=stale_after_hours,
        )

    def rebuild_fts_index(self) -> dict[str, int]:
        """Deterministically rebuild `memory_fts` from canonical tables inside a transaction."""
        from unimemory.db import db_transaction, upsert_fts_entry

        counts = {
            "working": 0,
            "episodic": 0,
            "semantic": 0,
            "codebase_vfs": 0,
            "procedural": 0,
            "project_knowledge": 0,
        }
        with db_transaction(self.conn, immediate=True):
            self.conn.execute("DELETE FROM memory_fts;")

            for r in self.conn.execute("SELECT key, project_scope, value_json FROM working_context").fetchall():
                upsert_fts_entry(
                    self.conn,
                    doc_id=f"{r['project_scope']}:{r['key']}",
                    tier_name="working",
                    entity_key=r["key"],
                    content_text=r["value_json"],
                    project=r["project_scope"],
                )
                counts["working"] += 1

            for r in self.conn.execute("SELECT episode_id, project, goal, failure_signature, root_cause_lesson FROM episodic_ledger").fetchall():
                upsert_fts_entry(
                    self.conn,
                    doc_id=r["episode_id"],
                    tier_name="episodic",
                    entity_key=r["failure_signature"] or r["goal"],
                    content_text=f"{r['goal']} {r['failure_signature'] or ''} {r['root_cause_lesson']}",
                    project=r["project"],
                )
                counts["episodic"] += 1

            for r in self.conn.execute("SELECT fact_id, subject, predicate, object FROM semantic_triplets WHERE is_current = 1").fetchall():
                upsert_fts_entry(
                    self.conn,
                    doc_id=r["fact_id"],
                    tier_name="semantic",
                    entity_key=f"{r['subject']} {r['object']}",
                    content_text=f"{r['subject']} {r['predicate']} {r['object']}",
                    project="GLOBAL",
                )
                counts["semantic"] += 1

            for r in self.conn.execute("SELECT symbol_id, project, file_path, symbol_name, symbol_type, doc_summary FROM codebase_symbols_vfs").fetchall():
                upsert_fts_entry(
                    self.conn,
                    doc_id=f"{r['project']}:{r['symbol_name']}:{r['file_path']}",
                    tier_name="codebase_vfs",
                    entity_key=r["symbol_name"],
                    content_text=f"{r['symbol_type']} {r['symbol_name']} in {r['file_path']} {r['doc_summary'] or ''}",
                    project=r["project"],
                )
                counts["codebase_vfs"] += 1

            for r in self.conn.execute("SELECT rule_id, project_scope, category, title, rule_text FROM procedural_invariants WHERE status = 'ACTIVE'").fetchall():
                upsert_fts_entry(
                    self.conn,
                    doc_id=r["rule_id"],
                    tier_name="procedural",
                    entity_key=r["title"],
                    content_text=f"{r['category']} {r['title']} {r['rule_text']}",
                    project=r["project_scope"],
                )
                counts["procedural"] += 1

            for r in self.conn.execute(
                "SELECT knowledge_id, project_scope, entity_type, canonical_name, description, plan_status, implementation_status, verification_status FROM project_knowledge WHERE is_current = 1"
            ).fetchall():
                upsert_fts_entry(
                    self.conn,
                    doc_id=r["knowledge_id"],
                    tier_name="project_knowledge",
                    entity_key=r["canonical_name"],
                    content_text=f"{r['entity_type']} {r['canonical_name']} {r['description']} Plan={r['plan_status']} Impl={r['implementation_status']} Ver={r['verification_status']}",
                    project=r["project_scope"],
                )
                counts["project_knowledge"] += 1

        return counts

    def get_project_conflicts(self, project_scope: str = "GLOBAL", status: str = "OPEN"):
        return self.project_intelligence.list_conflicts(project_scope=project_scope, status=status)

    def resolve_project_conflict(self, conflict_id: str, resolved_by: str, resolution_note: str):
        return self.project_intelligence.resolve_conflict(conflict_id, resolved_by, resolution_note)

    def get_project_history(self, project_scope: str, canonical_name: str):
        return self.project_intelligence.get_history(project_scope, canonical_name)

    def get_knowledge_provenance(self, knowledge_id: str):
        return self.project_intelligence.get_provenance(knowledge_id)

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
    env_db = os.environ.get("UNICORTEX_BRAIN_MEMORY_DB")
    expected_db = Path(env_db) if env_db else BRAIN_MEMORY_DB
    if _ENGINE_INSTANCE is None or _ENGINE_INSTANCE.db_path != expected_db:
        _ENGINE_INSTANCE = UniMemoryEngine(db_path=expected_db)
    return _ENGINE_INSTANCE
