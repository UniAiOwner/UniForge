# P8.4.0 Repository Discovery

- **UniMed Canonical Spec:** `tests/ui_designer/test_android_security_and_pilots.py:54` (`"Pharmacy ERP with medicine batch inventory, FEFO expiry alerts and GS1 DataMatrix scanner"`), `LayerId.L11` applicable, `FLAG_SECURE=true`.
- **Current Compiler Behavior:**
  - `android/compiler.py:143`: Emits `android.permission.CAMERA` when `LayerId.L11 in applicable_layers`.
  - `android/os_shell.py:109`: Emits `app/build.gradle.kts` without CameraX or ML Kit dependencies.
  - `android/runtime/privacy.py:52-85` & `verification/layer_audit.py:661-676`: Surface `WARN` when `CAMERA` is declared without `CameraX` / `shouldShowRequestPermissionRationale` hooks.
- **Cached Dependencies Verified on Host (`~/.gradle/caches/modules-2/files-2.1/`):**
  - `androidx.camera:camera-{core,camera2,lifecycle,view}:1.4.1`
  - `com.google.mlkit:barcode-scanning:17.3.0`
