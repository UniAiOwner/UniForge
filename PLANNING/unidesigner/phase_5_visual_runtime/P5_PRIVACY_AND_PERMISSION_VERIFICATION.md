# P5 Privacy & Permission Verification (`WS-12`)

**Module:** `src/uniforge/ui_designer/android/runtime/privacy.py` (`PrivacyAndPermissionVerifier`)  
- **UniMed `FLAG_SECURE`:** Static `PASS` (present in `MainActivity.kt`); runtime screenshot-blocking remains `UNVERIFIED` without device.
- **UniMed `CAMERA` Least-Privilege Scrutiny:** `WARN` — `AndroidManifest.xml` declares `android.permission.CAMERA` (because L11 is applicable for GS1 DataMatrix scanning), while P4 generated screens do not yet wire `CameraX` or `shouldShowRequestPermissionRationale`. Recommendation: gate or defer `CAMERA` permission until scanner UI is implemented.
