"""Disk artifact inspection, protected-path checks, and test-evidence evaluation."""

from __future__ import annotations

from pathlib import Path
from typing import List, Literal, Optional, Tuple

from univerify.artifact_models import (
    TRUSTED_TEST_PRODUCERS,
    ArtifactEvidenceRecord,
    ArtifactOperation,
    ArtifactVerificationVerdict,
    TestExecutionEvidence,
    TestExemptionPolicy,
    TrustedTaskExpectationSpec,
    _confine_relative_path,
    _hash_file_bytes,
)
from univerify.evidence.artifact_identity import ArtifactIdentity, compute_artifact_identity_from_code
from univerify.evidence.canonicalization import canonical_sha256
from univerify.invariants import InvariantGuard
from univerify.models import InvariantViolation, TestRunResult


def inspect_expected_artifacts(
    *,
    ws_root: Path,
    task_spec: TrustedTaskExpectationSpec,
    exec_id: str,
    task_id: str,
    ws_id: str,
    now_iso: str,
) -> Tuple[
    List[ArtifactEvidenceRecord],
    List[ArtifactIdentity],
    List[InvariantViolation],
    List[str],
    set[str],
    bool,
]:
    """Inspect all expected artifacts on disk and check invariants."""
    records: List[ArtifactEvidenceRecord] = []
    identities: List[ArtifactIdentity] = []
    all_violations: List[InvariantViolation] = []
    failure_reasons: List[str] = []
    seen_paths: set[str] = set()
    partial_collection_failed = False

    for exp in task_spec.expected_artifacts:
        if exp.relative_path in seen_paths:
            failure_reasons.append(f"DUPLICATE_ARTIFACT_EXPECTATION: '{exp.relative_path}' declared multiple times.")
            continue
        seen_paths.add(exp.relative_path)

        confined, path_err = _confine_relative_path(ws_root, exp.relative_path)
        if path_err or confined is None:
            failure_reasons.append(path_err or "PATH_CONFINEMENT_VIOLATION")
            records.append(
                ArtifactEvidenceRecord(
                    artifact_id=f"art-err-{canonical_sha256({'p': exp.relative_path})[:12]}",
                    execution_id=exec_id,
                    task_id=task_id,
                    workspace_id=ws_id,
                    relative_path=exp.relative_path,
                    operation=ArtifactOperation.MISSING,
                    expected_operation=exp.expected_operation,
                    before_digest=exp.before_digest,
                    collection_timestamp=now_iso,
                    verification_timestamp=now_iso,
                    verification_status=ArtifactVerificationVerdict.FAILED,
                    failure_reason=path_err,
                )
            )
            continue

        exists = confined.exists()
        if exp.expected_operation == ArtifactOperation.DELETED:
            if exists:
                msg = f"ARTIFACT_NOT_DELETED: '{exp.relative_path}' still exists."
                failure_reasons.append(msg)
                records.append(
                    ArtifactEvidenceRecord(
                        artifact_id=f"art-del-{canonical_sha256({'p': exp.relative_path})[:12]}",
                        execution_id=exec_id,
                        task_id=task_id,
                        workspace_id=ws_id,
                        relative_path=exp.relative_path,
                        operation=ArtifactOperation.UNCHANGED,
                        expected_operation=ArtifactOperation.DELETED,
                        before_digest=exp.before_digest,
                        collection_timestamp=now_iso,
                        verification_timestamp=now_iso,
                        verification_status=ArtifactVerificationVerdict.FAILED,
                        failure_reason=msg,
                    )
                )
            else:
                records.append(
                    ArtifactEvidenceRecord(
                        artifact_id=f"art-del-{canonical_sha256({'p': exp.relative_path})[:12]}",
                        execution_id=exec_id,
                        task_id=task_id,
                        workspace_id=ws_id,
                        relative_path=exp.relative_path,
                        operation=ArtifactOperation.DELETED,
                        expected_operation=ArtifactOperation.DELETED,
                        before_digest=exp.before_digest,
                        collection_timestamp=now_iso,
                        verification_timestamp=now_iso,
                        verification_status=ArtifactVerificationVerdict.VERIFIED,
                    )
                )
            continue

        if not exists or not confined.is_file():
            status = ArtifactVerificationVerdict.FAILED if exp.required else ArtifactVerificationVerdict.NOT_APPLICABLE
            msg = f"MISSING_REQUIRED_ARTIFACT: '{exp.relative_path}' does not exist."
            if exp.required:
                failure_reasons.append(msg)
            records.append(
                ArtifactEvidenceRecord(
                    artifact_id=f"art-miss-{canonical_sha256({'p': exp.relative_path})[:12]}",
                    execution_id=exec_id,
                    task_id=task_id,
                    workspace_id=ws_id,
                    relative_path=exp.relative_path,
                    operation=ArtifactOperation.MISSING,
                    expected_operation=exp.expected_operation,
                    before_digest=exp.before_digest,
                    collection_timestamp=now_iso,
                    verification_timestamp=now_iso,
                    verification_status=status,
                    failure_reason=msg if exp.required else "Optional artifact absent.",
                )
            )
            continue

        after_digest, size, raw_bytes, read_err = _hash_file_bytes(confined)
        if read_err or after_digest is None or raw_bytes is None:
            partial_collection_failed = True
            failure_reasons.append(read_err or f"ARTIFACT_UNREADABLE: '{exp.relative_path}'")
            records.append(
                ArtifactEvidenceRecord(
                    artifact_id=f"art-err-{canonical_sha256({'p': exp.relative_path})[:12]}",
                    execution_id=exec_id,
                    task_id=task_id,
                    workspace_id=ws_id,
                    relative_path=exp.relative_path,
                    operation=ArtifactOperation.MISSING,
                    expected_operation=exp.expected_operation,
                    before_digest=exp.before_digest,
                    collection_timestamp=now_iso,
                    verification_timestamp=now_iso,
                    verification_status=ArtifactVerificationVerdict.FAILED,
                    failure_reason=read_err,
                )
            )
            continue

        observed_op = exp.expected_operation
        rec_status = ArtifactVerificationVerdict.VERIFIED
        rec_fail: Optional[str] = None

        if exp.expected_operation == ArtifactOperation.MODIFIED:
            if exp.before_digest is not None and exp.before_digest == after_digest:
                observed_op = ArtifactOperation.UNCHANGED
                rec_status = ArtifactVerificationVerdict.FAILED
                rec_fail = f"ARTIFACT_UNCHANGED: '{exp.relative_path}' digest identical to before_digest."
                failure_reasons.append(rec_fail)
        elif exp.expected_operation == ArtifactOperation.UNCHANGED:
            if exp.before_digest is not None and exp.before_digest != after_digest:
                observed_op = ArtifactOperation.MODIFIED
                rec_status = ArtifactVerificationVerdict.FAILED
                rec_fail = f"UNEXPECTED_MODIFICATION: '{exp.relative_path}' changed unexpectedly."
                failure_reasons.append(rec_fail)

        if exp.expected_after_digest is not None and exp.expected_after_digest != after_digest:
            rec_status = ArtifactVerificationVerdict.FAILED
            rec_fail = f"DIGEST_MISMATCH: '{exp.relative_path}' sha256 '{after_digest}' != expected '{exp.expected_after_digest}'."
            failure_reasons.append(rec_fail)

        try:
            text_content = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            text_content = ""

        if exp.run_invariants and text_content:
            inv = InvariantGuard.check_code(text_content, filename=Path(exp.relative_path).name)
            if not inv.passed:
                rec_status = ArtifactVerificationVerdict.FAILED
                v_ids = [v.rule_id for v in inv.violations]
                rec_fail = f"INVARIANT_VIOLATION in '{exp.relative_path}': {v_ids}"
                failure_reasons.append(rec_fail)
                all_violations.extend(inv.violations)

        compute_artifact_identity_from_code(
            text_content or after_digest,
            filename=exp.relative_path,
        )
        ident = ArtifactIdentity(
            artifact_id=f"art-{after_digest[:16]}",
            artifact_sha256=after_digest,
            relative_path=exp.relative_path,
            file_inventory={exp.relative_path: after_digest},
        )
        identities.append(ident)

        records.append(
            ArtifactEvidenceRecord(
                artifact_id=ident.artifact_id,
                execution_id=exec_id,
                task_id=task_id,
                workspace_id=ws_id,
                relative_path=exp.relative_path,
                operation=observed_op,
                expected_operation=exp.expected_operation,
                before_digest=exp.before_digest,
                after_digest=after_digest,
                artifact_size=size,
                collection_timestamp=now_iso,
                verification_timestamp=now_iso,
                verification_status=rec_status,
                failure_reason=rec_fail,
            )
        )

    return records, identities, all_violations, failure_reasons, seen_paths, partial_collection_failed


