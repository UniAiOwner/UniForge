# UF-MA-02 WP-3 P4–P8 — Implementation Authorization Package

**Directive:** `UF-MA-02-WP3-P4-P8-PREAUTH-01`  
**Campaign:** `UF-MOTE-ADAPT-01`  
**Branch / HEAD:** `feat/uf-mote-adapt-01-phase1` @ `e28efcb6d29e8433dacf7aff35642a7f3e764b73`  
**Final Package Status:** `PARTIALLY_READY`

---

## 1. Executive Summary & Why Status is `PARTIALLY_READY`

- **What was recovered:** `PLANNING/UF_MOTE_ADAPT_01/UF_MA_02_WP3_P0_P1_COMPLETION_REPORT.md` (line 45) defines `Batch 3 (P4–P8 — Compatibility, Adversarial Tests, Static Audit, Regression & Certification)`.
- **What was NOT separately defined in historical docs:** Individual per-number phase charters (`P4`, `P5`, `P6`, `P7`, `P8` individually) do not exist in repository planning docs or `.unigov/state.db`. Therefore, individual phase boundaries are marked `SCOPE_NOT_RECOVERED` at per-phase granularity, and an explicit 5-phase decomposition of the recovered `Batch 3` charter is proposed below for Founder sign-off.
- **P3 Prerequisite:** `P3_VERIFIED_WITH_CARRIED_CONDITIONS` preserved unchanged (`176` reported P3 regression tests; `178` in latest combined suite).

## 2. Proposed Execution Order & Phase Scope (Pending Founder Confirmation)

1. **P4 — Cross-Component Compatibility Verification:** Verify all callers (`uniskill`, `unigov`, `uniforge` runtime) against P2/P3 contracts.
2. **P5 — Cross-Component Adversarial & Security Testing:** Execute symlink/path traversal, TOCTOU, forged governance ID, and fail-closed human-gate adversarial tests.
3. **P6 — Static Bypass Closure Audit:** Repository-wide `rg`/AST audit proving zero unapproved direct canonical writes or background auto-sync calls remain.
4. **P7 — Full Monorepo Regression Suite:** Execute full regression across `UF-MA-01`, `UF-MA-04`, `UF-MA-02` (`WP-1`, `WP-2`, `WP-3`), `packages/uniskill`, `packages/unigov`, and `tests/test_skill_runtime.py`.
5. **P8 — WP-3 Final Certification & Gate Closure:** Issue consolidated WP-3 certification carrying forward MA-01 & WP-2 residual risks, unlocking `WP-4` review.

## 3. Explicit Founder Decisions Required Before Implementation

1. **Approve `Batch 3` -> `P4–P8` Mapping:** Confirm the 5-phase decomposition (`P4` Compatibility -> `P5` Adversarial -> `P6` Static Audit -> `P7` Full Regression -> `P8` WP-3 Certification).
2. **Authorize Execution Mode:** Confirm whether `P4–P8` may execute sequentially in one autonomous run (stopping only on defect/blocker) while keeping `WP-4` (`LOCKED`) and `UF-MA-03` (`BLOCKED`) untouched until `P8` completes.

## 4. Package Deliverables Created

1. `UF_MA_02_WP3_P4_P8_ORIGINAL_SCOPE_RECOVERY.md`
2. `UF_MA_02_WP3_P4_P8_DEPENDENCY_MATRIX.md`
3. `UF_MA_02_WP3_P4_P8_SOURCE_AND_TEST_IMPACT.md`
4. `UF_MA_02_WP3_P4_P8_SECURITY_ACCEPTANCE_MATRIX.md`
5. `UF_MA_02_WP3_P4_P8_IMPLEMENTATION_AUTHORIZATION_PACKAGE.md`
