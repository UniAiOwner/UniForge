"""
UniMemory Engine Facade
=======================
Primary high-level API for the UniMemory Substrate.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from unimemory.beacon import BeaconManager
from unimemory.codebase_vfs import CodebaseVFSManager
from unimemory.config import BRAIN_MEMORY_DB
from unimemory.db import ConnectionMode, get_db_connection, init_db
from unimemory.engine_maintenance import (
    apply_retention_and_decay_pass,
    compute_doctor_report,
    consolidate_recurring_episodes_records,
    rebuild_fts_index_records,
)
from unimemory.engine_pi_mixin import ProjectIntelligenceEngineMixin
from unimemory.episodic import EpisodicMemoryManager
from unimemory.models import BeaconDriftCheckResult, CognitiveBeacon, MemoryRecallResult
from unimemory.procedural import ProceduralMemoryManager
from unimemory.project_intelligence import ProjectIntelligenceEngine
from unimemory.retriever import UnifiedRetriever
from unimemory.semantic import SemanticGraphManager
from unimemory.working import WorkingMemoryManager


class UniMemoryEngine(ProjectIntelligenceEngineMixin):

    def __init__(
        self,
        db_path: Path | None = None,
        read_only: bool = False,
        *,
        project_scope: str | None = None,
        expected_database_path: Path | str | None = None,
    ):
        env_db = os.environ.get("UNICORTEX_BRAIN_MEMORY_DB")
        self.db_path = Path(db_path) if db_path is not None else (Path(env_db) if env_db else BRAIN_MEMORY_DB)
        self.project_scope = project_scope
        expected_path = (
            Path(expected_database_path).resolve()
            if expected_database_path is not None
            else (self.db_path.resolve() if project_scope is not None else None)
        )
        if project_scope is not None and expected_path != self.db_path.resolve():
            raise ValueError("project-scoped UniMemoryEngine must use its expected database path")
        if read_only:
            self.conn = get_db_connection(self.db_path, mode=ConnectionMode.READ_ONLY)
        else:
            self.conn = init_db(self.db_path)
        self.working = WorkingMemoryManager(self.conn)
        self.episodic = EpisodicMemoryManager(self.conn)
        self.semantic = SemanticGraphManager(
            self.conn,
            project_scope=project_scope,
            expected_database_path=expected_path,
        )
        self.vfs = CodebaseVFSManager(self.conn)
        self.procedural = ProceduralMemoryManager(self.conn)
        self.project_intelligence = ProjectIntelligenceEngine(
            self.conn,
            project_scope=project_scope,
            expected_database_path=expected_path,
        )
        self.retriever = UnifiedRetriever(
            self.conn,
            project_scope=project_scope,
            expected_database_path=expected_path,
        )
        self.beacon = BeaconManager(db_conn=self.conn, db_path=self.db_path)
        if not read_only:
            self.project_intelligence.recover_incomplete_runs()

    def _resolve_project_scope(self, requested: str | None) -> str | None:
        """Prevent a registry-bound engine from escaping its project namespace."""
        if self.project_scope is None:
            return requested
        if requested is None or requested == "GLOBAL":
            return self.project_scope
        if requested != self.project_scope:
            raise PermissionError(
                f"UniMemory engine scope '{self.project_scope}' cannot access project_scope '{requested}'"
            )
        return self.project_scope

    def _assert_project_root(self, project_root: Path | str) -> None:
        bound_root = getattr(self, "project_root", None)
        if bound_root is not None and Path(project_root).expanduser().resolve() != bound_root:
            raise PermissionError(
                f"UniMemory project '{self.project_scope}' cannot operate on workspace '{project_root}'"
            )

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
        top_k: int = 5,
    ) -> MemoryRecallResult:
        """Sub-15ms multi-tier hybrid recall."""
        return self.retriever.recall(
            query=query,
            project_scope=self._resolve_project_scope(project_scope),
            top_k=top_k,
        )

    def store_fact(
        self,
        subject: str,
        predicate: str,
        target_object: str,
        confidence: float = 1.0,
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
        status: str = "SUCCESS",
    ) -> dict[str, Any]:
        """Stores an episodic execution trace for Law-STARK failure blocking."""
        if self.project_scope is not None and project != self.project_scope:
            raise PermissionError(
                f"UniMemory engine scope '{self.project_scope}' cannot record episode for '{project}'"
            )
        ep = self.episodic.record_episode(
            project=project,
            goal=goal,
            steps_taken=steps_taken,
            errors_encountered=errors_encountered,
            root_cause_lesson=root_cause_lesson,
            status=status,
        )
        return ep.model_dump()

    def set_working(
        self,
        key: str,
        value: Any,
        project_scope: str = "GLOBAL",
        priority: int = 1,
    ) -> dict[str, Any]:
        """Sets working memory context."""
        item = self.working.set(key, value, self._resolve_project_scope(project_scope) or project_scope, priority)
        return item.model_dump()

    def sync_project(self, project_path: Path, project_name: str | None = None) -> dict[str, Any]:
        """Indexes source code symbols and AST elements for a project."""
        p_path = Path(project_path)
        self._assert_project_root(p_path)
        p_name = project_name or p_path.name
        return self.vfs.index_project(project_name=p_name, project_path=p_path)

    def set_beacon(
        self,
        mission_name: str,
        parent_goal: str,
        active_milestone: str,
        in_scope_paths: list[str],
        forbidden_domains: list[str],
    ) -> CognitiveBeacon:
        """Sets and activates a new Cognitive Beacon anchor."""
        return self.beacon.set_active_beacon(
            mission_name=mission_name,
            parent_goal=parent_goal,
            active_milestone=active_milestone,
            in_scope_paths=in_scope_paths,
            forbidden_domains=forbidden_domains,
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
        return compute_doctor_report(
            self.conn,
            self.db_path,
            self.get_beacon(),
            self.project_intelligence.diagnostics(),
        )

    def rebuild_fts_index(self) -> dict[str, int]:
        """Deterministically rebuild `memory_fts` from canonical tables inside a transaction."""
        return rebuild_fts_index_records(self.conn)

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
        return consolidate_recurring_episodes_records(
            self.conn,
            self.episodic,
            self.procedural,
            project=project,
            min_recurrence=min_recurrence,
            impact_level=impact_level,
        )

    def apply_retention_and_decay(self) -> dict[str, int]:
        """
        Deterministic forgetting & archival pass:
        1. Removes expired non-PINNED working_context items and cleans their FTS5 entries.
        2. Retires obsolete low-confidence (< 0.15) active semantic facts into historical state.
        """
        return apply_retention_and_decay_pass(self.conn, self.semantic)


_ENGINE_INSTANCE: UniMemoryEngine | None = None


def get_engine() -> UniMemoryEngine:
    global _ENGINE_INSTANCE
    env_db = os.environ.get("UNICORTEX_BRAIN_MEMORY_DB")
    expected_db = Path(env_db) if env_db else BRAIN_MEMORY_DB
    if _ENGINE_INSTANCE is None or _ENGINE_INSTANCE.db_path != expected_db:
        _ENGINE_INSTANCE = UniMemoryEngine(db_path=expected_db)
    return _ENGINE_INSTANCE


__all__ = ["UniMemoryEngine", "get_engine"]
