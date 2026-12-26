"""Tests for UniVerify EvidenceAssuranceGate."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from univerify.assurance_gate import (
    AssurancePolicy,
    EvidenceAssuranceGate,
    EvidenceItem,
    EvidenceKind,
)


def _now() -> datetime:
    return datetime(2026, 12, 26, 22, 0, 0, tzinfo=timezone.utc)


def test_gate_passes_with_fresh_independently_verified_evidence_matching_revision() -> None:
    now = _now()
    gate = EvidenceAssuranceGate()
    items = [
        EvidenceItem(
            evidence_id="ev-obs-1",
            kind=EvidenceKind.OBSERVATION,
            revision_id="rev-42",
            source="git-diff",
            summary="3 files modified",
            collected_at=now - timedelta(seconds=30),
        ),
        EvidenceItem(
            evidence_id="ev-ver-1",
            kind=EvidenceKind.INDEPENDENTLY_VERIFIED,
            revision_id="rev-42",
            source="pytest",
            summary="12 passed in 0.4s",
            collected_at=now - timedelta(seconds=10),
            verified_by="univerify-runner",
        ),
    ]

    result = gate.evaluate(items, expected_revision_id="rev-42", now=now)
    assert result.passed is True
    assert result.verdict == "RATIFIED"
    assert result.accepted_evidence_ids == ["ev-obs-1", "ev-ver-1"]
    assert result.rejected_reasons == []
    assert result.kind_counts["INDEPENDENTLY_VERIFIED"] == 1


def test_gate_fails_closed_on_missing_evidence_or_missing_expected_revision() -> None:
    now = _now()
    gate = EvidenceAssuranceGate()

    empty_res = gate.evaluate([], expected_revision_id="rev-42", now=now)
    assert empty_res.passed is False
    assert empty_res.verdict == "REJECTED"
    assert any("MISSING_EVIDENCE" in r for r in empty_res.rejected_reasons)

    no_rev_res = gate.evaluate(
        [
            EvidenceItem(
                evidence_id="ev-1",
                kind=EvidenceKind.INDEPENDENTLY_VERIFIED,
                revision_id="rev-42",
                source="pytest",
                summary="passed",
                collected_at=now,
            )
        ],
        expected_revision_id="   ",
        now=now,
    )
    assert no_rev_res.passed is False
    assert any("MISSING_EXPECTED_REVISION_ID" in r for r in no_rev_res.rejected_reasons)


def test_gate_fails_closed_on_missing_or_mismatched_item_revision_id() -> None:
    now = _now()
    gate = EvidenceAssuranceGate()

    missing_item_rev = gate.evaluate(
        [
            EvidenceItem(
                evidence_id="ev-missing-rev",
                kind=EvidenceKind.INDEPENDENTLY_VERIFIED,
                revision_id=None,
                source="pytest",
                summary="passed",
                collected_at=now,
            )
        ],
        expected_revision_id="rev-42",
        now=now,
    )
    assert missing_item_rev.passed is False
    assert any("MISSING_REVISION_ID" in r for r in missing_item_rev.rejected_reasons)

    mismatch_res = gate.evaluate(
        [
            EvidenceItem(
                evidence_id="ev-old-rev",
                kind=EvidenceKind.INDEPENDENTLY_VERIFIED,
                revision_id="rev-41",
                source="pytest",
                summary="passed",
                collected_at=now,
            )
        ],
        expected_revision_id="rev-42",
        now=now,
    )
    assert mismatch_res.passed is False
    assert any("REVISION_MISMATCH" in r for r in mismatch_res.rejected_reasons)


def test_gate_fails_closed_on_stale_evidence_or_future_skew() -> None:
    now = _now()
    gate = EvidenceAssuranceGate(AssurancePolicy(max_age_seconds=300))

    stale_res = gate.evaluate(
        [
            EvidenceItem(
                evidence_id="ev-stale",
                kind=EvidenceKind.INDEPENDENTLY_VERIFIED,
                revision_id="rev-42",
                source="pytest",
                summary="old run",
                collected_at=now - timedelta(seconds=301),
            )
        ],
        expected_revision_id="rev-42",
        now=now,
    )
    assert stale_res.passed is False
    assert any("STALE_EVIDENCE" in r for r in stale_res.rejected_reasons)

    future_res = gate.evaluate(
        [
            EvidenceItem(
                evidence_id="ev-future",
                kind=EvidenceKind.INDEPENDENTLY_VERIFIED,
                revision_id="rev-42",
                source="pytest",
                summary="clock skew",
                collected_at=now + timedelta(seconds=60),
            )
        ],
        expected_revision_id="rev-42",
        now=now,
    )
    assert future_res.passed is False
    assert any("FUTURE_TIMESTAMP_SKEW" in r for r in future_res.rejected_reasons)


def test_gate_fails_closed_on_assertion_or_inference_only() -> None:
    now = _now()
    gate = EvidenceAssuranceGate()

    assertion_only = gate.evaluate(
        [
            EvidenceItem(
                evidence_id="ev-assert",
                kind=EvidenceKind.ASSERTION,
                revision_id="rev-42",
                source="agent-claim",
                summary="I think it works",
                collected_at=now,
            )
        ],
        expected_revision_id="rev-42",
        now=now,
    )
    assert assertion_only.passed is False
    assert any("MISSING_INDEPENDENT_VERIFICATION" in r for r in assertion_only.rejected_reasons)
    assert any("INSUFFICIENT_EVIDENCE_KIND" in r for r in assertion_only.rejected_reasons)

    inference_only = gate.evaluate(
        [
            EvidenceItem(
                evidence_id="ev-inf",
                kind=EvidenceKind.INFERENCE,
                revision_id="rev-42",
                source="static-guess",
                summary="Likely safe",
                collected_at=now,
            )
        ],
        expected_revision_id="rev-42",
        now=now,
    )
    assert inference_only.passed is False
    assert any("MISSING_INDEPENDENT_VERIFICATION" in r for r in inference_only.rejected_reasons)
