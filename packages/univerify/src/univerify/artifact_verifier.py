"""UF-MA-04: Artifact-Bound Verification Engine reusing UniVerify Evidence & DecisionEvaluator."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from univerify.artifact_checks import (
    evaluate_test_evidence,
    inspect_expected_artifacts,
    inspect_protected_paths,
)
from univerify.artifact_models import (
    TRUSTED_EXEC_PRODUCERS,
    TRUSTED_TASK_SPEC_SOURCES,
    TRUSTED_TEST_PRODUCERS,
    ArtifactEvidenceRecord,
    ArtifactExpectation,
    ArtifactOperation,
    ArtifactVerificationBundle,
    ArtifactVerificationVerdict,
    TestExecutionEvidence,
    TestExemptionPolicy,
    TrustedExecutionContext,
    TrustedTaskExpectationSpec,
    _bundle_digest_from_records,
    _confine_relative_path,
    _hash_file_bytes,
    build_test_evidence_from_run_result,
)
from univerify.decision.evaluator import DecisionEvaluator
from univerify.decision.policy import VerificationPolicy
from univerify.evidence.canonicalization import canonical_sha256
from univerify.models import ArtifactScoreResult, InvariantCheckResult

__all__ = [
    "TRUSTED_EXEC_PRODUCERS",
    "TRUSTED_TASK_SPEC_SOURCES",
    "TRUSTED_TEST_PRODUCERS",
    "ArtifactEvidenceRecord",
    "ArtifactExpectation",
    "ArtifactOperation",
    "ArtifactVerificationBundle",
    "ArtifactVerificationVerdict",
    "TestExecutionEvidence",
    "TestExemptionPolicy",
    "TrustedExecutionContext",
    "TrustedTaskExpectationSpec",
    "_bundle_digest_from_records",
    "_confine_relative_path",
    "_hash_file_bytes",
    "build_test_evidence_from_run_result",
    "recheck_artifact_bundle",
    "verify_execution_artifacts",
]


def verify_execution_artifacts(
    *,
    verification_id: str,
    exec_context: Optional[TrustedExecutionContext],
    task_spec: Optional[TrustedTaskExpectationSpec],
    test_evidence: Optional[TestExecutionEvidence] = None,
    test_exemption: Optional[TestExemptionPolicy] = None,
    backend_available: bool = True,
) -> ArtifactVerificationBundle:
    """Independently inspect disk artifacts, invariants, and test evidence; fail closed."""
    now_iso = datetime.now(timezone.utc).isoformat()
    corr_id = exec_context.correlation_id if exec_context else ""
    exec_id = exec_context.execution_id if exec_context else ""
    ws_id = exec_context.workspace_id if exec_context else ""
    task_id = task_spec.task_id if task_spec else ""

    if not backend_available:
        return ArtifactVerificationBundle(
            verification_id=verification_id,
            correlation_id=corr_id,
            execution_id=exec_id,
            task_id=task_id,
            workspace_id=ws_id,
            verdict=ArtifactVerificationVerdict.BLOCKED,
            decision_status="INCOMPLETE",
            test_status="INCOMPLETE",
            bundle_digest=canonical_sha256({"blocked": verification_id}),
            failure_reasons=["VERIFICATION_BACKEND_UNAVAILABLE: Required verification backend is unavailable."],
            verified_at=now_iso,
        )

    if exec_context is None or not exec_context.execution_id.strip() or not exec_context.workspace_id.strip():
        return ArtifactVerificationBundle(
            verification_id=verification_id,
            correlation_id=corr_id,
            execution_id=exec_id,
            task_id=task_id,
            workspace_id=ws_id,
            verdict=ArtifactVerificationVerdict.INCOMPLETE,
            decision_status="INCOMPLETE",
            test_status="INCOMPLETE",
            bundle_digest=canonical_sha256({"missing_exec": verification_id}),
            failure_reasons=["MISSING_EXECUTION_CONTEXT: Trusted execution_id and workspace_id are required."],
            verified_at=now_iso,
        )

    if exec_context.producer_id not in TRUSTED_EXEC_PRODUCERS:
        return ArtifactVerificationBundle(
            verification_id=verification_id,
            correlation_id=corr_id,
            execution_id=exec_id,
            task_id=task_id,
            workspace_id=ws_id,
            verdict=ArtifactVerificationVerdict.FAILED,
            decision_status="INVALID",
            test_status="INCOMPLETE",
            bundle_digest=canonical_sha256({"untrusted_exec": exec_id}),
            failure_reasons=[f"UNTRUSTED_EXECUTION_PRODUCER: '{exec_context.producer_id}' is not trusted."],
            verified_at=now_iso,
        )

    ws_root = Path(exec_context.workspace_root)
    if not ws_root.is_dir():
        return ArtifactVerificationBundle(
            verification_id=verification_id,
            correlation_id=corr_id,
            execution_id=exec_id,
            task_id=task_id,
            workspace_id=ws_id,
            verdict=ArtifactVerificationVerdict.BLOCKED,
            decision_status="INCOMPLETE",
            test_status="INCOMPLETE",
            bundle_digest=canonical_sha256({"missing_ws": exec_id}),
            failure_reasons=[f"WORKSPACE_UNAVAILABLE: Workspace '{ws_root}' does not exist."],
            verified_at=now_iso,
        )

    if task_spec is None or task_spec.trust_source not in TRUSTED_TASK_SPEC_SOURCES or not task_spec.authorized_by.strip():
        return ArtifactVerificationBundle(
            verification_id=verification_id,
            correlation_id=corr_id,
            execution_id=exec_id,
            task_id=task_id,
            workspace_id=ws_id,
            verdict=ArtifactVerificationVerdict.INCOMPLETE,
            decision_status="INCOMPLETE",
            test_status="INCOMPLETE",
            bundle_digest=canonical_sha256({"untrusted_spec": exec_id}),
            failure_reasons=["UNTRUSTED_TASK_SPEC: Expected artifacts must originate from a trusted task specification."],
            verified_at=now_iso,
        )

    if not task_spec.expected_artifacts and not task_spec.allow_empty_expectations:
        return ArtifactVerificationBundle(
            verification_id=verification_id,
            correlation_id=corr_id,
            execution_id=exec_id,
            task_id=task_id,
            workspace_id=ws_id,
            verdict=ArtifactVerificationVerdict.INCOMPLETE,
            decision_status="INCOMPLETE",
            test_status="INCOMPLETE",
            bundle_digest=canonical_sha256({"empty_expectations": exec_id}),
            failure_reasons=["MISSING_EXPECTED_ARTIFACTS: Empty expected_artifacts cannot auto-pass."],
            verified_at=now_iso,
        )

    (
        records,
        identities,
        all_violations,
        failure_reasons,
        seen_paths,
        partial_collection_failed,
    ) = inspect_expected_artifacts(
        ws_root=ws_root,
        task_spec=task_spec,
        exec_id=exec_id,
        task_id=task_id,
        ws_id=ws_id,
        now_iso=now_iso,
    )

    prot_records, prot_reasons = inspect_protected_paths(
        ws_root=ws_root,
        task_spec=task_spec,
        seen_paths=seen_paths,
        exec_id=exec_id,
        task_id=task_id,
        ws_id=ws_id,
        now_iso=now_iso,
    )
    records.extend(prot_records)
    failure_reasons.extend(prot_reasons)

    bundle_digest = _bundle_digest_from_records(records)

    l4_run, test_status, test_refs, test_requested, test_reasons = evaluate_test_evidence(
        test_evidence=test_evidence,
        test_exemption=test_exemption,
        exec_id=exec_id,
        ws_id=ws_id,
        bundle_digest=bundle_digest,
    )
    failure_reasons.extend(test_reasons)

    for rec in records:
        rec.test_evidence_refs = list(test_refs)

    l1_invariants = InvariantCheckResult(passed=(len(all_violations) == 0), violations=all_violations)
    policy = VerificationPolicy(
        require_static_analysis=True,
        require_artifact_score=False,
        require_tests_when_requested=test_requested,
        require_signature=False,
    )
    artifact_ok = (not partial_collection_failed) and all(
        r.verification_status in (ArtifactVerificationVerdict.VERIFIED, ArtifactVerificationVerdict.NOT_APPLICABLE)
        for r in records
    )

    decision_status, eval_reasons = DecisionEvaluator.evaluate(
        policy=policy,
        l1_invariants=l1_invariants,
        l2_proofs=[],
        l3_score=ArtifactScoreResult(total_score=1.0, is_sound=True),
        l4_run=l4_run,
        artifact_digest_valid=artifact_ok,
        test_requested=test_requested,
    )

    combined_reasons = list(dict.fromkeys(failure_reasons + eval_reasons))
    if decision_status == "PASS" and not combined_reasons:
        verdict = ArtifactVerificationVerdict.VERIFIED
    elif decision_status == "INCOMPLETE":
        verdict = ArtifactVerificationVerdict.INCOMPLETE
    else:
        verdict = ArtifactVerificationVerdict.FAILED

    return ArtifactVerificationBundle(
        verification_id=verification_id,
        correlation_id=corr_id,
        execution_id=exec_id,
        task_id=task_id,
        workspace_id=ws_id,
        verdict=verdict,
        decision_status=decision_status,
        test_status=test_status,
        bundle_digest=bundle_digest,
        artifact_records=records,
        artifact_identities=identities,
        test_evidence_refs=test_refs,
        invariant_passed=(len(all_violations) == 0),
        failure_reasons=combined_reasons,
        verified_at=now_iso,
    )


def recheck_artifact_bundle(
    bundle: ArtifactVerificationBundle,
    *,
    workspace_root: Path,
) -> ArtifactVerificationBundle:
    """TOCTOU boundary check: re-hash verified artifacts and invalidate verdict if anything changed."""
    if bundle.verdict != ArtifactVerificationVerdict.VERIFIED:
        return bundle

    toctou_reasons: List[str] = []
    for rec in bundle.artifact_records:
        if rec.expected_operation == ArtifactOperation.DELETED:
            confined, err = _confine_relative_path(workspace_root, rec.relative_path)
            if err or confined is None or confined.exists():
                toctou_reasons.append(f"TOCTOU_MUTATION_DETECTED: Deleted artifact '{rec.relative_path}' reappeared.")
            continue
        if rec.verification_status == ArtifactVerificationVerdict.NOT_APPLICABLE:
            continue

        confined, err = _confine_relative_path(workspace_root, rec.relative_path)
        if err or confined is None or not confined.is_file():
            toctou_reasons.append(f"TOCTOU_MUTATION_DETECTED: '{rec.relative_path}' missing after verification.")
            continue

        curr_digest, _, _, read_err = _hash_file_bytes(confined)
        if read_err or curr_digest != rec.after_digest:
            toctou_reasons.append(
                f"TOCTOU_MUTATION_DETECTED: '{rec.relative_path}' changed after verification "
                f"(verified={rec.after_digest}, current={curr_digest})."
            )

    if not toctou_reasons:
        return bundle

    return bundle.model_copy(
        update={
            "verdict": ArtifactVerificationVerdict.FAILED,
            "decision_status": "INVALID",
            "failure_reasons": list(bundle.failure_reasons) + toctou_reasons,
            "verified_at": datetime.now(timezone.utc).isoformat(),
        }
    )
