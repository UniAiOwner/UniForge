"""
UniForge Composition Layer (Option B integration root).

Project-scoped UniMemory RPCs are routed only through an explicitly injected
UPIS ProjectRegistry. Unscoped legacy calls retain the global engine path.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Iterator, Optional

from councils.decision_record import (
    CouncilProposal,
    DecisionRecord,
    DeliberationEngine,
)
from uniexec.adapters import (
    build_uniforge_host_actions,
    register_memory_action_handlers,
    register_verify_code_gate_handler,
)
from uniexec.broker import ActionHandler, Arguments, HostAction
from unigov.uf3_contracts import (
    EvidenceContract,
    IllegalLifecycleTransitionError,
    IntegrationContract,
    IntegrationContractId,
    TaskLifecycleMachine,
    TaskState,
    get_integration_contract,
    validate_integration_payload,
)
from unimemory.engine import get_engine as get_unimemory_engine
from univerify.assurance_gate import (
    AssuranceGateResult,
    AssurancePolicy,
    EvidenceAssuranceGate,
    EvidenceItem,
)
from univerify.gatekeeper import Gatekeeper


@contextmanager
def _memory_engine_for_request(args: Arguments, project_registry=None) -> Iterator[object]:
    """Yield the global engine only for unscoped requests; scoped calls fail closed."""
    if "project_scope" not in args or args.get("project_scope") is None:
        yield get_unimemory_engine()
        return

    raw_scope = args.get("project_scope")
    if not isinstance(raw_scope, str) or not raw_scope.strip():
        raise ValueError("project_scope must be a non-empty registered project ID")
    if project_registry is None:
        raise PermissionError(
            "Project-scoped UniMemory access requires an explicitly configured ProjectRegistry"
        )
    with project_registry.open_project_engine(raw_scope.strip()) as engine:
        yield engine


def _build_memory_handlers(project_registry=None):
    def recall(args: Arguments) -> str:
        with _memory_engine_for_request(args, project_registry) as engine:
            result = engine.recall(
                query=str(args["query"]),
                project_scope=args.get("project_scope"),
                top_k=int(args.get("top_k", 5)),
            )
            return str(result.to_readable_summary())

    def store_fact(args: Arguments) -> dict:
        with _memory_engine_for_request(args, project_registry) as engine:
            return dict(engine.store_fact(
                subject=str(args["subject"]),
                predicate=str(args["predicate"]),
                target_object=str(args["target_object"]),
                confidence=float(args.get("confidence", 1.0)),
            ))

    def get_beacon(args: Arguments) -> dict:
        with _memory_engine_for_request(args, project_registry) as engine:
            beacon = engine.get_beacon()
            return {"status": "NONE"} if not beacon else dict(beacon.model_dump())

    def check_drift(args: Arguments) -> dict:
        with _memory_engine_for_request(args, project_registry) as engine:
            result = engine.check_drift(
                target_path=args.get("target_path"),
                intent_summary=str(args.get("intent_summary", "")),
            )
            return dict(result.model_dump())

    return recall, store_fact, get_beacon, check_drift


def wire_execution_memory_bridge(*, project_registry=None) -> None:
    """Wire memory RPC handlers with optional, explicit UPIS project routing."""
    recall, store_fact, get_beacon, check_drift = _build_memory_handlers(project_registry)
    register_memory_action_handlers(
        recall=recall,
        store_fact=store_fact,
        get_beacon=get_beacon,
        check_drift=check_drift,
    )


def verify_code_gate_with_univerify(args: Arguments) -> str:
    """Bridge verify.code_gate RPC to UniVerify Gatekeeper."""
    code_text = args.get("code_text")
    if not isinstance(code_text, str):
        raise TypeError("argument 'code_text' must be a string")
    if len(code_text) > 1_048_576:
        raise ValueError("argument 'code_text' exceeds max length 1048576")
    filename = str(args.get("filename", "code.py")).strip() or "code.py"
    if len(filename) > 512:
        raise ValueError("argument 'filename' exceeds max length 512")
    result = Gatekeeper().verify_code(
        code_text=code_text,
        filename=filename,
        test_path=args.get("test_path"),
    )
    return str(result.to_readable_summary())


def wire_execution_verification_bridge() -> ActionHandler:
    register_verify_code_gate_handler(verify_code_gate_with_univerify)
    return verify_code_gate_with_univerify


def build_composed_host_actions(
    overrides: Mapping[str, ActionHandler] | None = None,
    *,
    project_registry=None,
) -> tuple[HostAction, ...]:
    """Build all 13 host actions, injecting the UPIS registry when supplied."""
    wire_execution_verification_bridge()
    wire_execution_memory_bridge(project_registry=project_registry)
    return build_uniforge_host_actions(overrides=overrides)


def validate_uf3_contract(
    contract_id: IntegrationContractId | str,
    payload: Mapping[str, Any],
) -> IntegrationContract:
    """Fail-closed validation of a cross-pillar payload against IC-01..IC-06."""
    ok, errors = validate_integration_payload(contract_id, dict(payload))
    if not ok:
        raise ValueError("; ".join(errors))
    return get_integration_contract(contract_id)


def create_uf3_lifecycle(initial_state: TaskState = TaskState.CREATED) -> TaskLifecycleMachine:
    """Create a fail-closed UniForge 3.0 TaskLifecycleMachine."""
    return TaskLifecycleMachine(initial_state=initial_state)


def deliberate_advisory_decision(
    *,
    topic: str,
    task_id: str,
    proposals: Sequence[CouncilProposal],
    decision_id: Optional[str] = None,
) -> DecisionRecord:
    """Run council deliberation and validate IC-02 (advisory_only=True)."""
    record = DeliberationEngine().deliberate(
        topic=topic,
        task_id=task_id,
        proposals=proposals,
        decision_id=decision_id,
    )
    validate_uf3_contract(
        IntegrationContractId.IC_02,
        {
            "decision_id": record.decision_id,
            "task_id": record.task_id,
            "advisory_only": record.advisory_only,
            "evidence_citations": [c.model_dump() for c in record.evidence_citations],
        },
    )
    return record


def build_revision_evidence_bundle(
    *,
    task_id: str,
    revision_id: str,
    evidence_items: Sequence[EvidenceItem],
    decision_record: Optional[DecisionRecord] = None,
    policy: Optional[AssurancePolicy] = None,
    now: Optional[datetime] = None,
) -> dict[str, Any]:
    """Evaluate evidence through EvidenceAssuranceGate and emit a revision-bound bundle."""
    clean_task_id = task_id.strip()
    clean_revision_id = revision_id.strip()
    if not clean_task_id:
        raise ValueError("task_id must be a non-empty string.")
    if not clean_revision_id:
        raise ValueError("revision_id must be a non-empty string.")

    contracts_validated: list[str] = []

    if decision_record is not None:
        if decision_record.advisory_only is not True:
            raise ValueError("DecisionRecord must remain advisory_only=True.")
        if decision_record.task_id != clean_task_id:
            raise ValueError(
                f"DecisionRecord task_id '{decision_record.task_id}' does not match '{clean_task_id}'."
            )
        validate_uf3_contract(
            IntegrationContractId.IC_02,
            {
                "decision_id": decision_record.decision_id,
                "task_id": decision_record.task_id,
                "advisory_only": decision_record.advisory_only,
                "evidence_citations": [c.model_dump() for c in decision_record.evidence_citations],
            },
        )
        contracts_validated.append(IntegrationContractId.IC_02.value)

    assurance_result: AssuranceGateResult = EvidenceAssuranceGate(policy=policy).evaluate(
        evidence_items,
        expected_revision_id=clean_revision_id,
        now=now,
    )
    accepted_set = set(assurance_result.accepted_evidence_ids) if assurance_result.passed else set()
    for item in evidence_items:
        if item.evidence_id in accepted_set:
            validate_uf3_contract(
                IntegrationContractId.IC_04,
                {
                    "evidence_id": item.evidence_id,
                    "kind": item.kind.value,
                    "revision_id": item.revision_id,
                    "collected_at": item.collected_at,
                },
            )
    if assurance_result.passed:
        contracts_validated.append(IntegrationContractId.IC_04.value)
    evidence_contracts = [
        EvidenceContract(
            evidence_id=item.evidence_id,
            task_id=clean_task_id,
            revision_id=clean_revision_id,
            kind=item.kind.value,  # type: ignore[arg-type]
            source=item.source,
            summary=item.summary,
            artifact_digest=item.artifact_digest,
            collected_at=item.collected_at,
            ttl_seconds=item.ttl_seconds if item.ttl_seconds and item.ttl_seconds > 0 else 3600,
            metadata=dict(item.metadata),
        )
        for item in evidence_items
        if item.evidence_id in accepted_set
    ]

    return {
        "task_id": clean_task_id,
        "revision_id": clean_revision_id,
        "passed": assurance_result.passed,
        "verdict": assurance_result.verdict,
        "assurance_result": assurance_result,
        "evidence_contracts": evidence_contracts,
        "decision_record": decision_record,
        "advisory_only": decision_record.advisory_only if decision_record is not None else None,
        "contracts_validated": contracts_validated,
    }


def evaluate_verification_and_advance_lifecycle(
    machine: TaskLifecycleMachine,
    *,
    task_id: str,
    revision_id: str,
    evidence_items: Sequence[EvidenceItem],
    decision_record: Optional[DecisionRecord] = None,
    policy: Optional[AssurancePolicy] = None,
    actor: str = "univerify",
    now: Optional[datetime] = None,
) -> dict[str, Any]:
    """Run EvidenceAssuranceGate and advance VERIFYING -> AWAITING_ACCEPTANCE or FAILED (never COMPLETED)."""
    if machine.state != TaskState.VERIFYING:
        raise IllegalLifecycleTransitionError(
            f"Expected TaskLifecycleMachine in VERIFYING state, got {machine.state.value}."
        )

    bundle = build_revision_evidence_bundle(
        task_id=task_id,
        revision_id=revision_id,
        evidence_items=evidence_items,
        decision_record=decision_record,
        policy=policy,
        now=now,
    )
    assurance_result: AssuranceGateResult = bundle["assurance_result"]

    if assurance_result.passed:
        machine.transition(
            TaskState.AWAITING_ACCEPTANCE,
            actor=actor,
            reason="EvidenceAssuranceGate ratified revision-bound evidence bundle.",
            verification_passed=True,
            metadata={
                "revision_id": revision_id,
                "verdict": assurance_result.verdict,
                "accepted_evidence_ids": list(assurance_result.accepted_evidence_ids),
            },
        )
    else:
        machine.transition(
            TaskState.FAILED,
            actor=actor,
            reason="; ".join(assurance_result.rejected_reasons) or "EvidenceAssuranceGate rejected evidence.",
            verification_passed=False,
            metadata={
                "revision_id": revision_id,
                "verdict": assurance_result.verdict,
                "rejected_reasons": list(assurance_result.rejected_reasons),
            },
        )

    bundle["state"] = machine.state.value
    bundle["machine"] = machine
    return bundle


def accept_uf3_task(
    machine: TaskLifecycleMachine,
    *,
    task_id: str,
    actor: str,
    acceptance_granted: bool,
    verification_passed: bool = True,
    reason: str = "Human acceptance decision",
) -> TaskState:
    """Enforce IC-05 / IC-06 human acceptance separation from technical verification."""
    validate_uf3_contract(
        IntegrationContractId.IC_05,
        {
            "task_id": task_id,
            "verification_passed": verification_passed,
            "acceptance_granted": acceptance_granted,
        },
    )
    if acceptance_granted:
        return machine.transition(
            TaskState.COMPLETED,
            actor=actor,
            reason=reason,
            acceptance_granted=True,
        )

    validate_uf3_contract(
        IntegrationContractId.IC_06,
        {
            "task_id": task_id,
            "from_state": machine.state.value,
            "to_state": TaskState.REJECTED.value,
            "reason": reason,
        },
    )
    return machine.transition(
        TaskState.REJECTED,
        actor=actor,
        reason=reason,
        acceptance_granted=False,
    )
