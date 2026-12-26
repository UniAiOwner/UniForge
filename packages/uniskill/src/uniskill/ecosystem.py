"""Phase 6 (WS-11..WS-14): UniGov, UniExec, UniVerify & UniMemory E2E Lifecycle Integration."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Any, Dict, List, Optional, Protocol

from pydantic import BaseModel, Field

from uniskill.composition import CompositionPlan, build_composition_plan
from uniskill.contracts.evidence import EvidenceRecord
from uniskill.contracts.lifecycle import GovernanceApprovalDecision, GovernanceApprovalPort, SkillLifecycleState
from uniskill.contracts.manifest import SkillManifest
from uniskill.discovery import (
    RegisteredSkillCandidate,
    RoutingDecision,
    TaskSpecification,
    analyze_task_specification,
    discover_and_route_skills,
)
from uniskill.trust import TrustAssessmentReport, TrustPolicy, assess_skill_trust


class VerificationStatus(StrEnum):
    VERIFIED_PASS = "VERIFIED_PASS"
    VERIFIED_FAIL = "VERIFIED_FAIL"
    INCONCLUSIVE = "INCONCLUSIVE"


class ExecutionRequestContract(BaseModel):
    correlation_id: str
    task_id: str
    skill_id: str
    skill_version: str
    script_path: str
    args: List[str] = Field(default_factory=list)
    timeout_seconds: int = 10
    allowed_permissions: List[str] = Field(default_factory=list)
    governance_decision_id: str
    workspace_id: Optional[str] = None
    workspace_root: Optional[str] = None


class ExecutionResponseContract(BaseModel):
    executed: bool
    exit_code: int
    stdout: str = ""
    stderr: str = ""
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    execution_id: Optional[str] = None
    workspace_id: Optional[str] = None
    workspace_root: Optional[str] = None


class VerificationResultContract(BaseModel):
    status: VerificationStatus
    verifier_id: str
    evidence_id: str
    summary: str
    independent: bool = True
    verification_id: Optional[str] = None
    execution_id: Optional[str] = None
    verified_digest: Optional[str] = None
    artifact_evidence: List[Dict[str, Any]] = Field(default_factory=list)
    test_evidence_refs: List[str] = Field(default_factory=list)
    failure_reasons: List[str] = Field(default_factory=list)
    verdict: Optional[str] = None
    provenance: str = "univerify-gatekeeper"


class UniExecPort(Protocol):
    def execute_isolated(self, request: ExecutionRequestContract) -> ExecutionResponseContract: ...


class UniVerifyPort(Protocol):
    def verify_outcome(
        self,
        *,
        correlation_id: str,
        skill_id: str,
        skill_version: str,
        execution_response: ExecutionResponseContract,
    ) -> VerificationResultContract: ...


class UniMemoryPort(Protocol):
    def record_experience(self, *, correlation_id: str, trace: Dict[str, Any]) -> None: ...


class SkillDecisionTrace(BaseModel):
    """Canonical Skill Decision Trace (audit, reproducibility & accountability)."""

    correlation_id: str
    task_id: str
    objective: str
    required_capabilities: List[str] = Field(default_factory=list)
    selected_skills: List[str] = Field(default_factory=list)
    rejected_skills: List[Dict[str, Any]] = Field(default_factory=list)
    trust_reports: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    governance_decision_id: Optional[str] = None
    execution_status: Optional[str] = None
    verification_status: Optional[VerificationStatus] = None
    verified_success: bool = False
    error: Optional[str] = None
    recorded_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


def execute_governed_skill_lifecycle(
    *,
    correlation_id: str,
    task_spec: TaskSpecification,
    candidates: List[RegisteredSkillCandidate],
    skill_dirs: Dict[str, Path],
    expected_digests: Dict[str, str],
    evidence_by_skill: Dict[str, List[EvidenceRecord]],
    trust_policy: TrustPolicy,
    governance_port: Optional[GovernanceApprovalPort],
    uniexec_port: Optional[UniExecPort],
    univerify_port: Optional[UniVerifyPort],
    unimemory_port: Optional[UniMemoryPort] = None,
    script_by_skill: Optional[Dict[str, str]] = None,
) -> SkillDecisionTrace:
    """Canonical 9-step fail-closed lifecycle: Understand -> Discover -> Trust -> Compose -> Gov -> Exec -> Verify -> Trace."""
    profile = analyze_task_specification(task_spec)
    routing: RoutingDecision = discover_and_route_skills(
        profile=profile,
        candidates=candidates,
        required_trust_tier=trust_policy.required_trust_tier,
        allowed_permissions=set(trust_policy.allowed_permissions),
    )

    trace = SkillDecisionTrace(
        correlation_id=correlation_id,
        task_id=task_spec.task_id,
        objective=task_spec.objective,
        required_capabilities=profile.required_capabilities,
        selected_skills=[f"{s.skill_id}@{s.version}" for s in routing.selected_skills],
        rejected_skills=[r.model_dump() for r in routing.rejected_candidates],
    )

    if not routing.sufficient_expertise or not routing.selected_skills:
        trace.error = f"Insufficient expertise: missing={routing.missing_capabilities}"
        return trace

    manifests_by_id: Dict[str, List[SkillManifest]] = {}
    for c in candidates:
        manifests_by_id.setdefault(c.manifest.skill_id, []).append(c.manifest)

    # Assess Trust for every selected skill (fail closed)
    for sel in routing.selected_skills:
        cand = next(c for c in candidates if c.manifest.skill_id == sel.skill_id and c.manifest.version == sel.version)
        sdir = skill_dirs.get(sel.skill_id)
        digest = expected_digests.get(sel.skill_id, "")
        if sdir is None or not digest:
            trace.error = f"Missing artifact directory or digest for '{sel.skill_id}'."
            return trace
        rep: TrustAssessmentReport = assess_skill_trust(
            manifest=cand.manifest,
            skill_dir=sdir,
            expected_artifact_digest=digest,
            evidence_records=evidence_by_skill.get(sel.skill_id, []),
            lifecycle_state=cand.lifecycle_state,
            policy=trust_policy,
        )
        trace.trust_reports[sel.skill_id] = rep.to_trace_dict()
        if not rep.trusted:
            trace.error = f"Trust gate blocked '{sel.skill_id}': {rep.blocker_codes}"
            return trace

    # Compose plan
    plan: CompositionPlan = build_composition_plan(
        plan_id=f"plan-{correlation_id}",
        task_id=task_spec.task_id,
        root_skill_ids=[s.skill_id for s in routing.selected_skills],
        available_manifests=manifests_by_id,
    )
    if not plan.valid:
        trace.error = f"Composition invalid: {plan.errors}"
        return trace

    # WS-11: Mandatory UniGov authorization (fail closed)
    if governance_port is None:
        trace.error = "Governance denied: UniGov GovernanceApprovalPort is not configured."
        return trace

    primary = routing.selected_skills[0]
    gov_dec: GovernanceApprovalDecision = governance_port.request_skill_approval(
        skill_id=primary.skill_id,
        version=primary.version,
        target_state=SkillLifecycleState.AVAILABLE,
        evidence_ids=trace.trust_reports[primary.skill_id].get("evidence_ids", []),
    )
    if not gov_dec.is_valid():
        trace.error = f"UniGov denied or expired: {gov_dec.reason}"
        return trace
    trace.governance_decision_id = gov_dec.decision_id

    # WS-12: Mandatory UniExec isolated execution (fail closed)
    if uniexec_port is None:
        trace.error = "Execution blocked: UniExecPort is not configured."
        return trace

    script_rel = (script_by_skill or {}).get(primary.skill_id, "scripts/run.py")
    skill_ws = skill_dirs.get(primary.skill_id)
    exec_req = ExecutionRequestContract(
        correlation_id=correlation_id,
        task_id=task_spec.task_id,
        skill_id=primary.skill_id,
        skill_version=primary.version,
        script_path=script_rel,
        allowed_permissions=sorted(trust_policy.allowed_permissions),
        governance_decision_id=gov_dec.decision_id,
        workspace_id=f"ws-{primary.skill_id}" if skill_ws else None,
        workspace_root=str(skill_ws) if skill_ws else None,
    )
    exec_resp = uniexec_port.execute_isolated(exec_req)
    trace.execution_status = "SUCCESS" if exec_resp.executed and exec_resp.exit_code == 0 else "FAILED"
    if not exec_resp.executed or exec_resp.exit_code != 0:
        trace.error = exec_resp.error_message or f"UniExec failed (exit_code={exec_resp.exit_code})."
        return trace

    # WS-13: Mandatory independent UniVerify check (execution success != verified success)
    if univerify_port is None:
        trace.verification_status = VerificationStatus.INCONCLUSIVE
        trace.error = "Verification unavailable: UniVerifyPort is not configured."
        return trace

    ver_res = univerify_port.verify_outcome(
        correlation_id=correlation_id,
        skill_id=primary.skill_id,
        skill_version=primary.version,
        execution_response=exec_resp,
    )
    if not ver_res.independent:
        trace.verification_status = VerificationStatus.INCONCLUSIVE
        trace.error = "Self-attestation rejected: verification must be independent."
        return trace

    trace.verification_status = ver_res.status
    trace.verified_success = ver_res.status == VerificationStatus.VERIFIED_PASS

    if unimemory_port is not None:
        unimemory_port.record_experience(correlation_id=correlation_id, trace=trace.model_dump(mode="json"))

    return trace
