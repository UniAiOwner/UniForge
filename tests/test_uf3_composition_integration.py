"""Integration tests for UniForge 3.0 Composition & TaskEngine UF3 Lifecycle (T2.2 & T2.4)."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import pytest

from councils.decision_record import (
    AlternativeOption,
    CouncilProposal,
    EvidenceCitation,
    TradeOffItem,
)
from unigov.uf3_contracts import (
    IllegalLifecycleTransitionError,
    IntegrationContractId,
    TaskState,
)
from univerify.assurance_gate import EvidenceItem, EvidenceKind
from uniforge.composition import (
    accept_uf3_task,
    build_revision_evidence_bundle,
    create_uf3_lifecycle,
    deliberate_advisory_decision,
    evaluate_verification_and_advance_lifecycle,
    validate_uf3_contract,
)
from uniforge.spec_architect import FileGraphBlueprint, FileNode
from uniforge.task_engine import TaskEngine


def _sample_proposals() -> list[CouncilProposal]:
    opt_a = AlternativeOption(
        option_id="opt-clean",
        title="Clean Architecture Bridge",
        summary="Route through composition root with fail-closed contracts.",
        pros=["Zero cross-pillar coupling"],
        cons=["Extra helper layer"],
        estimated_risk="LOW",
    )
    opt_b = AlternativeOption(
        option_id="opt-direct",
        title="Direct Coupling",
        summary="Import pillar internals directly.",
        pros=["Fewer lines"],
        cons=["Violates DAG coupling cap"],
        estimated_risk="HIGH",
    )
    return [
        CouncilProposal(
            council_member="architect",
            option=opt_a,
            supports_option=True,
            score=0.92,
            trade_offs=[
                TradeOffItem(
                    dimension="coupling",
                    chosen_stance="composition-root",
                    sacrificed_aspect="direct-imports",
                    rationale="Preserves <=4 cross-pillar coupling cap.",
                )
            ],
            evidence_citations=[
                EvidenceCitation(
                    evidence_id="ev-arch-1",
                    source="test_pillar_gates.py",
                    claim="All pillars maintain <=4 cross-pillar imports.",
                    revision_id="rev-100",
                )
            ],
        ),
        CouncilProposal(
            council_member="skeptic",
            option=opt_b,
            supports_option=False,
            score=0.35,
            dissent_rationale="Direct imports would be faster to prototype.",
            dissent_severity="MINOR",
        ),
    ]


def test_integration_contracts_ic01_through_ic06_fail_closed() -> None:
    c1 = validate_uf3_contract(
        IntegrationContractId.IC_01,
        {"task_id": "T-1", "objective": "Build UF3 bridge", "revision_id": "rev-1"},
    )
    assert c1.contract_id == IntegrationContractId.IC_01

    with pytest.raises(ValueError, match="IC-02: advisory_only must be True"):
        validate_uf3_contract(
            IntegrationContractId.IC_02,
            {
                "decision_id": "dec-1",
                "task_id": "T-1",
                "advisory_only": False,
                "evidence_citations": [],
            },
        )

    with pytest.raises(ValueError, match="IC-03: missing required field 'approved_by'"):
        validate_uf3_contract(
            IntegrationContractId.IC_03,
            {"task_id": "T-1", "plan_id": "P-1", "revision_id": "rev-1"},
        )


def test_advisory_decision_and_revision_evidence_bundle() -> None:
    now = datetime(2026, 12, 27, 5, 30, tzinfo=timezone.utc)
    decision = deliberate_advisory_decision(
        topic="UF3 Composition Wiring",
        task_id="FILE-domain_models",
        proposals=_sample_proposals(),
    )
    assert decision.advisory_only is True
    assert decision.has_dissent is True
    assert len(decision.alternatives) == 2

    valid_evidence = [
        EvidenceItem(
            evidence_id="ev-pytest-1",
            kind=EvidenceKind.INDEPENDENTLY_VERIFIED,
            revision_id="rev-100",
            source="pytest",
            summary="All unit tests passed on rev-100.",
            collected_at=now,
        )
    ]
    bundle = build_revision_evidence_bundle(
        task_id="FILE-domain_models",
        revision_id="rev-100",
        evidence_items=valid_evidence,
        decision_record=decision,
        now=now,
    )
    assert bundle["passed"] is True
    assert bundle["verdict"] == "RATIFIED"
    assert bundle["advisory_only"] is True
    assert len(bundle["evidence_contracts"]) == 1
    assert bundle["evidence_contracts"][0].revision_id == "rev-100"
    assert set(bundle["contracts_validated"]) == {"IC-02", "IC-04"}

    # Assertion-only evidence must fail closed
    assertion_only = [
        EvidenceItem(
            evidence_id="ev-assert-1",
            kind=EvidenceKind.ASSERTION,
            revision_id="rev-100",
            source="agent",
            summary="Trust me it works.",
            collected_at=now,
        )
    ]
    bad_bundle = build_revision_evidence_bundle(
        task_id="FILE-domain_models",
        revision_id="rev-100",
        evidence_items=assertion_only,
        now=now,
    )
    assert bad_bundle["passed"] is False
    assert bad_bundle["verdict"] == "REJECTED"
    assert bad_bundle["evidence_contracts"] == []


def test_verifying_failure_cannot_jump_to_completed_and_acceptance_is_separate() -> None:
    now = datetime(2026, 12, 27, 5, 30, tzinfo=timezone.utc)

    # 1. Failing verification transitions VERIFYING -> FAILED (never COMPLETED)
    m_fail = create_uf3_lifecycle(TaskState.VERIFYING)
    stale_or_mismatched = [
        EvidenceItem(
            evidence_id="ev-wrong-rev",
            kind=EvidenceKind.INDEPENDENTLY_VERIFIED,
            revision_id="rev-stale",
            source="pytest",
            summary="Old revision evidence.",
            collected_at=now,
        )
    ]
    fail_res = evaluate_verification_and_advance_lifecycle(
        m_fail,
        task_id="T-FAIL",
        revision_id="rev-200",
        evidence_items=stale_or_mismatched,
        now=now,
    )
    assert fail_res["passed"] is False
    assert m_fail.state == TaskState.FAILED

    # 2. Passing verification transitions VERIFYING -> AWAITING_ACCEPTANCE (not COMPLETED)
    m_ok = create_uf3_lifecycle(TaskState.VERIFYING)
    with pytest.raises(IllegalLifecycleTransitionError):
        m_ok.transition(TaskState.COMPLETED, actor="system")

    good_ev = [
        EvidenceItem(
            evidence_id="ev-ok",
            kind=EvidenceKind.INDEPENDENTLY_VERIFIED,
            revision_id="rev-200",
            source="pytest",
            summary="Verified on rev-200.",
            collected_at=now,
        )
    ]
    ok_res = evaluate_verification_and_advance_lifecycle(
        m_ok,
        task_id="T-OK",
        revision_id="rev-200",
        evidence_items=good_ev,
        now=now,
    )
    assert ok_res["passed"] is True
    assert m_ok.state == TaskState.AWAITING_ACCEPTANCE

    # 3. Separate human acceptance transitions AWAITING_ACCEPTANCE -> COMPLETED
    final_state = accept_uf3_task(
        m_ok,
        task_id="T-OK",
        actor="shoeb",
        acceptance_granted=True,
        reason="Reviewed and accepted",
    )
    assert final_state == TaskState.COMPLETED

    # 4. Rejected human acceptance transitions AWAITING_ACCEPTANCE -> REJECTED
    m_rej = create_uf3_lifecycle(TaskState.AWAITING_ACCEPTANCE)
    rej_state = accept_uf3_task(
        m_rej,
        task_id="T-REJ",
        actor="shoeb",
        acceptance_granted=False,
        reason="UI polish missing",
    )
    assert rej_state == TaskState.REJECTED


def test_task_engine_uf3_lifecycle_end_to_end(tmp_path: Path) -> None:
    graph = FileGraphBlueprint(
        project_name="UF3App",
        stack="python",
        nodes=[
            FileNode(
                file_id="core",
                path="src/uf3app/core.py",
                layer="domain",
                responsibility="Core module",
                depends_on=[],
            ),
            FileNode(
                file_id="cli",
                path="src/uf3app/cli.py",
                layer="app",
                responsibility="CLI entrypoint",
                depends_on=["core"],
            ),
        ],
    )
    engine = TaskEngine(tmp_path)
    engine.plan_from_graph(graph)
    tid = "FILE-core"
    rev = "rev-e2e-001"

    # Walk UF3 FSM through IC-01 and IC-03 gates
    engine.transition_uf3_state(
        tid,
        TaskState.UNDERSTANDING,
        revision_id=rev,
        contract_id=IntegrationContractId.IC_01,
        contract_payload={"task_id": tid, "objective": "Implement core", "revision_id": rev},
    )
    engine.transition_uf3_state(tid, TaskState.ANALYSIS)
    engine.transition_uf3_state(tid, TaskState.PLANNING)
    engine.transition_uf3_state(tid, TaskState.AWAITING_AUTHORIZATION)
    engine.transition_uf3_state(
        tid,
        TaskState.AUTHORIZED,
        authorization_granted=True,
        contract_id=IntegrationContractId.IC_03,
        contract_payload={
            "task_id": tid,
            "plan_id": "plan-core-1",
            "revision_id": rev,
            "approved_by": "shoeb",
        },
    )
    engine.transition_uf3_state(tid, TaskState.EXECUTING)
    engine.transition_uf3_state(tid, TaskState.VERIFYING)

    # Direct legacy complete_task() must be blocked while in VERIFYING
    with pytest.raises(IllegalLifecycleTransitionError):
        engine.complete_task(tid)

    decision = deliberate_advisory_decision(
        topic="Core Implementation",
        task_id=tid,
        proposals=_sample_proposals(),
    )
    ev = [
        EvidenceItem(
            evidence_id="ev-core-1",
            kind=EvidenceKind.INDEPENDENTLY_VERIFIED,
            revision_id=rev,
            source="pytest",
            summary="Core unit tests passed.",
        )
    ]
    bundle = engine.verify_task_with_uf3_gate(
        tid,
        revision_id=rev,
        evidence_items=ev,
        decision_record=decision,
    )
    assert bundle["passed"] is True
    assert engine.get_uf3_machine(tid).state == TaskState.AWAITING_ACCEPTANCE

    # Direct complete_task() must still be blocked while awaiting human acceptance
    with pytest.raises(IllegalLifecycleTransitionError):
        engine.complete_task(tid)

    # Explicit human acceptance completes FILE-core and unlocks FILE-cli
    final_state = engine.accept_task_uf3(
        tid,
        actor="shoeb",
        acceptance_granted=True,
        reason="Accepted after evidence review",
    )
    assert final_state == TaskState.COMPLETED
    board = engine.get_board()
    assert board.completed == 1
    assert [t.task_id for t in board.next_ready_tasks] == ["FILE-cli"]
    assert len(engine.get_uf3_history(tid)) == 9
