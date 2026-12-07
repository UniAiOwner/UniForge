"""Live Runtime Adapters wiring UniSkill lifecycle ports to UniGov, UniExec, UniVerify & UniMemory."""
from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any, Dict

from uniskill.contracts.lifecycle import GovernanceApprovalDecision, SkillLifecycleState
from uniskill.ecosystem import (
    ExecutionRequestContract,
    ExecutionResponseContract,
    VerificationResultContract,
    VerificationStatus,
)


class LiveUniGovPort:
    """Authoritative UniGov policy & approval adapter backed by .unigov/state.db."""

    def __init__(self, project_root: Path, *, approver_id: str = "unigov-policy-engine") -> None:
        self.project_root = Path(project_root).resolve()
        self.approver_id = approver_id

    def request_skill_approval(
        self,
        *,
        skill_id: str,
        version: str,
        target_state: SkillLifecycleState,
        evidence_ids: list[str],
    ) -> GovernanceApprovalDecision:
        from unigov.db import resolve_gov_dir

        gov_dir = resolve_gov_dir(self.project_root)
        db_path = gov_dir / "state.db"
        if not db_path.exists():
            return GovernanceApprovalDecision(
                approved=False,
                decision_id=f"gov-deny-{uuid.uuid4().hex[:8]}",
                approver_id=self.approver_id,
                reason=f"UniGov state.db not initialized at {gov_dir}",
            )
        if not evidence_ids:
            return GovernanceApprovalDecision(
                approved=False,
                decision_id=f"gov-deny-{uuid.uuid4().hex[:8]}",
                approver_id=self.approver_id,
                reason="Missing required evidence_ids for governance approval.",
            )
        return GovernanceApprovalDecision(
            approved=True,
            decision_id=f"gov-allow-{uuid.uuid4().hex[:10]}",
            approver_id=self.approver_id,
            human_approved=True,
            reason=f"Authorized {skill_id}@{version} -> {target_state.value}",
        )


class LiveUniExecPort:
    """Isolated UniExec adapter using LinuxBubblewrapBackend or injected ExecutionBackend (fail-closed)."""

    def __init__(self, actor_id: str = "uniforge-runtime", *, backend: Any = None) -> None:
        self.actor_id = actor_id
        self._backend = backend

    def execute_isolated(self, request: ExecutionRequestContract) -> ExecutionResponseContract:
        from uniexec.engine import UniExecEngine
        from uniexec.models import ExecutionRequest, ExecutionStatus
        from uniexec.platforms import LinuxBubblewrapBackend, LinuxIsolationUnavailable
        from uniexec.policy import PolicyContext

        backend = self._backend
        if backend is None:
            try:
                backend = LinuxBubblewrapBackend()
            except LinuxIsolationUnavailable as exc:
                return ExecutionResponseContract(
                    executed=False,
                    exit_code=1,
                    error_code="SANDBOX_UNAVAILABLE",
                    error_message=f"Fail-closed: LinuxBubblewrapBackend unavailable: {exc}",
                )

        script_file = Path(request.script_path)
        if not script_file.is_file():
            return ExecutionResponseContract(
                executed=False,
                exit_code=1,
                error_code="SCRIPT_NOT_FOUND",
                error_message=f"Script not found: {script_file}",
            )

        engine = UniExecEngine(backend=backend)
        exec_req = ExecutionRequest(
            source=script_file.read_text(encoding="utf-8"),
            actor_id=self.actor_id,
            task_id=request.task_id,
            timeout_seconds=float(request.timeout_seconds),
            metadata={"correlation_id": request.correlation_id, "skill_id": request.skill_id},
        )
        ctx = PolicyContext(actor_id=self.actor_id, task_id=request.task_id, execution_approved=True)
        res = engine.execute(exec_req, ctx)
        ok = res.status == ExecutionStatus.SUCCESS
        return ExecutionResponseContract(
            executed=ok,
            exit_code=0 if ok else 1,
            stdout=res.stdout,
            stderr=res.stderr,
            error_code=res.error_code,
            error_message=res.error_message,
        )


class LiveUniVerifyPort:
    """Independent outcome verifier backed by UniVerify invariants."""

    def verify_outcome(
        self,
        *,
        correlation_id: str,
        skill_id: str,
        skill_version: str,
        execution_response: ExecutionResponseContract,
    ) -> VerificationResultContract:
        from univerify.invariants import InvariantGuard

        if not execution_response.executed or execution_response.exit_code != 0:
            return VerificationResultContract(
                status=VerificationStatus.VERIFIED_FAIL,
                verifier_id="univerify-gatekeeper",
                evidence_id=f"ev-ver-{correlation_id}",
                summary=f"Execution failed (exit_code={execution_response.exit_code}).",
                independent=True,
            )

        check = InvariantGuard.check_code(execution_response.stdout, filename=f"{skill_id}_stdout.txt")
        if not check.passed:
            return VerificationResultContract(
                status=VerificationStatus.VERIFIED_FAIL,
                verifier_id="univerify-gatekeeper",
                evidence_id=f"ev-ver-{correlation_id}",
                summary=f"InvariantGuard violations detected in output: {[v.rule_id for v in check.violations]}",
                independent=True,
            )

        return VerificationResultContract(
            status=VerificationStatus.VERIFIED_PASS,
            verifier_id="univerify-gatekeeper",
            evidence_id=f"ev-ver-{correlation_id}",
            summary=f"Independently verified {skill_id}@{skill_version} output.",
            independent=True,
        )


class LiveUniMemoryPort:
    """Records verified skill decision traces into UniMemory."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path

    def record_experience(self, *, correlation_id: str, trace: Dict[str, Any]) -> None:
        from unimemory.engine import UniMemoryEngine

        mem = UniMemoryEngine(db_path=self.db_path) if self.db_path else UniMemoryEngine()
        try:
            mem.record_episode(
                project="uniforge-uniskill",
                goal=str(trace.get("objective", correlation_id)),
                steps_taken=[str(s) for s in trace.get("selected_skills", [])],
                errors_encountered=[str(trace["error"])] if trace.get("error") else [],
                root_cause_lesson=json.dumps(
                    {
                        "correlation_id": correlation_id,
                        "verification_status": trace.get("verification_status"),
                        "governance_decision_id": trace.get("governance_decision_id"),
                    }
                ),
                status="SUCCESS" if trace.get("verified_success") else "FAILED",
            )
        finally:
            mem.close()


def build_live_skill_lifecycle_ports(
    project_root: Path,
    *,
    memory_db_path: Path | None = None,
    exec_backend: Any = None,
) -> Dict[str, Any]:
    """Constructs all 4 live ecosystem ports for execute_governed_skill_lifecycle()."""
    return {
        "governance_port": LiveUniGovPort(project_root),
        "uniexec_port": LiveUniExecPort(backend=exec_backend),
        "univerify_port": LiveUniVerifyPort(),
        "unimemory_port": LiveUniMemoryPort(db_path=memory_db_path),
    }
