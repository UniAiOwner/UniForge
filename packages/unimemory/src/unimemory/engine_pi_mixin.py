"""
Project Intelligence & UPIS delegation mixin for UniMemoryEngine.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any


class ProjectIntelligenceEngineMixin:
    """Provides Project Intelligence (UM-PIE & UPIS) facade methods on UniMemoryEngine."""

    def sync_project_knowledge(
        self,
        project_path: Path | str,
        project_scope: str = "GLOBAL",
        *,
        target_files: list[str] | tuple[str, ...] | None = None,
    ) -> dict[str, Any]:
        """Synchronize project plans, ADRs, reports, and source files via UM-PIE."""
        self._assert_project_root(project_path)
        return self.project_intelligence.sync_project_knowledge(
            project_path=project_path,
            project_scope=self._resolve_project_scope(project_scope),
            target_files=target_files,
        )

    def get_project_state(self, project_scope: str = "GLOBAL"):
        return self.project_intelligence.get_project_state(project_scope=self._resolve_project_scope(project_scope))

    def query_project_state_at(
        self,
        project_scope: str = "GLOBAL",
        valid_at: str | None = None,
        tx_at: str | None = None,
    ):
        return self.project_intelligence.query_state_at(
            project_scope=self._resolve_project_scope(project_scope),
            valid_at=valid_at,
            tx_at=tx_at,
        )

    def get_document_versions(
        self,
        project_scope: str = "GLOBAL",
        relative_path: str | None = None,
    ):
        return self.project_intelligence.get_document_versions(
            project_scope=self._resolve_project_scope(project_scope),
            relative_path=relative_path,
        )

    def resolve_project_entity(self, project_scope: str, name: str, *, fuzzy_threshold: float = 0.72):
        return self.project_intelligence.resolve_entity_name(
            project_scope=self._resolve_project_scope(project_scope),
            name=name,
            fuzzy_threshold=fuzzy_threshold,
        )

    def list_entity_candidates(self, project_scope: str, status: str = "PENDING"):
        return self.project_intelligence.list_entity_candidates(
            project_scope=self._resolve_project_scope(project_scope),
            status=status,
        )

    def accept_entity_candidate(self, candidate_id: str):
        return self.project_intelligence.accept_entity_candidate(candidate_id)

    def reject_entity_candidate(self, candidate_id: str):
        return self.project_intelligence.reject_entity_candidate(candidate_id)

    def sync_unigov_plan(self, project_root: Path | str, project_scope: str = "GLOBAL"):
        self._assert_project_root(project_root)
        return self.project_intelligence.sync_unigov_plan(
            project_root=project_root,
            project_scope=self._resolve_project_scope(project_scope),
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
    ):
        self._assert_project_root(project_root)
        return self.project_intelligence.stage_knowledge_proposal(
            project_scope=self._resolve_project_scope(project_scope),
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
            project_scope=self._resolve_project_scope(project_scope),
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
            project_scope=self._resolve_project_scope(project_scope),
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
        if project_root is not None:
            self._assert_project_root(project_root)
        return self.project_intelligence.integrate_knowledge_proposal(
            proposal_id=proposal_id,
            project_scope=self._resolve_project_scope(project_scope),
            project_root=project_root,
            expected_revision=expected_revision,
            expected_content_hash=expected_content_hash,
            auto_index=auto_index,
            fail_at_stage=fail_at_stage,
        )

    def get_knowledge_proposal(self, proposal_id: str, *, project_scope: str | None = None):
        return self.project_intelligence.get_knowledge_proposal(
            proposal_id,
            project_scope=self._resolve_project_scope(project_scope),
        )

    def list_knowledge_proposals(self, project_scope: str, *, lifecycle_status: str | None = None):
        return self.project_intelligence.list_knowledge_proposals(
            project_scope=self._resolve_project_scope(project_scope),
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
            project_scope=self._resolve_project_scope(project_scope),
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
            project_scope=self._resolve_project_scope(project_scope),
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
            project_scope=self._resolve_project_scope(project_scope),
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
            project_scope=self._resolve_project_scope(project_scope),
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
            project_scope=self._resolve_project_scope(project_scope),
            project_root=project_root,
            stale_after_hours=stale_after_hours,
        )

    def get_project_conflicts(self, project_scope: str = "GLOBAL", status: str = "OPEN"):
        return self.project_intelligence.list_conflicts(
            project_scope=self._resolve_project_scope(project_scope),
            status=status,
        )

    def resolve_project_conflict(self, conflict_id: str, resolved_by: str, resolution_note: str):
        return self.project_intelligence.resolve_conflict(conflict_id, resolved_by, resolution_note)

    def get_project_history(self, project_scope: str, canonical_name: str):
        return self.project_intelligence.get_history(project_scope, canonical_name)

    def get_knowledge_provenance(self, knowledge_id: str):
        return self.project_intelligence.get_provenance(knowledge_id)


__all__ = ["ProjectIntelligenceEngineMixin"]
