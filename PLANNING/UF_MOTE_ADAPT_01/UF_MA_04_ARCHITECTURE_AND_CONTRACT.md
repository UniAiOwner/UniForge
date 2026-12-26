# `UF-MA-04` — Architecture & Contract Specification

- **Workstream:** `UF-MA-04` (`P1` — Artifact-Bound Verification)
- **Stage:** Stage B — Contract Design
- **Feature Branch:** `feat/uf-mote-adapt-01-phase1`

---

## 1. Verification Lifecycle
`EXECUTION_STARTED -> EXECUTION_COMPLETED -> ARTIFACT_COLLECTION -> ARTIFACT_INTEGRITY_CHECK -> TEST_EVIDENCE_VALIDATION -> INVARIANT_VALIDATION -> EVIDENCE_CORRELATION -> VERIFICATION_VERDICT`

---

## 2. Artifact Evidence Contract (`packages/univerify/src/univerify/artifact_verifier.py`)

### 2.1 Enums
- `ArtifactOperation(StrEnum)`: `CREATED`, `MODIFIED`, `UNCHANGED`, `DELETED`, `MISSING`, `UNEXPECTED`
- `ArtifactVerificationVerdict(StrEnum)`: `VERIFIED`, `FAILED`, `INCOMPLETE`, `BLOCKED`, `NOT_APPLICABLE`

### 2.2 `ArtifactExpectation`
- `relative_path: str` (confined inside `workspace_root`; rejects `..`, absolute paths, NUL bytes, symlink escapes)
- `expected_operation: ArtifactOperation` (`CREATED`, `MODIFIED`, `DELETED`, or `UNCHANGED`)
- `before_digest: Optional[str] = None`
- `expected_after_digest: Optional[str] = None` (optional pinned hash)
- `required: bool = True`
- `run_invariants: bool = True`

### 2.3 `ArtifactEvidenceRecord`
- `artifact_id: str`
- `execution_id: str`
- `task_id: str`
- `workspace_id: str`
- `relative_path: str`
- `operation: ArtifactOperation`
- `expected_operation: Optional[ArtifactOperation]`
- `before_digest: Optional[str]`
- `after_digest: Optional[str]` (computed directly from disk bytes via `hashlib.sha256`)
- `artifact_size: int = 0`
- `artifact_type: str = "file"`
- `collection_timestamp: str`
- `verification_timestamp: str`
- `test_evidence_refs: List[str]`
- `provenance: str = "univerify-disk-inspector"`
- `verification_status: ArtifactVerificationVerdict`
- `failure_reason: Optional[str] = None`

---

## 3. Test Evidence Contract

### 3.1 `TestExecutionEvidence`
- `test_evidence_id: str`
- `execution_id: str` (must match the verified `execution_id`)
- `test_command: str`
- `framework: str` (`pytest`, `unittest`, `gradle`, etc.)
- `workspace_id: str`
- `exit_code: int`
- `status: Literal["PASS", "FAIL", "INCOMPLETE", "CANCELLED", "INVALID"]`
- `passed_count: int = 0`
- `failed_count: int = 0`
- `skipped_count: int = 0`
- `collection_timestamp: str`
- `log_ref: Optional[str] = None`
- `artifact_digest_ref: Optional[str] = None` (when set, must match collected artifact bundle digest)

### 3.2 `TestExemptionPolicy`
- `exempt: bool = False`
- `reason: str = ""`
- `authorized_by: str = ""` (must be non-empty when `exempt=True`)

### 3.3 Test Validation Rules (Fail-Closed)
1. If `test_exemption.exempt` is `True` with non-empty `reason` and `authorized_by`: exemption recorded (`NOT_APPLICABLE`), verification proceeds.
2. Otherwise:
   - Missing `test_evidence` -> `INCOMPLETE`.
   - `test_evidence.execution_id != execution_id` -> `FAILED` (`CROSS_EXECUTION_TEST_EVIDENCE`).
   - `test_evidence.status in ("CANCELLED", "INCOMPLETE", "INVALID")` -> `INCOMPLETE` / `FAILED`.
   - `test_evidence.exit_code != 0` or `test_evidence.failed_count > 0` or `test_evidence.passed_count <= 0` -> `FAILED`.
   - If `test_evidence.artifact_digest_ref` is provided and differs from the collected bundle digest -> `FAILED` (`STALE_TEST_EVIDENCE`).

---

## 4. Reconciliation & Fail-Closed Rules
1. Missing `execution_id` or missing `workspace_root` -> `INCOMPLETE` (mapped to `VerificationStatus.INCONCLUSIVE` in `VerificationResultContract`, never `VERIFIED_PASS`).
2. Empty `expected_artifacts` -> `INCOMPLETE` (missing expected-output specification never auto-passes).
3. Path traversal (`..`, absolute, NUL) or symlink resolving outside `workspace_root` -> `FAILED` (`PATH_CONFINEMENT_VIOLATION`).
4. Expected `CREATED` but missing -> `FAILED`; Expected `MODIFIED` but `before_digest == after_digest` -> `FAILED`; Expected `MODIFIED` and `expected_after_digest` mismatch -> `FAILED`; Expected `DELETED` but file still exists -> `FAILED`.
5. Unexpected protected-file modification (`protected_paths` changed without expectation) -> `FAILED`.
6. Invariant check (`InvariantGuard.check_code`) runs on actual collected file contents (not stdout alone).
7. **TOCTOU Recheck Helper (`recheck_artifact_bundle`):** Re-hashes collected artifacts against `bundle_digest` before promotion; any post-verification change invalidates the verdict (`FAILED`).
8. **Backward-Compatibility Mapping:**
   - `ArtifactVerificationVerdict.VERIFIED` -> `VerificationStatus.VERIFIED_PASS`
   - `ArtifactVerificationVerdict.FAILED` -> `VerificationStatus.VERIFIED_FAIL`
   - `ArtifactVerificationVerdict.INCOMPLETE` / `BLOCKED` -> `VerificationStatus.INCONCLUSIVE`
   - `ExecutionResponseContract` & `VerificationResultContract` add only optional defaulted fields so existing callers (`test_uvm_r1_formal_and_compat.py`, `test_adv_01_to_15.py`, `test_phase6_to_8_lifecycle.py`) stay 100% compatible.