def inspect_protected_paths(
    *,
    ws_root: Path,
    task_spec: TrustedTaskExpectationSpec,
    seen_paths: set[str],
    exec_id: str,
    task_id: str,
    ws_id: str,
    now_iso: str,
) -> Tuple[List[ArtifactEvidenceRecord], List[str]]:
    """Verify protected paths were not modified without authorization."""
    records: List[ArtifactEvidenceRecord] = []
    failure_reasons: List[str] = []
    for prot_rel in task_spec.protected_paths:
        if prot_rel in seen_paths:
            continue
        confined_p, path_err = _confine_relative_path(ws_root, prot_rel)
        if path_err or confined_p is None:
            failure_reasons.append(path_err or f"PROTECTED_PATH_ERROR: {prot_rel}")
            continue
        expected_before = task_spec.protected_before_digests.get(prot_rel)
        if confined_p.is_file():
            curr_digest, _, _, _ = _hash_file_bytes(confined_p)
            if expected_before is None or curr_digest != expected_before:
                msg = f"UNEXPECTED_PROTECTED_MODIFICATION: Protected path '{prot_rel}' modified without authorization."
                failure_reasons.append(msg)
                records.append(
                    ArtifactEvidenceRecord(
                        artifact_id=f"art-prot-{canonical_sha256({'p': prot_rel})[:12]}",
                        execution_id=exec_id,
                        task_id=task_id,
                        workspace_id=ws_id,
                        relative_path=prot_rel,
                        operation=ArtifactOperation.UNEXPECTED,
                        before_digest=expected_before,
                        after_digest=curr_digest,
                        collection_timestamp=now_iso,
                        verification_timestamp=now_iso,
                        verification_status=ArtifactVerificationVerdict.FAILED,
                        failure_reason=msg,
                    )
                )
    return records, failure_reasons


