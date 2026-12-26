# P8.4 Final Certification — UniMed CameraX & Permission Rationale UX

**Verdict:** `P8_4_CONDITIONAL_PASS`
**Repository:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge`
**Target Device:** realme RMX3998 (`XGQ8JFZXEITGJ7IB`, Android 16 / API 36)
**Git State:** No commits, no staging, no pushes performed (per P8.4 authorization boundary).

## 1. Summary of Closed Gaps
- **Closed `P7-F06` (`UniMed` `CAMERA` least-privilege gap):** Added `CameraGenerator` (`CameraPermissionState.kt`, `Gs1DataMatrixParser.kt`, `CameraScannerPane.kt`), wired into `compiler.py`, `os_shell.py`, and `screen_generator.py` strictly for `UniMed`.
- **Real Gradle APK Build:** `:app:assembleDebug` passed with CameraX `1.4.1` and ML Kit `barcode-scanning:17.3.0`.
- **Physical Device Verification (`RMX3998`):** Verified deferred permission request, pre-permission rationale UX, single denial (`DENIED_CAN_ASK_AGAIN`), permission grant (`GRANTED`), live Camera 0 attach/preview, and clean Camera 0 disconnect on backgrounding.
- **Regression & Lint:** `95/95` UI Designer tests, `105/105` combined compatibility tests, `ruff check` passed, `uniforge doctor` 17/17 passed, protected files unchanged.

## 2. Honest Conditional Limitations (Why `P8_4_CONDITIONAL_PASS`)
1. **Live Physical GS1 Label Scan:** ML Kit DataMatrix decoding and `Gs1DataMatrixParser` compiled and are statically verified, but no physical printed GS1 DataMatrix medicine label was scanned in front of the RMX3998 camera during automated ADB testing.
2. **Permanent Denial & Settings Deep-Link:** `DENIED_PERMANENTLY` and `REVOKED` recovery UI paths compiled and are covered by contract tests, but were not interactively exercised via Android Settings on RMX3998 (`adb pm revoke` is blocked for `uid=2000` on Android 16).
3. **Business Lookup:** Medicine/batch inventory lookup from decoded GS1 fields remains out of P8.4 scope; scanner populates the screen query field only.
