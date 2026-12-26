"""Artifact verification models, enums, trust constants, and path/hash helpers."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Dict, List, Literal, Optional
from pydantic import BaseModel, Field

from univerify.decision.policy import DecisionStatus
from univerify.evidence.artifact_identity import ArtifactIdentity
from univerify.evidence.canonicalization import canonical_sha256
from univerify.models import TestRunResult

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
