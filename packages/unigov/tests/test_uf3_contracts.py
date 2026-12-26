"""Tests for UniGov UF3 Core Governance Contracts & TaskLifecycleMachine."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from unigov.uf3_contracts import (
    CANONICAL_INTEGRATION_CONTRACTS,
    EvidenceContract,
    IllegalLifecycleTransitionError,
    IntegrationContractId,
    PlanContract,
    TaskContract,
    TaskLifecycleMachine,
    TaskState,
    get_integration_contract,
    validate_integration_payload,
)


def _advance_to_verifying() -> TaskLifecycleMachine:
    fsm = TaskLifecycleMachine()
    fsm.transition(TaskState.UNDERSTANDING)
    fsm.transition(TaskState.ANALYSIS)
    fsm.transition(TaskState.PLANNING)
    fsm.transition(TaskState.AWAITING_AUTHORIZATION)
    fsm.transition(TaskState.AUTHORIZED, authorization_granted=True, actor="founder")
    fsm.transition(TaskState.EXECUTING)
    fsm.transition(TaskState.VERIFYING)
    return fsm


def test_happy_path_lifecycle_requires_distinct_verification_and_acceptance() -> None:
    fsm = _advance_to_verifying()
    assert fsm.state == TaskState.VERIFYING

    # Technical verification transitions to AWAITING_ACCEPTANCE, not COMPLETED
    fsm.transition(TaskState.AWAITING_ACCEPTANCE, verification_passed=True, actor="univerify")
    assert fsm.state == TaskState.AWAITING_ACCEPTANCE
    assert not fsm.is_terminal

    # Human acceptance transitions AWAITING_ACCEPTANCE -> COMPLETED
    fsm.transition(TaskState.COMPLETED, acceptance_granted=True, actor="shoeb")
    assert fsm.state == TaskState.COMPLETED
    assert fsm.is_terminal
    assert len(fsm.history) == 9


def test_verifying_cannot_transition_directly_to_completed() -> None:
    fsm = _advance_to_verifying()
    assert not fsm.can_transition(TaskState.COMPLETED, verification_passed=True, acceptance_granted=True)
    with pytest.raises(IllegalLifecycleTransitionError, match="VERIFYING -> COMPLETED"):
        fsm.transition(TaskState.COMPLETED, verification_passed=True, acceptance_granted=True)


def test_verifying_failure_fails_closed_and_cannot_reach_acceptance_or_completed() -> None:
    fsm = _advance_to_verifying()
    with pytest.raises(IllegalLifecycleTransitionError, match="verification_passed=True"):
        fsm.transition(TaskState.AWAITING_ACCEPTANCE, verification_passed=False)

    fsm.transition(TaskState.FAILED, reason="tests failed")
    assert fsm.state == TaskState.FAILED
    with pytest.raises(IllegalLifecycleTransitionError):
        fsm.transition(TaskState.COMPLETED)

    fsm.transition(TaskState.RECOVERY_REQUIRED, reason="needs rollback")
    fsm.transition(TaskState.ROLLED_BACK, reason="reverted")
    assert fsm.is_terminal


def test_authorization_and_acceptance_gates_fail_closed_when_ungranted() -> None:
    fsm = TaskLifecycleMachine()
    fsm.transition(TaskState.UNDERSTANDING)
    fsm.transition(TaskState.ANALYSIS)
    fsm.transition(TaskState.PLANNING)
    fsm.transition(TaskState.AWAITING_AUTHORIZATION)

    with pytest.raises(IllegalLifecycleTransitionError, match="authorization_granted=True"):
        fsm.transition(TaskState.AUTHORIZED, authorization_granted=False)

    fsm.transition(TaskState.AUTHORIZED, authorization_granted=True)
    fsm.transition(TaskState.EXECUTING)
    fsm.transition(TaskState.VERIFYING)
    fsm.transition(TaskState.AWAITING_ACCEPTANCE, verification_passed=True)

    with pytest.raises(IllegalLifecycleTransitionError, match="acceptance_granted=True"):
        fsm.transition(TaskState.COMPLETED, acceptance_granted=False)

    fsm.transition(TaskState.REJECTED, reason="human rejected UX")
    assert fsm.is_terminal


def test_terminal_states_forbid_all_outgoing_transitions() -> None:
    for terminal in (
        TaskState.COMPLETED,
        TaskState.REJECTED,
        TaskState.CANCELLED,
        TaskState.ROLLED_BACK,
        TaskState.EXPIRED,
    ):
        fsm = TaskLifecycleMachine(initial_state=terminal)
        assert fsm.is_terminal
        with pytest.raises(IllegalLifecycleTransitionError):
            fsm.transition(TaskState.EXECUTING)


def test_contracts_validate_required_fields_fail_closed() -> None:
    task = TaskContract(
        task_id="T-101",
        title="Implement UF3 contracts",
        objective="Add fail-closed lifecycle FSM",
        owner="unigov",
        revision_id="rev-abc123",
    )
    assert task.state == TaskState.CREATED

    with pytest.raises(ValidationError):
        TaskContract(
            task_id="   ",
            title="Invalid",
            objective="Missing task_id",
            owner="unigov",
            revision_id="rev-1",
        )

    plan = PlanContract(
        plan_id="P-101",
        task_id="T-101",
        revision_id="rev-abc123",
        steps=["Write FSM", "Run pytest"],
        rollback_plan="git checkout -- packages/unigov",
    )
    assert plan.requires_human_authorization is True

    with pytest.raises(ValidationError):
        PlanContract(
            plan_id="P-102",
            task_id="T-101",
            revision_id="rev-abc123",
            steps=[],
            rollback_plan="revert",
        )

    ev = EvidenceContract(
        evidence_id="E-1",
        task_id="T-101",
        revision_id="rev-abc123",
        kind="INDEPENDENTLY_VERIFIED",
        source="pytest",
        summary="All unit tests passed",
    )
    assert ev.ttl_seconds == 3600


def test_integration_contracts_ic01_through_ic06_registered_and_fail_closed() -> None:
    assert len(CANONICAL_INTEGRATION_CONTRACTS) == 6
    for idx in range(1, 7):
        cid = IntegrationContractId(f"IC-0{idx}")
        contract = get_integration_contract(cid)
        assert contract.fail_closed is True

    ic02 = get_integration_contract("IC-02")
    assert ic02.advisory_only is True

    ok, errors = validate_integration_payload(
        "IC-02",
        {
            "decision_id": "dec-1",
            "task_id": "T-101",
            "advisory_only": False,
            "evidence_citations": ["ev-1"],
        },
    )
    assert not ok
    assert any("advisory_only must be True" in err for err in errors)

    ok_valid, errors_valid = validate_integration_payload(
        "IC-02",
        {
            "decision_id": "dec-1",
            "task_id": "T-101",
            "advisory_only": True,
            "evidence_citations": ["ev-1"],
        },
    )
    assert ok_valid
    assert errors_valid == []
