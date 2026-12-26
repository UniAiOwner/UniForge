# P8.2 UniMed Build Evidence

- **Application ID / Package:** `com.uniforge.unimed` (`UniMed`)
- **Workspace:** `/tmp/p8_2_pilots/unimed`
- **P4 Compiler Defect Discovered & Fixed:** Initial Kotlin compilation failed in `BatchExpiryScreen.kt`, `DispenseCartScreen.kt`, `PurchaseBillScreen.kt` (`Unresolved reference 'stateHolder'` at confirm dialog). Root cause in `src/uniforge/ui_designer/android/screen_generator.py:38` fixed (`onEvent(event)` instead of `stateHolder.onEvent(event)`), with regression test added in `tests/ui_designer/test_p8_2_compiler_to_apk.py`.
- **Rebuild Command:** `./gradlew :app:assembleDebug --no-daemon`
- **Status / Exit Code / Duration:** **`BUILD_PASS`** (`exit=0`, `19.18s`)
- **APK Path:** `/tmp/p8_2_pilots/unimed/app/build/outputs/apk/debug/app-debug.apk`
- **APK Size / ZIP Check:** `9,141,625` bytes (`zip_ok=True`)
- **APK SHA-256:** `38eee9b020021cb782e0d35a52faf846b5e02df928a209f566ea2124fe8852a2`
- **Permission & Risk Note:** `android.permission.CAMERA` and `FLAG_SECURE` are preserved as specified; CameraX + permission rationale UX remain deferred to P8.4 (`P7-F06`).
