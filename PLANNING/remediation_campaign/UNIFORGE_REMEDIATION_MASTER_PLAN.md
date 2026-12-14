# UniForge 2.0 — Remediation & Independent Assurance Master Plan

**Campaign ID:** `UF-REM-2026-01`
**Execution Order:** `Stage 0 (Baseline) -> Stage 1 (CI / F-01) -> Stage 2 (UniGov / F-03) -> Stage 3 (UniExec) -> Stage 4 (UniMemory, UniSkill, UniVerify) -> Stage 5 (UniBus & UniWatch) -> Stage 6 (Triad & Deliberation) -> Stage 7 (Integration & Certification / F-04, F-05, F-06) -> Stage 8 (P12 Real APK Visual Validation / F-02)`

## Campaign Rules
1. **No blind implementation:** Reproduce root cause on current HEAD before mutating code.
2. **No false closure:** Implemented != Tested != Independently Verified.
3. **No premature certification:** Upstream gates must pass before downstream stages unlock.
4. **No destructive changes:** Preserve existing passing behavior and protected files.
5. **No unsupported claims:** Unavailable hardware/devices must be marked `BLOCKED` or `CONDITIONAL_UNINSTRUMENTED`.

---

## Hierarchical Task DAG (1 Milestone -> 9 Stage Modules -> 27 Discrete Tasks)

### Stage 0 — Fresh Forensic Baseline (`UF-REM-S0`) [READY]
- **UF-REM-S0-T1:** Git HEAD (`e28efcb` vs `528eba5`), branch & CI workflow inventory -> `PLANNING/remediation_campaign/STAGE_0_FORENSIC_BASELINE.md`
- **UF-REM-S0-T2:** Revalidate F-01..F-06 on current source & build `FINDINGS_ROOT_CAUSE_REGISTER.md` + `PILLAR_OWNERSHIP_MATRIX.md`
- **UF-REM-S0-T3:** Map P12 dependencies & cross-pillar edges into `DEPENDENCY_DAG.md`

### Stage 1 — CI & Test Infrastructure (`UF-REM-S1`, F-01) [Depends on: `UF-REM-S0`]
- **UF-REM-S1-T1:** Audit `pyproject.toml`, `packages/*/pyproject.toml`, and `.github/workflows/*.yml` for missing deps (`numpy`, etc.)
- **UF-REM-S1-T2:** Fix dependency manifests & verify clean-room Python test collection (`test_p11`, `test_p12`, root + 9 packages)
- **UF-REM-S1-T3:** Run full monorepo `pytest` + `ruff` and emit `STAGE_COMPLETION_REPORTS/STAGE_1_CI.md`

### Stage 2 — UniGov Hardening (`UF-REM-S2`, F-03) [Depends on: `UF-REM-S1`]
- **UF-REM-S2-T1:** Refactor `packages/unigov/src/unigov/sentinel.py` to fail-closed (`INSPECTION_FAILED` state, zero silent empty violations)
- **UF-REM-S2-T2:** Add adversarial tests for approval bypass, state-transition locks, and sentinel inspection failure
- **UF-REM-S2-T3:** Verify `packages/unigov/tests/` 100% pass and emit `STAGE_COMPLETION_REPORTS/STAGE_2_UNIGOV.md`

### Stage 3 — UniExec Security Assurance (`UF-REM-S3`) [Depends on: `UF-REM-S2`]
- **UF-REM-S3-T1:** Audit `packages/uniexec` sandbox isolation, Bubblewrap bounds, RPC boundaries, and capability grants
- **UF-REM-S3-T2:** Add/run adversarial escape, path traversal, symlink, and revocation tests
- **UF-REM-S3-T3:** Verify `packages/uniexec/tests/` pass and emit `STAGE_COMPLETION_REPORTS/STAGE_3_UNIEXEC.md`

### Stage 4 — UniMemory, UniSkill & UniVerify (`UF-REM-S4`) [Depends on: `UF-REM-S3`]
- **UF-REM-S4-T1:** Verify `UniMemory` SQLite WAL concurrency, migrations, bitemporal consistency, and crash recovery
- **UF-REM-S4-T2:** Verify `UniSkill` trust, provenance, routing determinism, and cycle detection
- **UF-REM-S4-T3:** Verify `UniVerify` proof soundness, key-gate handling, and emit `STAGE_COMPLETION_REPORTS/STAGE_4_CORE_PILLARS.md`

### Stage 5 — UniBus & UniWatch Operational Reliability (`UF-REM-S5`) [Depends on: `UF-REM-S4`]
- **UF-REM-S5-T1:** Verify `UniBus` UDS IPC, lease expiry, concurrency, and event delivery guarantees
- **UF-REM-S5-T2:** Verify `UniWatch` inotify/polling event reliability, race handling, and diff logging
- **UF-REM-S5-T3:** Run `packages/unibus/tests` + `packages/uniwatch/tests` and emit `STAGE_COMPLETION_REPORTS/STAGE_5_BUS_WATCH.md`

### Stage 6 — Sovereign Triad & Deliberation (`UF-REM-S6`, F-05) [Depends on: `UF-REM-S5`]
- **UF-REM-S6-T1:** Expand `packages/triad` unit, adversarial, and failure-injection tests (remove `STATIC_ONLY`)
- **UF-REM-S6-T2:** Expand `packages/deliberation` MCTS reproducibility, bounded-execution, and failure-injection tests
- **UF-REM-S6-T3:** Verify Triad + Deliberation test suites and emit `STAGE_COMPLETION_REPORTS/STAGE_6_TRIAD_DELIB.md`

### Stage 7 — Integration & Certification Baseline (`UF-REM-S7`, F-04, F-06) [Depends on: `UF-REM-S6`]
- **UF-REM-S7-T1:** Replace in-memory idempotency dict in `IntegrationOrchestrator` with SQLite durable store + crash-restart test
- **UF-REM-S7-T2:** Run cross-pillar integration & `ADVERSARIAL_TEST_MATRIX.md` verification across all 9 pillars + root
- **UF-REM-S7-T3:** Update `UNIFORGE_SYSTEM_CERTIFICATION.md` against current HEAD and emit `FINAL_INDEPENDENT_ASSURANCE_REPORT.md`

### Stage 8 — P12 Real APK Visual Validation (`UF-REM-S8`, F-02) [Depends on: `UF-REM-S7`]
- **UF-REM-S8-T1:** Audit `src/uniforge/ui_designer/autonomous/visual_feedback.py` and isolate synthetic preview to explicit test mode
- **UF-REM-S8-T2:** Implement Gradle APK build -> `adb` device/emulator install -> real `screencap` -> P11 visual defect loop
- **UF-REM-S8-T3:** Run live device/emulator visual QA verification and emit `P12_REAL_APK_CERTIFICATION.md`
