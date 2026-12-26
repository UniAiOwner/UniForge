# RMX3998 Performance & Memory Baseline (Part 21)

- **Device:** `RMX3998` (Android 16)
- **Build Type:** `:app:installDebug` (unminified debug build, no R8 / Baseline Profile)
- **Instrumented Contract Tests (`PerformanceAndJankContractTest.kt`):**
  - `switchingChartRangesTriggersBoundedRecompositions`: **PASS** (`recomposition delta <= 3`)
  - `compactTightDensitySurvivesFullTabSweepWithoutCrash`: **PASS** (`density = 1.5f`, `fontScale = 1.15f`)
  - Full `connectedDebugAndroidTest`: **77/77 passed (`0` skipped, `0` failed)**

## Live Hardware Telemetry (`dumpsys gfxinfo` + `dumpsys meminfo`)

| Metric | Observed Value | Notes |
| :--- | :---: | :--- |
| Cold Launch (`MainActivity`) | `3564 ms` | Debug APK cold start |
| Warm Deep Link (`unidesign://showcase/system`) | `435 ms` | Verified intent routing |
| Warm Deep Link (`unidesign://showcase/overview`) | `880 ms` | Verified intent routing |
| Total Frames Rendered | `290` | Scroll swipe + deep link sweep |
| Janky Frames | `44 (15.17%)` | Debug Compose + warm deep link transitions |
| GPU Percentiles (`50 / 90 / 95 / 99`) | `7ms / 7ms / 7ms / 10ms` | GPU draw passes comfortably within `16.6ms` budget |
| CPU Percentiles (`50 / 90 / 95 / 99`) | `22ms / 53ms / 73ms / 400ms` | Release R8 + Baseline Profile tracked as next release-mode hardening step |
| Memory (`TOTAL PSS` / `RSS` / `SWAP`) | `112,692 KB` (`~110.1 MB`) / `278,044 KB` / `8 KB` | Clean footprint across all 5 destinations |
