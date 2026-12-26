"""Live Runtime Adapters wiring UniSkill lifecycle ports to UniGov, UniExec, UniVerify & UniMemory."""
from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any, Dict

from uniskill.contracts.lifecycle import (
    GovernanceApprovalDecision,
    HumanApprovalStatus,
    PolicyAuthorizationStatus,
    SkillLifecycleState,
)
from uniskill.ecosystem import (
    ExecutionRequestContract,
    ExecutionResponseContract,
    VerificationResultContract,
    VerificationStatus,
)


class LiveUniGovPort:
    """Authoritative UniGov policy & human-approval adapter backed by .unigov/state.db."""

    def __init__(
        self,
        project_root: Path,
        *,
        require_human_approval: bool = True,
        policy_context: Dict[str, Any] | None = None,
    ) -> None:
        self.project_root = Path(project_root).resolve()
        self.require_human_approval = require_human_approval
        self.policy_context = dict(policy_context or {})

    @staticmethod
    def build_operation_id(skill_id: str, version: str, target_state: SkillLifecycleState) -> str:
        return f"skill.transition:{skill_id}@{version}:{target_state.value}"

    @staticmethod
    def build_scope(
        skill_id: str,
        version: str,
        target_state: SkillLifecycleState,
        evidence_ids: list[str],
    ) -> Dict[str, Any]:
        return {
            "skill_id": skill_id,
            "version": version,
            "target_state": target_state.value,
            "evidence_ids": sorted(evidence_ids),
        }

    def request_skill_approval(
        self,
        *,
        skill_id: str,
        version: str,
        target_state: SkillLifecycleState,
        evidence_ids: list[str],
    ) -> GovernanceApprovalDecision:
        from unigov.db import resolve_gov_dir
        from unigov.governance_approvals import evaluate_governance_approval

        gov_dir = resolve_gov_dir(self.project_root)
        db_path = gov_dir / "state.db"
        operation_id = self.build_operation_id(skill_id, version, target_state)
        scope = self.build_scope(skill_id, version, target_state, evidence_ids)
        result = evaluate_governance_approval(
            db_path,
            operation_id=operation_id,
            operation_type="skill.lifecycle.transition",
            scope=scope,
            evidence_ids=list(evidence_ids),
            require_human_approval=self.require_human_approval,
            policy_context=self.policy_context,
        )
        return GovernanceApprovalDecision(
            approved=bool(result["approved"]),
            decision_id=str(result["decision_id"]),
            approver_id=str(result["approver_id"]),
            human_approved=bool(result["human_approved"]),
            reason=str(result["reason"]),
            expires_at=result.get("expires_at"),
            policy_status=PolicyAuthorizationStatus(result["policy_status"]),
            human_approval_status=HumanApprovalStatus(result["human_approval_status"]),
            approval_request_id=result.get("approval_request_id"),
            operation_id=result.get("operation_id"),
            approver_role=result.get("approver_role"),
            decision_timestamp=result.get("decision_timestamp"),
            approval_scope=dict(result.get("approval_scope") or {}),
            evidence_refs=list(result.get("evidence_refs") or []),
            correlation_id=result.get("correlation_id"),
            policy_context=dict(result.get("policy_context") or {}),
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
        if script_file.is_symlink() or not script_file.is_file():
            return ExecutionResponseContract(
                executed=False,
                exit_code=1,
                error_code="INVALID_SCRIPT_PATH" if script_file.is_symlink() else "SCRIPT_NOT_FOUND",
                error_message=f"Rejected symlink or non-file script path: {script_file}",
            )

        engine = UniExecEngine(backend=backend)
        exec_id = f"exec-{uuid.uuid4().hex[:12]}"
        ws_root = request.workspace_root or str(script_file.resolve().parent.parent)
        ws_id = request.workspace_id or f"ws-{request.skill_id}"
        exec_req = ExecutionRequest(
            source=script_file.read_text(encoding="utf-8"),
            actor_id=self.actor_id,
            task_id=request.task_id,
            timeout_seconds=float(request.timeout_seconds),
            metadata={"correlation_id": request.correlation_id, "skill_id": request.skill_id, "execution_id": exec_id},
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
            execution_id=exec_id,
            workspace_id=ws_id,
            workspace_root=ws_root,
        )


class LiveUniVerifyPort:
    """Artifact-bound independent outcome verifier backed by UniVerify."""

    def __init__(
        self,
        *,
        trusted_task_spec: Any = None,
        test_evidence: Any = None,
        test_exemption: Any = None,
        trusted_workspace_root: Path | None = None,
        trusted_workspace_id: str | None = None,
        backend_available: bool = True,
    ) -> None:
        self.trusted_task_spec = trusted_task_spec
        self.test_evidence = test_evidence
        self.test_exemption = test_exemption
        self.trusted_workspace_root = str(trusted_workspace_root) if trusted_workspace_root else None
        self.trusted_workspace_id = trusted_workspace_id
        self.backend_available = backend_available

    def verify_outcome(
        self,
        *,
        correlation_id: str,
        skill_id: str,
        skill_version: str,
        execution_response: ExecutionResponseContract,
        trusted_task_spec: Any = None,
        test_evidence: Any = None,
        test_exemption: Any = None,
    ) -> VerificationResultContract:
        from univerify.artifact_verifier import (
            ArtifactVerificationVerdict,
            TrustedExecutionContext,
            verify_execution_artifacts,
        )
        from univerify.invariants import InvariantGuard

        ver_id = f"ev-ver-{correlation_id}"
        exec_id = execution_response.execution_id

        if not execution_response.executed or execution_response.exit_code != 0:
            return VerificationResultContract(
                status=VerificationStatus.VERIFIED_FAIL,
                verifier_id="univerify-gatekeeper",
                evidence_id=ver_id,
                verification_id=ver_id,
                execution_id=exec_id,
                verdict=ArtifactVerificationVerdict.FAILED.value,
                failure_reasons=[f"Execution failed (exit_code={execution_response.exit_code})."],
                summary=f"Execution failed (exit_code={execution_response.exit_code}).",
                independent=True,
            )

        check = InvariantGuard.check_code(execution_response.stdout, filename=f"{skill_id}_stdout.txt")
        if not check.passed:
            rules = [v.rule_id for v in check.violations]
            return VerificationResultContract(
                status=VerificationStatus.VERIFIED_FAIL,
                verifier_id="univerify-gatekeeper",
                evidence_id=ver_id,
                verification_id=ver_id,
                execution_id=exec_id,
                verdict=ArtifactVerificationVerdict.FAILED.value,
                failure_reasons=[f"InvariantGuard violations in output: {rules}"],
                summary=f"InvariantGuard violations detected in output: {rules}",
                independent=True,
            )

        spec = trusted_task_spec or self.trusted_task_spec
        ws_root = self.trusted_workspace_root or execution_response.workspace_root
        ws_id = self.trusted_workspace_id or execution_response.workspace_id or f"ws-{skill_id}"
        if spec is None or not ws_root or not exec_id:
            return VerificationResultContract(
                status=VerificationStatus.INCONCLUSIVE,
                verifier_id="univerify-gatekeeper",
                evidence_id=ver_id,
                verification_id=ver_id,
                execution_id=exec_id,
                verdict=ArtifactVerificationVerdict.INCOMPLETE.value,
                failure_reasons=[
                    "INCOMPLETE: Missing trusted execution_id, workspace_root, or task artifact specification; "
                    "stdout-only verification cannot yield VERIFIED_PASS."
                ],
                summary="INCOMPLETE: Artifact-bound verification context missing (stdout-only pass prohibited).",
                independent=True,
            )

        exec_ctx = TrustedExecutionContext(
            execution_id=exec_id,
            workspace_id=ws_id,
            workspace_root=ws_root,
            producer_id="uniforge-live-exec",
            correlation_id=correlation_id,
        )
        bundle = verify_execution_artifacts(
            verification_id=ver_id,
            exec_context=exec_ctx,
            task_spec=spec,
            test_evidence=test_evidence or self.test_evidence,
            test_exemption=test_exemption or self.test_exemption,
            backend_available=self.backend_available,
        )

        if bundle.verdict == ArtifactVerificationVerdict.VERIFIED:
            mapped_status = VerificationStatus.VERIFIED_PASS
        elif bundle.verdict == ArtifactVerificationVerdict.FAILED:
            mapped_status = VerificationStatus.VERIFIED_FAIL
        else:
            mapped_status = VerificationStatus.INCONCLUSIVE

        return VerificationResultContract(
            status=mapped_status,
            verifier_id="univerify-gatekeeper",
            evidence_id=ver_id,
            verification_id=bundle.verification_id,
            execution_id=bundle.execution_id,
            verified_digest=bundle.bundle_digest,
            artifact_evidence=[r.model_dump() for r in bundle.artifact_records],
            test_evidence_refs=list(bundle.test_evidence_refs),
            failure_reasons=list(bundle.failure_reasons),
            verdict=bundle.verdict.value,
            summary=(
                f"Artifact-bound verification {bundle.verdict.value} for {skill_id}@{skill_version} "
                f"(digest={bundle.bundle_digest[:12]})."
                if bundle.verdict == ArtifactVerificationVerdict.VERIFIED
                else f"{bundle.verdict.value}: {'; '.join(bundle.failure_reasons)}"
            ),
            independent=True,
        )


class LiveUniMemoryPort:
    """Records verified skill decision traces into UniMemory and optional AgentTurnLedger."""

    def __init__(
        self,
        db_path: Path | None = None,
        *,
        turn_ledger_db_path: Path | None = None,
        workspace_root: Path | None = None,
    ) -> None:
        self.db_path = db_path
        self.turn_ledger_db_path = turn_ledger_db_path
        self.workspace_root = workspace_root

    def record_experience(self, *, correlation_id: str, trace: Dict[str, Any]) -> None:
        from unimemory.engine import UniMemoryEngine

        if self.db_path is not None:
            mem = UniMemoryEngine(db_path=self.db_path)
            memory_project = "uniforge-uniskill"
        elif self.workspace_root is not None:
            from uniforge.memory_routing import open_project_memory_engine

            mem = open_project_memory_engine(self.workspace_root, register_if_missing=True)
            memory_project = self.workspace_root.resolve().name
        else:
            # No workspace/project identity was supplied: preserve the explicit platform-global ledger.
            mem = UniMemoryEngine()
            memory_project = "uniforge-uniskill"
        try:
            mem.record_episode(
                project=memory_project,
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

        if self.turn_ledger_db_path is not None:
            from unigov.turn_ledger import AgentTurnLedger, TurnStatus

            ledger = AgentTurnLedger(
                self.turn_ledger_db_path, workspace_root=self.workspace_root
            )
            turn = ledger.start_turn(
                task_id=str(trace.get("task_id", correlation_id)),
                execution_id=str(trace.get("execution_id", correlation_id)),
                agent_id="uniforge-skill-runtime",
                summary={"objective": str(trace.get("objective", correlation_id))},
            )
            ledger.record_decision(
                turn_id=turn["turn_id"],
                decision_id=str(trace.get("governance_decision_id") or correlation_id),
                decision_type="SKILL_LIFECYCLE",
                summary=str(trace.get("objective", correlation_id)),
                evidence_refs=[str(x) for x in trace.get("evidence_refs", [])],
                outcome="SUCCESS" if trace.get("verified_success") else "FAILED",
            )
            ledger.record_governance_ref(
                turn_id=turn["turn_id"],
                approval_request_id=trace.get("approval_request_id"),
                credential_id=trace.get("credential_id"),
                verification_outcome=str(trace.get("verification_status", "UNKNOWN")),
            )
            target = TurnStatus.COMPLETED if trace.get("verified_success") else TurnStatus.FAILED
            ledger.transition_turn(turn_id=turn["turn_id"], target_status=target)


def build_live_skill_lifecycle_ports(
    project_root: Path,
    *,
    memory_db_path: Path | None = None,
    turn_ledger_db_path: Path | None = None,
    exec_backend: Any = None,
    require_human_approval: bool = True,
    policy_context: Dict[str, Any] | None = None,
    verify_task_spec: Any = None,
    verify_test_evidence: Any = None,
    verify_test_exemption: Any = None,
    trusted_workspace_root: Path | None = None,
    trusted_workspace_id: str | None = None,
    verify_backend_available: bool = True,
) -> Dict[str, Any]:
    """Constructs all 4 live ecosystem ports for execute_governed_skill_lifecycle()."""
    return {
        "governance_port": LiveUniGovPort(
            project_root,
            require_human_approval=require_human_approval,
            policy_context=policy_context,
        ),
        "uniexec_port": LiveUniExecPort(backend=exec_backend),
        "univerify_port": LiveUniVerifyPort(
            trusted_task_spec=verify_task_spec,
            test_evidence=verify_test_evidence,
            test_exemption=verify_test_exemption,
            trusted_workspace_root=trusted_workspace_root,
            trusted_workspace_id=trusted_workspace_id,
            backend_available=verify_backend_available,
        ),
        "unimemory_port": LiveUniMemoryPort(
            db_path=memory_db_path,
            turn_ledger_db_path=turn_ledger_db_path,
            workspace_root=project_root,
        ),
    }
