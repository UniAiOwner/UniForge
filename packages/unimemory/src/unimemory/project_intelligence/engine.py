"""
UniMemory Project Intelligence Engine (`ProjectIntelligenceEngine`).

Provides:
- `sync_project_knowledge(project_path, project_scope)`
- Root confinement & symlink-escape denial
- Crash-safe SQLite transactions + `project_processing_runs` tracking
- Deleted source cleanup (retires FTS entries)
- Project state, conflict inspection/resolution, provenance, history, and diagnostics
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from unimemory.db import get_db_connection
from unimemory.models import ProjectKnowledgeItem
from unimemory.project_intelligence.engine_queries import (
    compute_diagnostics,
    get_document_versions_rows,
    get_history_rows,
    get_project_state_rows,
    get_provenance_record,
    list_conflict_rows,
    query_project_state_at,
    recover_incomplete_runs_records,
    resolve_conflict_record,
    row_to_knowledge_item,
)
from unimemory.project_intelligence.reconciler import KnowledgeReconciler
from unimemory.project_intelligence.resolution import EntityResolver
from unimemory.project_intelligence.sync_pipeline import (
    IGNORED_DIRS,
    MAX_CHUNK_CHARS,
    MAX_SOURCE_BYTES,
    SUPPORTED_EXTENSIONS,
    chunk_large_text as _chunk_large_text,
    run_sync_project_knowledge,
    source_id as _source_id,
)
from unimemory.project_intelligence.unigov_adapter import UniGovReadOnlyAdapter


class ProjectIntelligenceEngine:
    """Orchestrates deterministic project understanding, reconciliation, and state queries."""

    def __init__(
        self,
        db_conn: sqlite3.Connection | None = None,
        *,
        project_scope: str | None = None,
        expected_database_path: Path | str | None = None,
    ):
        self._conn = db_conn
        self.project_scope = project_scope
        self.expected_database_path = (
            Path(expected_database_path).resolve()
            if expected_database_path is not None
            else None
        )
        if project_scope is not None and self.expected_database_path is None:
            raise ValueError("project-scoped ProjectIntelligenceEngine requires an expected database path")

    def _get_conn(self) -> sqlite3.Connection:
        conn = (
            self._conn
            if self._conn is not None
            else get_db_connection(self.expected_database_path)
            if self.expected_database_path is not None
            else get_db_connection()
        )
        if self.expected_database_path is not None:
            row = conn.execute("PRAGMA database_list").fetchone()
            actual_path = str(row[2]) if row and row[2] else ""
            if not actual_path or Path(actual_path).resolve() != self.expected_database_path:
                raise PermissionError(
                    f"ProjectIntelligenceEngine scope '{self.project_scope}' is bound to a different database"
                )
        return conn

    def _new_reconciler(self, conn: sqlite3.Connection | None = None) -> KnowledgeReconciler:
        return KnowledgeReconciler(
            conn if conn is not None else self._get_conn(),
            project_scope=self.project_scope,
            expected_database_path=self.expected_database_path,
        )

    def _new_proposal_manager(self):
        from unimemory.project_intelligence.proposals import KnowledgeProposalManager

        return KnowledgeProposalManager(
            self._get_conn(),
            project_scope=self.project_scope,
            expected_database_path=self.expected_database_path,
        )

    def sync_project_knowledge(
        self,
        project_path: Path | str,
        project_scope: str = "GLOBAL",
        *,
        fail_at_stage: str | None = None,
        target_files: list[str] | tuple[str, ...] | None = None,
    ) -> dict[str, Any]:
        """
        Incrementally synchronize project documents and code into UniMemory:
        Discover -> Validate -> Read -> Hash -> Parse -> Extract -> Reconcile -> Persist -> Index -> Verify.
        """
        conn = self._get_conn()
        reconciler = self._new_reconciler(conn)
        return run_sync_project_knowledge(
            conn,
            reconciler,
            project_path,
            project_scope=project_scope,
            fail_at_stage=fail_at_stage,
            target_files=target_files,
        )

    @staticmethod
    def _row_to_item(r: sqlite3.Row) -> ProjectKnowledgeItem:
        return row_to_knowledge_item(r)

    def get_project_state(self, project_scope: str = "GLOBAL") -> list[ProjectKnowledgeItem]:
        return get_project_state_rows(self._get_conn(), project_scope=project_scope)

    def query_state_at(
        self,
        project_scope: str = "GLOBAL",
        valid_at: str | None = None,
        tx_at: str | None = None,
    ) -> list[ProjectKnowledgeItem]:
        """Reconstruct bitemporal project knowledge state at optional valid_at / tx_at timestamps."""
        return query_project_state_at(
            self._get_conn(),
            project_scope=project_scope,
            valid_at=valid_at,
            tx_at=tx_at,
        )

    def get_document_versions(
        self,
        project_scope: str = "GLOBAL",
        relative_path: str | None = None,
    ) -> list[dict[str, Any]]:
        """Return immutable document version history for a project (or specific path)."""
        return get_document_versions_rows(
            self._get_conn(),
            project_scope=project_scope,
            relative_path=relative_path,
        )

    def get_history(self, project_scope: str, canonical_name: str) -> list[ProjectKnowledgeItem]:
        return get_history_rows(self._get_conn(), project_scope, canonical_name)

    def list_conflicts(self, project_scope: str = "GLOBAL", status: str = "OPEN") -> list[dict[str, Any]]:
        return list_conflict_rows(self._get_conn(), project_scope=project_scope, status=status)

    def resolve_conflict(self, conflict_id: str, resolved_by: str, resolution_note: str) -> dict[str, Any]:
        return resolve_conflict_record(self._get_conn(), conflict_id, resolved_by, resolution_note)

    def get_provenance(self, knowledge_id: str) -> dict[str, Any] | None:
        return get_provenance_record(self._get_conn(), knowledge_id)

    def recover_incomplete_runs(self, project_scope: str | None = None) -> int:
        """Mark interrupted RUNNING runs as FAILED so startup state is clean and auditable."""
        return recover_incomplete_runs_records(self._get_conn(), project_scope=project_scope)

    def diagnostics(self, project_scope: str | None = None) -> dict[str, Any]:
        return compute_diagnostics(self._get_conn(), project_scope=project_scope)

    def resolve_entity_name(self, project_scope: str, name: str, *, fuzzy_threshold: float = 0.72) -> dict[str, Any]:
        return EntityResolver(self._get_conn()).resolve_entity_name(
            project_scope=project_scope,
            name=name,
            fuzzy_threshold=fuzzy_threshold,
        )

    def list_entity_candidates(self, project_scope: str, status: str = "PENDING") -> list[dict[str, Any]]:
        return EntityResolver(self._get_conn()).list_candidates(project_scope=project_scope, status=status)

    def accept_entity_candidate(self, candidate_id: str) -> dict[str, Any]:
        return EntityResolver(self._get_conn()).accept_candidate(candidate_id)

    def reject_entity_candidate(self, candidate_id: str) -> dict[str, Any]:
        return EntityResolver(self._get_conn()).reject_candidate(candidate_id)

    def sync_unigov_plan(self, project_root: Path | str, project_scope: str = "GLOBAL") -> dict[str, Any]:
        return UniGovReadOnlyAdapter().sync_into_project_intelligence(
            intelligence_conn=self._get_conn(),
            project_root=project_root,
            project_scope=project_scope,
            expected_database_path=self.expected_database_path,
        )

    def stage_knowledge_proposal(
        self,
        *,
        project_scope: str,
        project_root: Path | str,
        relative_path: str,
        actor_id: str = "um-pie-agent",
        as_of_valid_at: str | None = None,
        as_of_tx_at: str | None = None,
    ) -> dict[str, Any]:
        return self._new_proposal_manager().stage_document_proposal(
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
    ) -> dict[str, Any]:
        return self._new_proposal_manager().decide_proposal(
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
    ) -> dict[str, Any]:
        return self._new_proposal_manager().reopen_deferred_proposal(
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
    ) -> dict[str, Any]:
        return self._new_proposal_manager().integrate_proposal(
            proposal_id=proposal_id,
            project_scope=project_scope,
            project_root=project_root,
            expected_revision=expected_revision,
            expected_content_hash=expected_content_hash,
            auto_index=auto_index,
            fail_at_stage=fail_at_stage,
        )

    def get_knowledge_proposal(self, proposal_id: str, *, project_scope: str | None = None) -> dict[str, Any]:
        return self._new_proposal_manager().get_proposal(proposal_id, project_scope=project_scope)

    def list_knowledge_proposals(
        self,
        project_scope: str,
        *,
        lifecycle_status: str | None = None,
    ) -> list[dict[str, Any]]:
        return self._new_proposal_manager().list_proposals(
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
        from unimemory.project_intelligence.context_retriever import ProjectContextAssembler

        return ProjectContextAssembler(self._get_conn()).recall_project_context(
            project_scope=project_scope,
            query=query,
            top_k=top_k,
            as_of_valid_at=as_of_valid_at,
            as_of_tx_at=as_of_tx_at,
            max_graph_hops=max_graph_hops,
            max_graph_edges=max_graph_edges,
        )

    def explain_decision_history(self, project_scope: str, entity_name: str) -> dict[str, Any]:
        from unimemory.project_intelligence.context_retriever import ProjectContextAssembler

        return ProjectContextAssembler(self._get_conn()).explain_decision_history(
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
        from unimemory.project_intelligence.impact import ChangeImpactEngine

        return ChangeImpactEngine(self._get_conn()).analyze_change_impact(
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
        from unimemory.project_intelligence.impact import ChangeImpactEngine

        return ChangeImpactEngine(self._get_conn()).simulate_architecture_change(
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
        from unimemory.project_intelligence.traceability import RequirementTraceabilityEngine

        return RequirementTraceabilityEngine(self._get_conn()).analyze_requirement_traceability(
            project_scope=project_scope,
            project_root=project_root,
            stale_after_hours=stale_after_hours,
        )


__all__ = [
    "IGNORED_DIRS",
    "MAX_CHUNK_CHARS",
    "MAX_SOURCE_BYTES",
    "ProjectIntelligenceEngine",
    "SUPPORTED_EXTENSIONS",
    "_chunk_large_text",
    "_source_id",
]
