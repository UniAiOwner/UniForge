"""Tests for UniSkill SkillQualificationGate and SkillCandidate."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from uniskill.skill_qualification import (
    ProvenanceRecord,
    RegressionTestEvidence,
    SkillQualificationError,
    SkillQualificationGate,
    SkillQualificationState,
    compute_skill_digest,
)


def test_generated_skill_starts_untrusted_and_requires_provenance_and_evidence() -> None:
    gate = SkillQualificationGate()
    candidate = gate.register_generated_skill(
        skill_id="skill-auto-lint",
        version="0.1.0",
        content="def run(): return 'ok'",
    )
    assert candidate.state == SkillQualificationState.UNTRUSTED

    # Missing both provenance and regression evidence
    decision1 = gate.evaluate_for_promotion(candidate)
    assert decision1.allowed is False
    assert decision1.state == SkillQualificationState.UNTRUSTED
    assert len(decision1.reasons) == 2

    # Attach provenance, still missing regression evidence
    gate.attach_provenance(
        candidate,
        ProvenanceRecord(
            source_type="generated",
            generator_id="skill-synthesizer-v1",
            source_digest="abc123",
        ),
    )
    decision2 = gate.evaluate_for_promotion(candidate)
    assert decision2.allowed is False
    assert decision2.state == SkillQualificationState.UNTRUSTED

    # Attach evidence with mismatched digest -> still rejected
    gate.record_regression_evidence(
        candidate,
        RegressionTestEvidence(
            evidence_id="ev-mismatch",
            suite_name="regression-core",
            artifact_digest="wrong-digest",
            passed=True,
            total_tests=5,
            passed_tests=5,
            failed_tests=0,
        ),
    )
    decision3 = gate.evaluate_for_promotion(candidate)
    assert decision3.allowed is False

    # Attach matching passing regression evidence -> READY_FOR_GOVERNANCE_PROMOTION
    gate.record_regression_evidence(
        candidate,
        RegressionTestEvidence(
            evidence_id="ev-pass",
            suite_name="regression-core",
            artifact_digest=candidate.content_digest,
            passed=True,
            total_tests=5,
            passed_tests=5,
            failed_tests=0,
        ),
    )
    decision4 = gate.evaluate_for_promotion(candidate)
    assert decision4.allowed is True
    assert decision4.state == SkillQualificationState.READY_FOR_GOVERNANCE_PROMOTION
    assert candidate.state == SkillQualificationState.READY_FOR_GOVERNANCE_PROMOTION


def test_mark_promoted_rejects_untrusted_and_accepts_qualified() -> None:
    gate = SkillQualificationGate()
    candidate = gate.register_generated_skill(
        skill_id="skill-sec",
        version="1.0.0",
        content="print('secure')",
    )

    with pytest.raises(SkillQualificationError):
        gate.mark_promoted(candidate)

    gate.attach_provenance(
        candidate,
        ProvenanceRecord(
            source_type="learned",
            generator_id="learner-v2",
            source_digest=compute_skill_digest("source"),
        ),
    )
    gate.record_regression_evidence(
        candidate,
        RegressionTestEvidence(
            evidence_id="ev-1",
            suite_name="smoke",
            artifact_digest=candidate.content_digest,
            passed=True,
            total_tests=3,
            passed_tests=3,
            failed_tests=0,
        ),
    )
    assert gate.evaluate_for_promotion(candidate).allowed is True

    gate.mark_promoted(
        candidate,
        previous_version="0.9.0",
        previous_digest="prev-digest-090",
    )
    assert candidate.state == SkillQualificationState.PROMOTED
    assert candidate.previous_stable_version == "0.9.0"
    assert candidate.previous_stable_digest == "prev-digest-090"


def test_quarantine_and_rollback_on_regression() -> None:
    gate = SkillQualificationGate()
    candidate = gate.register_generated_skill(
        skill_id="skill-refactor",
        version="2.0.0",
        content="def refactor(): pass",
        provenance=ProvenanceRecord(
            source_type="generated",
            generator_id="gen-1",
            source_digest="src-1",
        ),
        previous_stable_version="1.9.0",
        previous_stable_digest="digest-190",
    )
    gate.record_regression_evidence(
        candidate,
        RegressionTestEvidence(
            evidence_id="ev-ok",
            suite_name="unit",
            artifact_digest=candidate.content_digest,
            passed=True,
            total_tests=4,
            passed_tests=4,
            failed_tests=0,
        ),
    )
    assert gate.evaluate_for_promotion(candidate).allowed is True
    gate.mark_promoted(candidate)
    assert candidate.state == SkillQualificationState.PROMOTED

    # Failing regression evidence on a promoted skill triggers rollback + quarantine
    gate.record_regression_evidence(
        candidate,
        RegressionTestEvidence(
            evidence_id="ev-fail",
            suite_name="regression-nightly",
            artifact_digest=candidate.content_digest,
            passed=False,
            total_tests=4,
            passed_tests=3,
            failed_tests=1,
            failure_summary="test_edge_case failed",
        ),
    )
    assert candidate.state == SkillQualificationState.QUARANTINED
    assert candidate.quarantine_reason == "test_edge_case failed"
    assert gate.evaluate_for_promotion(candidate).allowed is False

    # Explicit rollback_on_regression returns restored version/digest
    rb = gate.rollback_on_regression(candidate, reason="manual safety rollback", quarantine=False)
    assert rb.rolled_back is True
    assert rb.restored_version == "1.9.0"
    assert rb.restored_digest == "digest-190"
    assert rb.candidate_state == SkillQualificationState.ROLLED_BACK
    assert gate.evaluate_for_promotion(candidate).allowed is False


def test_no_cross_pillar_imports() -> None:
    src_file = Path(__file__).resolve().parents[1] / "src" / "uniskill" / "skill_qualification.py"
    tree = ast.parse(src_file.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert not alias.name.startswith(("uniforge", "unimemory"))
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert not node.module.startswith(("uniforge", "unimemory"))
