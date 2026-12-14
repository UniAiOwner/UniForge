# `UF-MA-04` — Artifact-Bound Verification: Forensic Investigation & Preflight Report

- **Campaign:** `UF-MOTE-ADAPT-01` (Phase 1 — Core Trust & Learning Infrastructure)
- **Workstream:** `UF-MA-04` (`P1` — Artifact-Bound Verification)
- **Stage:** Stage A — Forensic Investigation (Zero source files modified)
- **Feature Branch / HEAD:** `feat/uf-mote-adapt-01-phase1` @ `e28efcb`
- **UniGov Task State:** `UF-MA-01` (`COMPLETED`) | `UF-MA-04` (`IN_PROGRESS`)

---

## 0. Mandatory Trust-Boundary Preflight (`UF-MA-01` Residual Review)

Read-only inspection of `packages/unigov/src/unigov/governance_approvals.py` and `src/uniforge/skill_runtime.py`:
1. **Principal Origin:** `record_human_decision()` accepts `approver_id: str` and `approver_role: str` directly as function arguments from its Python caller.
2. **Authentication Context:** There is **no** cryptographic session token, OS/CLI interactive TTY signature, or external Identity Provider assertion verifying that the caller of `record_human_decision()` is actually the named human principal.
3. **Actor & Role Validation:** `record_human_decision()` enforces non-empty `approver_id`, rejects `FORBIDDEN_MACHINE_APPROVERS` (`unigov-policy-engine`, `system`, `auto`, `bot`, `agent`, `pending-human-decision`), and validates `approver_role` against `AUTHORIZED_HUMAN_APPROVER_ROLES`.
4. **Operation & Scope Binding:** `evaluate_governance_approval()` and `record_human_decision()` bind `approval_request_id` to `(operation_id, scope_hash, scope_json)` and audit-log every decision in `audit_logs`.
5. **Residual MA-01 Governance Risk (Documented, Not Rewritten Here):** Because `record_human_decision()` trusts caller-supplied `approver_id` and `approver_role` without a signed/authenticated human session token, a malicious or buggy programmatic caller with write access to `.unigov/state.db` could supply a valid human name/role string. Closing this requires a future authenticated principal/signing layer (out of `UF-MA-04` scope; preserved as a residual `UF-MA-01` limitation).

---

## 1. Actual Architecture

UniForge currently splits execution and verification across three packages:
- **Execution (`packages/uniexec/src/uniexec/`):** `UniExecEngine`, `LinuxBubblewrapBackend`, `ExecutionRequest`, `ExecutionResult` (`status`, `stdout`, `stderr`, `error_code`, `error_message`).
- **Verification (`packages/univerify/src/univerify/`):**
  - `InvariantGuard` (`invariants.py`) — regex/AST static checks on source/text.
  - `evidence/artifact_identity.py` — `ArtifactIdentity`, `compute_artifact_identity_from_code()`, `compute_artifact_identity_from_dir()` (with `SYMLINK_ESCAPE` detection and `_IGNORED_DIRS` filtering).
  - `evidence/manifest.py` — `EvidenceManifest` binding `original_digest`, `tested_digest`, `final_digest`, `artifact_identity`, and `manifest_digest`.
  - `evidence/verification.py` — `verify_evidence_bundle()` checking manifest tamper, `original == tested == final`, Ed25519 signature, expiry, and nonce replay.
  - `decision/evaluator.py` — `DecisionEvaluator.evaluate()` enforcing `INVALID > FAIL > INCOMPLETE > PASS`.
  - `test_runner.py` & `execution/uniexec_adapter.py` — `TestRunner` & `UniExecAdapter` returning `TestRunResult` (`command`, `exit_code`, `passed`, `status`, `total_tests`, `passed_tests`, `failed_tests`, `error_tests`, `skipped_tests`, `pre_workspace_digest`, `post_workspace_digest`).
- **Runtime Adapter (`src/uniforge/skill_runtime.py:154-193`):** `LiveUniVerifyPort.verify_outcome()` bypasses `ArtifactIdentity`, `EvidenceManifest`, `TestRunResult`, and `DecisionEvaluator` completely — calling only `InvariantGuard.check_code(execution_response.stdout)`.

---

## 2. Call Graph & Integration Classification

