# P5 Acceptance Criteria Matrix (`P5-AC-01` – `P5-AC-42`)

- **PASS (Infrastructure, Unit, Integration, Visual Diff, Privacy Scrutiny, Security, Compatibility, Lint, DAG):** `P5-AC-01`–`P5-AC-13`, `P5-AC-20`, `P5-AC-25`, `P5-AC-27`–`P5-AC-30`, `P5-AC-34`–`P5-AC-42` (`tests/ui_designer/test_p5_*.py`, `ruff`, `check_dependency_dag()`).
- **UNVERIFIED (Live Device / Gradle Compilation Absent on Host):** `P5-AC-14`–`P5-AC-19` (live device navigation/states/adaptive/IME/runtime semantics/touch-bounds), `P5-AC-21`–`P5-AC-24` (live Activity recreation/process-death/Macrobenchmark), `P5-AC-26` (live `FLAG_SECURE` screenshot block), `P5-AC-31`–`P5-AC-33` (live APK execution for `UniRetail`, `UniMed`, `UniForge` — local pipeline executed cleanly reporting `BUILD_BLOCKED_TOOLING` + `UNVERIFIED`).
