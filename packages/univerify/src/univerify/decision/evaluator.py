"""
Deterministic Decision Evaluator (`UVM-R5`).

Precedence: INVALID > FAIL > INCOMPLETE > PASS.
No sub-engine can grant PASS independently; missing mandatory evidence,
UNKNOWN, NOT_RUN, zero-test runs, or unsigned mandatory manifests never yield PASS.
"""

from __future__ import annotations

from typing import List, Optional, Tuple

from univerify.analysis.models import StaticAnalysisReport
from univerify.decision.policy import DecisionStatus, VerificationPolicy
from univerify.evidence.attestation import AttestationEnvelope
from univerify.models import ArtifactScoreResult, InvariantCheckResult, TestRunResult, Z3ProofResult


def to_legacy_verdict(status: DecisionStatus) -> str:
    """Map canonical 4-state decision to legacy RATIFIED/REJECTED safely."""
    return "RATIFIED" if status == "PASS" else "REJECTED"


class DecisionEvaluator:
    """Centralized, deterministic policy-driven decision authority."""

    @staticmethod
    def evaluate(
        *,
        policy: VerificationPolicy,
        l1_invariants: Optional[InvariantCheckResult],
        l2_proofs: List[Z3ProofResult],
        l3_score: Optional[ArtifactScoreResult],
        l4_run: Optional[TestRunResult],
        static_report: Optional[StaticAnalysisReport] = None,
        attestation: Optional[AttestationEnvelope] = None,
        artifact_digest_valid: bool = True,
        test_requested: bool = False,
    ) -> Tuple[DecisionStatus, List[str]]:
        invalid_reasons: List[str] = []
        fail_reasons: List[str] = []
        incomplete_reasons: List[str] = []

        if not artifact_digest_valid:
            invalid_reasons.append("INVALID_ARTIFACT_DIGEST: Original/tested/final artifact digest mismatch.")

        # Level 1 / Static Analysis
        if static_report is not None:
            if static_report.status == "INVALID":
                invalid_reasons.append(f"Level 1 [INVALID]: Syntax/request error in {static_report.language}.")
            elif static_report.status == "FAIL":
                for f in static_report.findings:
                    if f.severity in ("CRITICAL", "HIGH"):
                        fail_reasons.append(f"Level 1 [{f.severity}]: {f.rule_id} - {f.evidence}")
            elif static_report.status == "INCOMPLETE":
                incomplete_reasons.append(
                    f"Level 1 [INCOMPLETE]: {', '.join(static_report.unsupported_reasons) or 'Parser unavailable'}"
                )
        elif l1_invariants is not None:
            if not l1_invariants.passed:
                for v in l1_invariants.violations:
                    fail_reasons.append(f"Level 1 [{v.severity}]: {v.rule_id} - {v.explanation}")
        elif policy.require_static_analysis:
            incomplete_reasons.append("Level 1 [INCOMPLETE]: Static analysis was not executed.")

        # Level 2 / Formal Proofs
        for p in l2_proofs:
            if p.proof_status == "INVALID":
                invalid_reasons.append(f"Level 2 [INVALID]: {p.invariant_name} - {p.mathematical_rationale}")
            elif p.proof_status == "REFUTED":
                fail_reasons.append(f"Level 2 [REFUTED]: {p.invariant_name} - {p.mathematical_rationale}")
            elif p.proof_status == "INCOMPLETE":
                incomplete_reasons.append(f"Level 2 [INCOMPLETE]: {p.invariant_name} - {p.mathematical_rationale}")

        # Level 3 / Artifact Score
        if policy.require_artifact_score:
            if l3_score is not None:
                if not l3_score.is_sound or l3_score.total_score < policy.min_artifact_score:
                    fail_reasons.append(
                        f"Level 3 [Artifact Scorer]: Score {l3_score.total_score:.2f} < {policy.min_artifact_score:.2f} threshold."
                    )
                    for fr in l3_score.failure_reasons:
                        fail_reasons.append(f"  • {fr}")
            else:
                incomplete_reasons.append("Level 3 [INCOMPLETE]: Artifact scorer was not executed.")

        # Level 4 / Execution
        if l4_run is not None:
            if l4_run.status == "INVALID":
                invalid_reasons.append(
                    f"Level 4 [INVALID]: {', '.join(l4_run.failures) or l4_run.output_summary}"
                )
            elif l4_run.status == "FAIL" or (not l4_run.passed and l4_run.status != "INCOMPLETE"):
                fail_reasons.append(
                    f"Level 4 [FAIL]: {l4_run.failed_tests} failure(s), {l4_run.error_tests} error(s)."
                )
                for f in l4_run.failures[:3]:
                    fail_reasons.append(f"  • {f}")
            elif l4_run.status == "INCOMPLETE":
                incomplete_reasons.append(
                    f"Level 4 [INCOMPLETE]: {', '.join(l4_run.failures) or l4_run.output_summary}"
                )
        elif policy.require_tests or test_requested:
            incomplete_reasons.append("Level 4 [INCOMPLETE]: Mandatory test execution was not performed.")

        # Attestation policy
        if policy.require_signature:
            if attestation is None or not attestation.signed:
                incomplete_reasons.append("Attestation [INCOMPLETE]: Required cryptographic signature unavailable.")
            elif attestation.signer_id not in policy.allowed_signers:
                invalid_reasons.append(f"Attestation [INVALID]: Untrusted signer '{attestation.signer_id}'.")

        # Precedence: INVALID > FAIL > INCOMPLETE > PASS
        all_reasons = invalid_reasons + fail_reasons + incomplete_reasons
        if invalid_reasons:
            return "INVALID", all_reasons
        if fail_reasons:
            return "FAIL", all_reasons
        if incomplete_reasons:
            return "INCOMPLETE", all_reasons
        return "PASS", []