| Component / Caller | File & Line | Classification | Notes |
| :--- | :--- | :--- | :--- |
| `execute_governed_skill_lifecycle` -> `univerify_port.verify_outcome(...)` | `packages/uniskill/src/uniskill/ecosystem.py:214-226` | `LIVE_NOT_VERIFIED` | Calls `UniVerifyPort.verify_outcome` and checks `status == VERIFIED_PASS and independent` |
| `LiveUniVerifyPort.verify_outcome` | `src/uniforge/skill_runtime.py:157-192` | `ADAPTER_ONLY` (Defective) | Only checks `execution_response.exit_code == 0` and `InvariantGuard.check_code(stdout)` |
| `TestLiveSkillRuntimeAdapters` | `tests/test_skill_runtime.py:123-185` | `TEST_ONLY` | Uses `build_live_skill_lifecycle_ports` with `_VerifiedTestBackend` |
| `test_uvm_r1_formal_and_compat.py` / `test_adv_01_to_15.py` | `packages/univerify/tests/...` | `TEST_ONLY` | Tests `LiveUniVerifyPort().verify_outcome()` on `exit_code=1` & `InvariantGuard` violations |
| `test_phase6_to_8_lifecycle.py` | `packages/uniskill/tests/contracts/...:56-62` | `TEST_ONLY` | Uses mock `_VerifyPort` |
| `ArtifactIdentity` / `EvidenceManifest` / `DecisionEvaluator` | `packages/univerify/src/univerify/evidence/` & `decision/` | `STANDALONE` | Implemented inside `univerify` but **not** wired into `LiveUniVerifyPort` |
| `unigov/executor.py:1505` / `uniskill/cli.py:277` | `distill_lesson_into_skill` | `BYPASS` | Does not invoke `UniVerify` at all (scheduled for `UF-MA-02`) |

---

## 3. Existing Reusable Contracts
1. `packages/uniskill/src/uniskill/ecosystem.py:25-73`: `VerificationStatus` (`VERIFIED_PASS`, `VERIFIED_FAIL`, `INCONCLUSIVE`), `ExecutionRequestContract`, `ExecutionResponseContract`, `VerificationResultContract`, `UniVerifyPort`.
2. `packages/univerify/src/univerify/evidence/artifact_identity.py:19-82`: `ArtifactIdentity`, `compute_artifact_identity_from_dir()` (includes symlink escape rejection).
3. `packages/univerify/src/univerify/evidence/manifest.py:15-42`: `EvidenceManifest` (`original_digest`, `tested_digest`, `final_digest`, `manifest_digest`).
4. `packages/univerify/src/univerify/models.py:64-82`: `TestRunResult` (`status`, `exit_code`, `total_tests`, `passed_tests`, `failed_tests`, `error_tests`, `skipped_tests`, `pre_workspace_digest`, `post_workspace_digest`).
5. `packages/univerify/src/univerify/decision/evaluator.py:24-121`: `DecisionEvaluator`.

---

## 4. Reproduced Verification Defect (Read-Only Controlled Test)
Executed without modifying any repository files:
```bash
/home/uniai/.local/venv314/bin/python -c '
from uniforge.skill_runtime import LiveUniVerifyPort
from uniskill.ecosystem import ExecutionResponseContract
port = LiveUniVerifyPort()
resp = ExecutionResponseContract(executed=True, exit_code=0, stdout="{\"status\": \"ok\", \"created_file\": \"nonexistent_artifact.py\"}\n")
res = port.verify_outcome(correlation_id="repro-001", skill_id="dummy-skill", skill_version="1.0.0", execution_response=resp)
print(res.status.value, res.independent, res.summary)
'
```
- **Observed Output:** `VERIFIED_PASS True Independently verified dummy-skill@1.0.0 output.`
- **Verdict:** Defect reproduced. `LiveUniVerifyPort` reported `VERIFIED_PASS` (`independent=True`) even though `nonexistent_artifact.py` does not exist on disk and zero test evidence was provided.

---

