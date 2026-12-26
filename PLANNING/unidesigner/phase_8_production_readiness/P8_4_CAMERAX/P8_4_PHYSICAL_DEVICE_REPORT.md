# P8.4 Physical Device Verification Report

**Target Device:** realme RMX3998 (`XGQ8JFZXEITGJ7IB`, Android 16 / API 36)
**Package:** `com.uniforge.unimed`
**APK SHA-256:** `4a78e641b1e0316e` (prefix from `AndroidBuildGate` for `/tmp/p8_4_unimed_build/app/build/outputs/apk/debug/app-debug.apk`)

## Executed Checks & Observed Results
1. **Gradle Build (`:app:assembleDebug`):** `BUILD_PASS` with Gradle Wrapper `8.14.5`, AGP `8.7.2`, Kotlin `2.0.21`, SDK `35`.
2. **APK Permission Audit (`aapt dump permissions`):** `android.permission.CAMERA` declared; no storage or location permissions added.
3. **Install & Launch (`MainActivity`):** Installed cleanly via `adb install -r`; rendered `Dispense Cart` with `Scan GS1 Barcode` button. `android.permission.CAMERA: granted=false` before user action.
4. **Rationale Card:** Tapping `Scan GS1 Barcode` rendered `GS1 DataMatrix Scanner`, local-processing privacy copy, `Continue to Camera`, and `Cancel` without triggering the OS dialog prematurely.
5. **Denial (`DENIED_CAN_ASK_AGAIN`):** Tapping `Continue to Camera` -> OS dialog -> `Don't allow` rendered `Grant Camera Access` and `Use Manual Entry`.
6. **Grant & Live CameraX Preview:** Tapping `Grant Camera Access` -> `While using the app` -> `granted=true`; `dumpsys media.camera` showed `CONNECT device 0 client for package com.uniforge.unimed (PID 20427)` and active `BufferQueueProducer` frames.
7. **Background Disconnect:** `KEYCODE_HOME` triggered `DISCONNECT device 0 client for package com.uniforge.unimed (PID 20427)`; `Active Camera Clients:` cleared.
8. **Not Tested on Device:** Permanent denial (`DENIED_PERMANENTLY`) -> Settings deep-link roundtrip, and live physical barcode scan of a printed GS1 DataMatrix label.
