# P6 Known Limitations

1. **UniGov Approval Workflow Endpoint:** `unigov.auditor` and `unigov.sentinel` expose live sync and file-invariant checks, but no standalone HTTP/API approval-queue mutation endpoint. `UniGovAdapter` therefore enforces fail-closed approval gates using explicit governance decision context (`PENDING`/`REJECTED` blocks; never auto-approves).
2. **UniExec Live Bubblewrap (`bwrap`):** Adapter uses `CompatUniExecEngine` contract and policy checks without falling back to raw subprocesses; full live `bwrap` cgroup execution depends on host namespace privileges.
3. **Android Build & Device Runtime (`P4`/`P5`):** Local host lacks `gradle`, `kotlinc`, and connected ADB devices (`devices: []`), so live Android compilation and runtime screenshots remain `UNVERIFIED`.
4. **UniMed `CAMERA` Permission Risk:** Retained from P4/P5 — `AndroidManifest.xml` declares `CAMERA` without CameraX/rationale UI wired into generated screens.
5. **Pre-Existing Root Test Failure:** `tests/test_phase2_integration.py` (2 tests) fails on baseline due to pre-existing `src/uniforge/task_engine.py:458` `get_engine()` argument mismatch (untouched by UniUiDesigner).