## 5. Existing Test Coverage
- `tests/test_skill_runtime.py`: Covers `LiveUniVerifyPort` only on a happy-path `_VerifiedTestBackend` where `stdout` is `"bwrap-ok"`.
- `packages/univerify/tests/test_uvm_r1_formal_and_compat.py:294-310` & `test_adv_01_to_15.py:239-248`: Cover `LiveUniVerifyPort` failing on `exit_code=1` or `InvariantGuard` violations in `stdout`.
- **Zero existing tests** check missing artifacts, unchanged files, SHA-256 mismatch, TOCTOU post-verification mutation, path traversal, symlink escapes, missing/failed test evidence, or cross-execution evidence reuse on `LiveUniVerifyPort`.

---

## 6. Identified Bypasses & Artifact Collection Limitations
1. **Stdout-only bypass:** `LiveUniVerifyPort` trusts `ExecutionResponseContract.stdout` and `exit_code == 0` without workspace inspection.
2. **Missing execution correlation:** `ExecutionResponseContract` carries no `execution_id`, `workspace_root`, `expected_artifacts`, or `test_evidence`.
3. **No before/after digest capture:** `LiveUniExecPort` does not capture pre-execution vs. post-execution workspace/artifact digests.
4. **No TOCTOU re-check:** Nothing re-hashes artifacts after verification to detect post-verification tampering.

---

## 7. Security & Trust Boundaries
- Agent/subprocess `stdout`, `exit_code`, and self-reported file paths/digests are **untrusted claims**.
- Verifier must compute SHA-256 directly from workspace bytes, confine all relative paths inside `workspace_root` (rejecting `..`, absolute paths, NUL bytes, and symlinks resolving outside `workspace_root`), and reject cross-execution or stale test evidence.

---

## 8. Proposed Minimal Implementation & Exact Files to Change
1. **`packages/univerify/src/univerify/artifact_verifier.py` (new module):**
   - Reuse `ArtifactIdentity`, `EvidenceManifest`, `TestRunResult`, `InvariantGuard`, and `DecisionEvaluator`.
   - Define `ArtifactExpectation`, `ArtifactEvidenceRecord`, `TestExecutionEvidence`, `TestExemptionPolicy`, `ArtifactVerificationBundle`, and `verify_execution_artifacts()` with fail-closed reconciliation, path-confinement, symlink-escape rejection, TOCTOU digest recheck, and `PASS / FAIL / INCOMPLETE / BLOCKED` mapping.
2. **`packages/uniskill/src/uniskill/ecosystem.py`:**
   - Backward-compatibly extend `ExecutionResponseContract` (optional `execution_id`, `workspace_root`, `expected_artifacts`, `test_evidence`, `test_exemption`) and `VerificationResultContract` (optional `verification_id`, `execution_id`, `artifact_evidence`, `test_evidence_refs`, `verified_digest`, `failure_reasons`).
3. **`src/uniforge/skill_runtime.py`:**
   - Upgrade `LiveUniExecPort` to attach `execution_id` and capture before/after workspace/script evidence when `workspace_root` is provided.
   - Upgrade `LiveUniVerifyPort.verify_outcome()` to execute `verify_execution_artifacts()` (fail-closed when artifact expectations/evidence are missing or invalid, rather than falling back to stdout-only `VERIFIED_PASS`).
4. **Tests:**
   - `tests/test_uf_ma_04_artifact_verification.py` (all 18 negative-path + 7 positive-path scenarios).
   - Update `tests/test_skill_runtime.py` to supply real workspace/artifact expectations & test evidence (and verify fail-closed rejection when absent).

---

## 9. Migration Requirements
- None for SQLite schema in `UF-MA-04` (verification contracts are Pydantic models in `univerify`/`uniskill`; existing `tests/test_uvm_r1_formal_and_compat.py`, `test_adv_01_to_15.py`, and `test_phase6_to_8_lifecycle.py` remain backward-compatible).

---

## 10. Acceptance Test Matrix (`MA04-AC01`..`MA04-AC15`)
- Positive (7): Created artifact, modified artifact, multi-artifact bundle, correlated passing test suite, matching execution IDs, explicit authorized test exemption, skill lifecycle consumption.
- Negative (18): Missing artifact, unchanged required-change file, corrupted/unreadable artifact, digest mismatch, failed tests, missing test evidence, wrong-execution test evidence, post-verification mutation (TOCTOU), path traversal, symlink escape, unexpected protected file modification, backend unavailable, missing execution ID, partial collection failure, cancelled test run, malformed evidence, stdout-success-with-broken-artifact.
