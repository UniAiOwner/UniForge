"""UF-MA-04: Artifact-Bound Verification Engine reusing UniVerify Evidence & DecisionEvaluator.

Binds:
  TrustedExecutionContext -> TrustedTaskExpectationSpec -> Disk Artifact Digests (SHA-256)
  -> InvariantGuard (on actual artifact contents) -> Trusted TestExecutionEvidence
  -> DecisionEvaluator (INVALID > FAIL > INCOMPLETE > PASS) -> ArtifactVerificationBundle
  -> recheck_artifact_bundle() (TOCTOU protection).
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from univerify.decision.evaluator import DecisionEvaluator
from univerify.decision.policy import DecisionStatus, VerificationPolicy
from univerify.evidence.artifact_identity import ArtifactIdentity, compute_artifact_identity_from_code
from univerify.evidence.canonicalization import canonical_sha256
from univerify.invariants import InvariantGuard
from univerify.models import (
    ArtifactScoreResult,
    InvariantCheckResult,
    InvariantViolation,
    TestRunResult,
)

TRUSTED_TASK_SPEC_SOURCES: frozenset[str] = frozenset(
    {"unigov-task-spec", "uniforge-workflow", "uniskill-manifest"}
)
TRUSTED_EXEC_PRODUCERS: frozenset[str] = frozenset(
    {"uniexec-engine", "uniexec-adapter", "uniforge-live-exec"}
)
TRUSTED_TEST_PRODUCERS: frozenset[str] = frozenset(
    {"univerify-test-runner", "uniexec-adapter"}
)


class ArtifactOperation(StrEnum):
    CREATED = "CREATED"
    MODIFIED = "MODIFIED"
    UNCHANGED = "UNCHANGED"
    DELETED = "DELETED"
    MISSING = "MISSING"
    UNEXPECTED = "UNEXPECTED"


class ArtifactVerificationVerdict(StrEnum):
    VERIFIED = "VERIFIED"
    FAILED = "FAILED"
    INCOMPLETE = "INCOMPLETE"
    BLOCKED = "BLOCKED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class ArtifactExpectation(BaseModel):
    relative_path: str
    expected_operation: ArtifactOperation
    before_digest: Optional[str] = None
    expected_after_digest: Optional[str] = None
    required: bool = True
    run_invariants: bool = True


class TrustedTaskExpectationSpec(BaseModel):
    task_id: str
    authorized_by: str
    trust_source: str = "uniforge-workflow"
    expected_artifacts: List[ArtifactExpectation] = Field(default_factory=list)
    protected_paths: List[str] = Field(default_factory=list)
    protected_before_digests: Dict[str, str] = Field(default_factory=dict)
    allow_empty_expectations: bool = False


class TrustedExecutionContext(BaseModel):
    execution_id: str
    workspace_id: str
    workspace_root: str
    producer_id: str = "uniforge-live-exec"
    correlation_id: str = ""


class ArtifactEvidenceRecord(BaseModel):
    artifact_id: str
    execution_id: str
    task_id: str
    workspace_id: str
    relative_path: str
    operation: ArtifactOperation
    expected_operation: Optional[ArtifactOperation] = None
    before_digest: Optional[str] = None
    after_digest: Optional[str] = None
    artifact_size: int = 0
    artifact_type: str = "file"
    collection_timestamp: str
    verification_timestamp: str
    test_evidence_refs: List[str] = Field(default_factory=list)
    provenance: str = "univerify-disk-inspector"
    verification_status: ArtifactVerificationVerdict
    failure_reason: Optional[str] = None


class TestExecutionEvidence(BaseModel):
    __test__ = False
    test_evidence_id: str
    execution_id: str
    producer_id: str
    test_command: str
    framework: str = "pytest"
    workspace_id: str
    exit_code: int
    status: Literal["PASS", "FAIL", "INCOMPLETE", "CANCELLED", "INVALID"]
    passed_count: int = 0
    failed_count: int = 0
    skipped_count: int = 0
    collection_timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    log_ref: Optional[str] = None
    artifact_bundle_digest: Optional[str] = None
    failures: List[str] = Field(default_factory=list)


class TestExemptionPolicy(BaseModel):
    __test__ = False
    exempt: bool = False
    reason: str = ""
    governance_decision_id: Optional[str] = None
    policy_authorized: bool = False
    scope: str = ""


class ArtifactVerificationBundle(BaseModel):
    verification_id: str
    correlation_id: str
    execution_id: str
    task_id: str
    workspace_id: str
    verdict: ArtifactVerificationVerdict
    decision_status: DecisionStatus
    test_status: Literal["PASS", "FAIL", "INCOMPLETE", "NOT_APPLICABLE"]
    bundle_digest: str
    artifact_records: List[ArtifactEvidenceRecord] = Field(default_factory=list)
    artifact_identities: List[ArtifactIdentity] = Field(default_factory=list)
    test_evidence_refs: List[str] = Field(default_factory=list)
    invariant_passed: bool = True
    failure_reasons: List[str] = Field(default_factory=list)
    verified_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


def build_test_evidence_from_run_result(
    run_result: TestRunResult,
    *,
    test_evidence_id: str,
    execution_id: str,
    workspace_id: str,
    producer_id: str = "univerify-test-runner",
    framework: str = "pytest",
    artifact_bundle_digest: Optional[str] = None,
    log_ref: Optional[str] = None,
) -> TestExecutionEvidence:
    """Convert a trusted UniVerify TestRunResult into correlated TestExecutionEvidence."""
    return TestExecutionEvidence(
        test_evidence_id=test_evidence_id,
        execution_id=execution_id,
        producer_id=producer_id,
        test_command=run_result.command,
        framework=framework,
        workspace_id=workspace_id,
        exit_code=run_result.exit_code,
        status=run_result.status,
        passed_count=run_result.passed_tests,
        failed_count=run_result.failed_tests + run_result.error_tests,
        skipped_count=run_result.skipped_tests,
        log_ref=log_ref,
        artifact_bundle_digest=artifact_bundle_digest or run_result.post_workspace_digest,
        failures=list(run_result.failures),
    )


def _confine_relative_path(workspace_root: Path, rel_path: str) -> tuple[Optional[Path], Optional[str]]:
    """Enforce relative-path confinement and symlink-escape rejection."""
    if not rel_path or "\x00" in rel_path:
        return None, f"PATH_CONFINEMENT_VIOLATION: Invalid empty or NUL path '{rel_path}'."
    candidate = Path(rel_path)
    if candidate.is_absolute():
        return None, f"PATH_CONFINEMENT_VIOLATION: Absolute path '{rel_path}' rejected."
    if ".." in candidate.parts:
        return None, f"PATH_CONFINEMENT_VIOLATION: Traversal '..' in '{rel_path}' rejected."

    ws_resolved = workspace_root.resolve()
    joined = workspace_root / candidate
    # Walk each parent/self to detect symlinks escaping workspace_root
    probe = workspace_root
    for part in candidate.parts:
        probe = probe / part
        if probe.is_symlink():
            try:
                target = probe.resolve(strict=True)
            except OSError as exc:
                return None, f"SYMLINK_ESCAPE: Broken or unreadable symlink '{rel_path}': {exc}"
            if ws_resolved not in target.parents and target != ws_resolved:
                return None, f"SYMLINK_ESCAPE: '{rel_path}' resolves outside workspace '{ws_resolved}'."

    resolved = joined.resolve(strict=False)
    if ws_resolved not in resolved.parents and resolved != ws_resolved:
        return None, f"PATH_CONFINEMENT_VIOLATION: '{rel_path}' escapes workspace."
    return joined, None


def _hash_file_bytes(file_path: Path) -> tuple[Optional[str], int, Optional[bytes], Optional[str]]:
    try:
        raw = file_path.read_bytes()
    except OSError as exc:
        return None, 0, None, f"ARTIFACT_UNREADABLE: {exc}"
    return hashlib.sha256(raw).hexdigest(), len(raw), raw, None


def _bundle_digest_from_records(records: List[ArtifactEvidenceRecord]) -> str:
    payload = {
        r.relative_path: {
            "operation": r.operation.value,
            "after_digest": r.after_digest,
            "status": r.verification_status.value,
        }
        for r in sorted(records, key=lambda item: item.relative_path)
    }
    return canonical_sha256(payload)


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

        ident = compute_artifact_identity_from_code(
            text_content or after_digest,
            filename=exp.relative_path,
        )
        # Ensure exact file-byte sha256 is preserved on ArtifactIdentity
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

    # Check protected_paths for unexpected changes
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

    bundle_digest = _bundle_digest_from_records(records)

    # Validate Test Evidence or Authorized Exemption
    l4_run: Optional[TestRunResult] = None
    test_status: Literal["PASS", "FAIL", "INCOMPLETE", "NOT_APPLICABLE"] = "INCOMPLETE"
    test_refs: List[str] = []
    test_requested = True

    if test_exemption is not None and test_exemption.exempt:
        if not test_exemption.policy_authorized or not (test_exemption.governance_decision_id or "").strip() or not test_exemption.reason.strip():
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
    else:
        if test_evidence is None:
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
