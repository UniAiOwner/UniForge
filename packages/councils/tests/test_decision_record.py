"""Tests for Councils DecisionRecord & DeliberationEngine."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from councils.decision_record import (
    AlternativeOption,
    CouncilProposal,
    DecisionRecord,
    DeliberationEngine,
    EvidenceCitation,
    TradeOffItem,
)


def test_deliberation_engine_preserves_alternatives_tradeoffs_dissent_and_citations() -> None:
    engine = DeliberationEngine()

    opt_a = AlternativeOption(
        option_id="opt-fsm-strict",
        title="Strict Fail-Closed FSM",
        summary="Enforce 17-state FSM with explicit human acceptance gate.",
        pros=["Zero unverified completions", "Clear audit trail"],
        cons=["Requires extra acceptance transition"],
        estimated_risk="LOW",
    )
    opt_b = AlternativeOption(
        option_id="opt-fsm-auto",
        title="Auto-Complete on Verify",
        summary="Automatically mark COMPLETED when pytest passes.",
        pros=["Fewer steps"],
        cons=["Conflates technical verification with human acceptance"],
        estimated_risk="HIGH",
    )

    proposals = [
        CouncilProposal(
            council_member="architecture-council",
            option=opt_a,
            supports_option=True,
            score=0.92,
            trade_offs=[
                TradeOffItem(
                    dimension="safety_vs_speed",
                    chosen_stance="Explicit human acceptance gate",
                    sacrificed_aspect="One-step auto-completion",
                    rationale="Prevents silent completion without operator sign-off.",
                )
            ],
            evidence_citations=[
                EvidenceCitation(
                    evidence_id="ev-ic05",
                    source="unigov.uf3_contracts",
                    claim="IC-05 separates VERIFYING from AWAITING_ACCEPTANCE",
                    revision_id="rev-42",
                )
            ],
        ),
        CouncilProposal(
            council_member="velocity-council",
            option=opt_b,
            supports_option=True,
            score=0.55,
            dissent_rationale="Extra manual step adds friction for trivial chores.",
            dissent_severity="MINOR",
            evidence_citations=[
                EvidenceCitation(
                    evidence_id="ev-bench-1",
                    source="workflow-telemetry",
                    claim="Manual gate adds 1 round-trip",
                    revision_id="rev-42",
                )
            ],
        ),
        CouncilProposal(
            council_member="security-council",
            option=opt_a,
            supports_option=False,
            score=0.70,
            dissent_rationale="Requires signed attestation before acceptance.",
            dissent_severity="BLOCKING",
            evidence_citations=[
                EvidenceCitation(
                    evidence_id="ev-sec-1",
                    source="univerify.assurance_gate",
                    claim="Assertions alone cannot pass gate",
                    revision_id="rev-42",
                )
            ],
        ),
    ]

    record = engine.deliberate(
        topic="Task completion gating",
        task_id="T-200",
        proposals=proposals,
        decision_id="dec-200",
    )

    assert record.decision_id == "dec-200"
    assert record.recommended_option_id == "opt-fsm-strict"
    assert record.advisory_only is True
    assert len(record.alternatives) == 2
    rejected = [a for a in record.alternatives if a.option_id == "opt-fsm-auto"][0]
    assert rejected.rejected_reason is not None
    assert len(record.trade_offs) == 1
    assert record.has_dissent is True
    assert len(record.dissent) == 2
    assert len(record.blocking_dissents) == 1
    assert len(record.evidence_citations) == 3


def test_decision_record_enforces_advisory_only_true_invariant() -> None:
    with pytest.raises(ValidationError):
        DecisionRecord(
            decision_id="dec-bad",
            topic="Override governance",
            task_id="T-999",
            recommended_option_id="opt-1",
            recommendation_summary="Bypass gate",
            advisory_only=False,  # type: ignore[arg-type]
        )


def test_deliberation_engine_fails_closed_on_empty_or_all_opposing_proposals() -> None:
    engine = DeliberationEngine()

    with pytest.raises(ValueError, match="at least one CouncilProposal"):
        engine.deliberate(topic="Empty", task_id="T-1", proposals=[])

    opt = AlternativeOption(
        option_id="opt-1",
        title="Option 1",
        summary="Only option",
    )
    with pytest.raises(ValueError, match="supporting proposal"):
        engine.deliberate(
            topic="No support",
            task_id="T-1",
            proposals=[
                CouncilProposal(
                    council_member="critic",
                    option=opt,
                    supports_option=False,
                    dissent_rationale="Unsafe",
                )
            ],
        )
