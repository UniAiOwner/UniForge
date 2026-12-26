# `UF-MA-04` — Security & Trust-Boundary Review

- **Workstream:** `UF-MA-04` (`P1` — Artifact-Bound Verification)
- **Feature Branch:** `feat/uf-mote-adapt-01-phase1`

---

## 1. Threats Addressed & Tested
1. **Stdout-Only Spoofing:** Eliminated. `LiveUniVerifyPort.verify_outcome()` never returns `VERIFIED_PASS` from `stdout` + `exit_code == 0`; missing trusted context returns `INCONCLUSIVE`.
2. **Untrusted Artifact Expectations:** `TrustedTaskExpectationSpec` rejects untrusted sources (`agent-stdout`) and empty expectations unless explicitly authorized.
3. **Path Traversal & Symlink Escapes:** `_confine_relative_path()` rejects absolute paths, `..`, NUL bytes, and symlinks resolving outside `workspace_root`.
4. **Cross-Execution & Self-Reported Test Evidence:** Rejects mismatched `execution_id`/`workspace_id`, untrusted `producer_id`, stale `artifact_bundle_digest`, cancelled/failed runs, and zero-test runs.
5. **Unauthorized Test Exemptions:** Rejects exemptions lacking `policy_authorized=True` and a valid `governance_decision_id`.
6. **Post-Verification Mutation (TOCTOU):** `recheck_artifact_bundle()` detects missing, modified, or tampered artifacts after initial verification.
7. **Unexpected Protected-File Changes:** `protected_paths` + `protected_before_digests` detect unauthorized changes outside expected scope.

## 2. Residual Risks & Boundaries (Honestly Documented)
1. **Residual `UF-MA-01` Identity Risk:** `record_human_decision()` in `governance_approvals.py` still accepts caller-supplied `approver_id`/`approver_role` without cryptographic session/IdP authentication (documented in `UF_MA_04_FORENSIC_REPORT.md` §0; not modified in `UF-MA-04`).
2. **Promotion-Time TOCTOU Caller Wiring:** `recheck_artifact_bundle()` is implemented and verified at the boundary in `test_n08`, but `SkillEvolutionEngine` / `unigov/executor.py` promotion callers are not yet wired to call it — that consumer integration belongs to `UF-MA-02`.
3. **Filesystem Atomicity:** `recheck_artifact_bundle()` narrows the TOCTOU window significantly, though non-atomic OS filesystems can always mutate between check and read without kernel-level snapshot locks.