def evaluate_test_evidence(
    *,
    test_evidence: Optional[TestExecutionEvidence],
    test_exemption: Optional[TestExemptionPolicy],
    exec_id: str,
    ws_id: str,
    bundle_digest: str,
) -> Tuple[
    Optional[TestRunResult],
    Literal["PASS", "FAIL", "INCOMPLETE", "NOT_APPLICABLE"],
    List[str],
    bool,
    List[str],
]:
    """Validate TestExecutionEvidence or authorized TestExemptionPolicy."""
    l4_run: Optional[TestRunResult] = None
    test_status: Literal["PASS", "FAIL", "INCOMPLETE", "NOT_APPLICABLE"] = "INCOMPLETE"
    test_refs: List[str] = []
    test_requested = True
    failure_reasons: List[str] = []

    if test_exemption is not None and test_exemption.exempt:
        if (
            not test_exemption.policy_authorized
            or not (test_exemption.governance_decision_id or "").strip()
            or not test_exemption.reason.strip()
        ):
            failure_reasons.append("UNAUTHORIZED_TEST_EXEMPTION: Exemption requires verified UniGov policy authorization.")
            test_status = "FAIL"
            l4_run = TestRunResult(
                command="exemption-check",
                exit_code=1,
                passed=False,
                status="INVALID",
                failures=["UNAUTHORIZED_TEST_EXEMPTION"],
            )
        else:
            test_status = "NOT_APPLICABLE"
            test_requested = False
            test_refs.append(f"exempt:{test_exemption.governance_decision_id}")
    elif test_evidence is None:
        failure_reasons.append("MISSING_TEST_EVIDENCE: Trusted test execution evidence is required.")
        test_status = "INCOMPLETE"
    elif test_evidence.producer_id not in TRUSTED_TEST_PRODUCERS:
        failure_reasons.append(f"UNTRUSTED_TEST_PRODUCER: '{test_evidence.producer_id}' is not a trusted test runner.")
        test_status = "FAIL"
        l4_run = TestRunResult(
            command=test_evidence.test_command,
            exit_code=1,
            passed=False,
            status="INVALID",
            failures=["UNTRUSTED_TEST_PRODUCER"],
        )
    elif test_evidence.execution_id != exec_id or test_evidence.workspace_id != ws_id:
        failure_reasons.append("CROSS_EXECUTION_TEST_EVIDENCE: Test evidence execution_id or workspace_id mismatch.")
        test_status = "FAIL"
        l4_run = TestRunResult(
            command=test_evidence.test_command,
            exit_code=1,
            passed=False,
            status="INVALID",
            failures=["CROSS_EXECUTION_TEST_EVIDENCE"],
        )
    elif test_evidence.artifact_bundle_digest is not None and test_evidence.artifact_bundle_digest != bundle_digest:
        failure_reasons.append("STALE_TEST_EVIDENCE: Test evidence artifact digest does not match collected artifacts.")
        test_status = "FAIL"
        l4_run = TestRunResult(
            command=test_evidence.test_command,
            exit_code=1,
            passed=False,
            status="INVALID",
            failures=["STALE_TEST_EVIDENCE"],
        )
    elif test_evidence.status in ("CANCELLED", "INCOMPLETE"):
        failure_reasons.append(f"INCOMPLETE_TEST_RUN: Test execution ended with status={test_evidence.status}.")
        test_status = "INCOMPLETE"
        l4_run = TestRunResult(
            command=test_evidence.test_command,
            exit_code=test_evidence.exit_code,
            passed=False,
            status="INCOMPLETE",
            failures=list(test_evidence.failures) or [f"TEST_{test_evidence.status}"],
        )
    elif test_evidence.status == "INVALID":
        failure_reasons.append("INVALID_TEST_EVIDENCE: Test runner reported INVALID.")
        test_status = "FAIL"
        l4_run = TestRunResult(
            command=test_evidence.test_command,
            exit_code=test_evidence.exit_code,
            passed=False,
            status="INVALID",
            failures=list(test_evidence.failures) or ["INVALID_TEST_EVIDENCE"],
        )
    elif test_evidence.exit_code != 0 or test_evidence.failed_count > 0 or test_evidence.passed_count <= 0:
        failure_reasons.append(
            f"TESTS_FAILED: exit_code={test_evidence.exit_code}, passed={test_evidence.passed_count}, failed={test_evidence.failed_count}."
        )
        test_status = "FAIL"
        l4_run = TestRunResult(
            command=test_evidence.test_command,
            exit_code=test_evidence.exit_code,
            passed=False,
            status="FAIL",
            total_tests=test_evidence.passed_count + test_evidence.failed_count + test_evidence.skipped_count,
            passed_tests=test_evidence.passed_count,
            failed_tests=test_evidence.failed_count,
            skipped_tests=test_evidence.skipped_count,
            failures=list(test_evidence.failures) or ["TESTS_FAILED"],
        )
    else:
        test_status = "PASS"
        test_refs.append(test_evidence.test_evidence_id)
        l4_run = TestRunResult(
            command=test_evidence.test_command,
            exit_code=0,
            passed=True,
            status="PASS",
            total_tests=test_evidence.passed_count + test_evidence.skipped_count,
            passed_tests=test_evidence.passed_count,
            failed_tests=0,
            skipped_tests=test_evidence.skipped_count,
        )

    return l4_run, test_status, test_refs, test_requested, failure_reasons
