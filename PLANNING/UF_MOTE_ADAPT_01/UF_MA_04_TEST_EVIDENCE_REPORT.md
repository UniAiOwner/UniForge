# `UF-MA-04` — Test Evidence Report (Stages E & F)

- **Workstream:** `UF-MA-04` (`P1` — Artifact-Bound Verification)
- **Feature Branch:** `feat/uf-mote-adapt-01-phase1`

---

## 1. Executed Command & Summary
```bash
/home/uniai/.local/venv314/bin/pytest \
  tests/test_uf_ma_04_artifact_verification.py \
  tests/test_skill_runtime.py \
  tests/test_uf_ma_01_governance_approval.py \
  packages/univerify/tests/ \
  packages/uniskill/tests/contracts/ -v
```
- **Environment:** Python `3.14.10`, pytest `9.2.0`, `/home/uniai/.local/venv314/bin/python`
- **Exit Code:** `0`
- **Results:** **`185 passed, 0 failed, 0 skipped`** in `28.45s`

---

## 2. Positive & Integration Matrix (`P01`..`P07`)
- `test_p01_created_artifact_verified` — `PASSED`: Verified created file SHA-256 against disk bytes.
- `test_p02_modified_artifact_before_after_digests` — `PASSED`: Verified before/after digest transition on modified file.
- `test_p03_multiple_artifacts_reconciled` — `PASSED`: Reconciled multi-file bundle.
- `test_p04_p05_test_runner_conversion_and_correlation` — `PASSED`: Converted `TestRunResult` via `build_test_evidence_from_run_result()` and correlated `(execution_id, workspace_id)`.
- `test_p06_authorized_test_exemption_yields_not_applicable` — `PASSED`: Authorized `TestExemptionPolicy` yielded `test_status="NOT_APPLICABLE"`, `verdict=VERIFIED`.
- `test_p07_live_univerify_port_consumes_artifact_bundle` — `PASSED`: `LiveUniVerifyPort.verify_outcome()` returned `VERIFIED_PASS` with `verified_digest` and `artifact_evidence`.
- `tests/test_skill_runtime.py::test_live_bwrap_fails_closed_and_full_ecosystem_ports_pass_with_backend` — `PASSED`: Verified `INCONCLUSIVE` without task spec, and `VERIFIED_PASS` with `TrustedTaskExpectationSpec` + `TestExemptionPolicy`.

---

## 3. Negative & Security Matrix (`N01`..`N18`)
- `test_n01_n17_stdout_success_but_missing_artifact_fails` — `PASSED` (`VERIFIED_FAIL`, `MISSING_REQUIRED_ARTIFACT`).
- `test_n02_unchanged_required_modification_fails` — `PASSED` (`FAILED`, `ARTIFACT_UNCHANGED`).
- `test_n03_corrupted_or_invariant_violating_artifact_fails` — `PASSED` (`FAILED`, `invariant_passed=False`).
- `test_n04_digest_mismatch_fails` — `PASSED` (`FAILED`, `DIGEST_MISMATCH`).
- `test_n05_failed_tests_rejected` — `PASSED` (`FAILED`).
- `test_n06_missing_test_evidence_incomplete` — `PASSED` (`INCOMPLETE`).
- `test_n07_cross_execution_and_untrusted_test_evidence_rejected` — `PASSED` (`FAILED` on wrong `execution_id`, untrusted `producer_id="agent-self-report"`, and stale `artifact_bundle_digest`).
- `test_n08_toctou_post_verification_mutation_invalidates_verdict` — `PASSED` (`recheck_artifact_bundle` invalidated `VERIFIED -> FAILED (INVALID)` with `TOCTOU_MUTATION_DETECTED`).
- `test_n09_path_traversal_rejected` — `PASSED` (`../secret.txt`, `/etc/passwd`, NUL byte rejected).
- `test_n10_symlink_escape_rejected` — `PASSED` (`SYMLINK_ESCAPE` rejected).
- `test_n11_unexpected_protected_file_modification_fails` — `PASSED` (`UNEXPECTED_PROTECTED_MODIFICATION`).
- `test_n12_backend_unavailable_blocked` — `PASSED` (`BLOCKED`).
- `test_n13_n14_n15_n16_missing_exec_cancelled_tests_and_untrusted_specs` — `PASSED` (missing exec context -> `INCOMPLETE`, partial failure -> `FAILED`, cancelled test -> `INCOMPLETE`, untrusted `trust_source="agent-stdout"` -> `INCOMPLETE`, empty expectations -> `INCOMPLETE`).
- `test_n18_unauthorized_test_exemption_rejected` — `PASSED` (`FAILED`, `UNAUTHORIZED_TEST_EXEMPTION`).

---

## 4. Regression Coverage
- `tests/test_uf_ma_01_governance_approval.py`: `10 passed`
- `packages/univerify/tests/` (including `test_uvm_r1_formal_and_compat.py`, `test_adv_01_to_15.py`, `test_z3_prover.py`, `test_uv_c1_live_pytest_sandbox.py`, etc.): all `PASSED`
- `packages/uniskill/tests/contracts/`: all `PASSED`
