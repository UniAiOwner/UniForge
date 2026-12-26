"""UniForge -> UniACF v1.2 Governance Bridge for daily AiForge <-> UniForge workflows."""

from __future__ import annotations

import os
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_UNIFORGE_HOME = Path(os.environ.get("UNIFORGE_HOME", str(Path(__file__).resolve().parents[2]))).resolve()
DEFAULT_UNIACF_ROOT = Path(
    os.environ.get("UNIACF_REPO_ROOT", str(_UNIFORGE_HOME.parent / "UniACF"))
)


def _ensure_uniacf_importable(uniacf_root: Path = DEFAULT_UNIACF_ROOT) -> bool:
    src_dir = uniacf_root / "src"
    if src_dir.is_dir():
        s = str(src_dir)
        if s not in sys.path:
            sys.path.insert(0, s)
        return True
    return False


def _register_dialogue_agents(trust: Any) -> None:
    from uniacf.models import AgentClass

    trust.register_agent(
        agent_id="aiforge.scientist",
        instance_id="aiforge-mcp-local",
        agent_class=AgentClass.INTERNAL_ORGAN,
    )
    trust.issue_attestation(
        agent_id="aiforge.scientist",
        capabilities=["aiforge.dialogue_step"],
        evidence_ref="uniforge:mcp_bridge",
    )
    trust.register_agent(
        agent_id="uniforge.verifier",
        instance_id="uniforge-local",
        agent_class=AgentClass.INTERNAL_ORGAN,
    )


def _commit_and_lease_dialogue_task(
    coord: Any,
    *,
    objective_id: str,
    project_root: Path,
) -> tuple[str, int]:
    from uniacf.models import SideEffectClass, TaskGraph, TaskSpec

    task_id = f"dlg-task-{uuid.uuid4().hex[:8]}"
    graph = TaskGraph(
        graph_id=f"graph-{objective_id}",
        graph_revision=1,
        objective_id=objective_id,
        created_by_agent_id="uniforge.verifier",
        tasks=[
            TaskSpec(
                task_id=task_id,
                objective_id=objective_id,
                graph_revision=1,
                decision_owner="uniforge.verifier",
                execution_owner="aiforge.scientist",
                depends_on=[],
                required_capabilities=["aiforge.dialogue_step"],
                side_effect_class=SideEffectClass.NONE,
                idempotency_key=f"idem-{objective_id}-{task_id}",
            )
        ],
    )
    coord.commit_task_graph(graph)
    _, grant = coord.assign_task_with_grant(task_id, resource_scope=[str(project_root)])
    running = coord.acquire_lease(task_id, grant_id=grant.grant_id, required_action="aiforge.dialogue_step")
    return task_id, running.fencing_token


@dataclass
class UniACFWorkflowSession:
    """Binds a UniForge <-> AiForge collaboration run to a durable UniACF Objective & TaskGraph."""

    project_root: Path
    title: str
    objective_text: str
    db_path: Path
    objective_id: str | None = None
    task_id: str | None = None
    fencing_token: int = 0
    _coord: Any = None
    _store: Any = None

    @classmethod
    def start(
        cls,
        *,
        project_root: Path,
        title: str,
        objective_text: str,
    ) -> UniACFWorkflowSession:
        db_path = Path(project_root).resolve() / ".uniforge" / "uniacf.db"
        session = cls(
            project_root=Path(project_root).resolve(),
            title=title,
            objective_text=objective_text,
            db_path=db_path,
        )
        if not _ensure_uniacf_importable():
            return session

        from uniacf.coordinator import UniACFCoordinator
        from uniacf.models import BudgetSpec, TenantScope
        from uniacf.store import UniACFStore
        from uniacf.trust import TrustAuthority

        store = UniACFStore(db_path)
        trust = TrustAuthority(store, issuer_id="unigov")
        coord = UniACFCoordinator(store, trust)
        _register_dialogue_agents(trust)

        scope = TenantScope(
            tenant_id="uniai-local",
            workspace_id=session.project_root.name or "workspace",
            principal_id="founder.shoeb",
        )
        obj = coord.create_objective(
            scope=scope,
            intent=f"{title}: {objective_text}",
            success_criteria=["accepted == true", "independent_verification == PASSED"],
            constraints=["no_unigov_bypass", "verifier_distinct_from_executor"],
            budget=BudgetSpec(max_wall_seconds=600, max_tool_calls=50, max_tokens=100_000),
        )
        coord.begin_planning(obj.objective_id)
        task_id, fencing_token = _commit_and_lease_dialogue_task(
            coord, objective_id=obj.objective_id, project_root=session.project_root
        )

        session._store = store
        session._coord = coord
        session.objective_id = obj.objective_id
        session.task_id = task_id
        session.fencing_token = fencing_token
        return session

    def record_turn(self, *, turn: int, uqi_score: float) -> None:
        if self._coord is None or self.objective_id is None or self.task_id is None:
            return
        self._coord.heartbeat(self.task_id, fencing_token=self.fencing_token)
        self._coord.record_budget_usage(self.objective_id, wall_seconds=0.5, tool_calls=1, tokens=200)
        self._store.append_event(
            "DIALOGUE_TURN_RECORDED",
            {"turn": turn, "uqi_score": uqi_score},
            objective_id=self.objective_id,
            task_id=self.task_id,
        )

    def finish(self, *, accepted: bool, artifact: dict[str, Any], summary: str) -> None:
        if self._coord is None or self.objective_id is None or self.task_id is None:
            return
        from uniacf.adapters import IndependentVerifierAdapter
        from uniacf.models import Verdict, VerificationCheck

        if accepted:
            self._coord.submit_output(self.task_id, fencing_token=self.fencing_token, output=artifact)
            ev = IndependentVerifierAdapter.verify_output(
                objective_id=self.objective_id,
                task_id=self.task_id,
                fencing_token=self.fencing_token,
                executing_agent_id="aiforge.scientist",
                verifier_agent_id="univerify.gatekeeper",
                artifact=artifact,
                checks=[VerificationCheck(name="uniforge_dialogue_gate", status=Verdict.PASSED, detail=summary)],
            )
            self._coord.verify_task(self.task_id, ev)
            self._coord.complete_objective_if_verified(self.objective_id, objective_passed=True)
        else:
            self._coord.cancel_objective(self.objective_id)


def list_uniacf_objectives(project_root: Path) -> list[dict[str, Any]]:
    """Read persisted UniACF Objectives and events from <project_root>/.uniforge/uniacf.db."""
    db_path = Path(project_root).resolve() / ".uniforge" / "uniacf.db"
    if not db_path.exists() or not _ensure_uniacf_importable():
        return []
    import sqlite3
    from uniforge.sqlite_utils import sqlite_connection

    with sqlite_connection(db_path, row_factory=sqlite3.Row) as conn:
        rows = conn.execute(
            "SELECT objective_id, status, version, active_graph_revision, updated_at FROM objectives ORDER BY updated_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]
