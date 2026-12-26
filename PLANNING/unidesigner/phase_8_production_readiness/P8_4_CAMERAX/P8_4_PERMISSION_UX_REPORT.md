# P8.4 Permission UX & State Machine Report

**Phase:** P8.4 — UniMed CameraX & Permission Rationale UX
**Status:** PASS (Verified in generated Kotlin + RMX3998 physical device)

## 1. 8-State Permission FSM (`CameraPermissionState.kt`)
- States implemented: `NOT_REQUESTED`, `RATIONALE_REQUIRED`, `REQUESTING`, `GRANTED`, `DENIED_CAN_ASK_AGAIN`, `DENIED_PERMANENTLY`, `REVOKED`, `UNAVAILABLE`.
- Hardware capability guard: checks `PackageManager.FEATURE_CAMERA_ANY`; routes to `UNAVAILABLE` if absent.
- Launch invariant: `CAMERA` permission is NOT requested at app startup. Only initiated when user taps `"Scan GS1 Barcode"` on `DispenseCartScreen`.

## 2. Physical Device Verification (`RMX3998`, Android 16 / API 36)
1. **Fresh install (`granted=false`):** Launch `com.uniforge.unimed/.MainActivity` -> `dumpsys package com.uniforge.unimed` confirmed `android.permission.CAMERA: granted=false`.
2. **Pre-permission Rationale Card:** Tapped `"Scan GS1 Barcode"` (`[48,1147][547,1291]`). UI hierarchy rendered `"GS1 DataMatrix Scanner"`, `"UniMed uses your rear camera only when you scan medicine GS1 DataMatrix barcodes. Frames stay local and are never uploaded."`, `"Continue to Camera"` (`[96,1691][619,1835]`), and `"Cancel"` (`[96,1871][372,2015]`).
3. **First Denial (`DENIED_CAN_ASK_AGAIN`):** Tapped `"Continue to Camera"` -> OS dialog `"Allow UniMed to take pictures and record video?"` -> tapped `"Don't allow"` -> UI transitioned cleanly to `"Camera permission is required for barcode scanning. You can continue using manual entry or grant camera access."` with `"Grant Camera Access"` and `"Use Manual Entry"` buttons.
4. **Grant Flow (`GRANTED`):** Tapped `"Grant Camera Access"` -> tapped `"While using the app"` -> `dumpsys package` confirmed `android.permission.CAMERA: granted=true`.
5. **Foreground Re-check:** `Lifecycle.Event.ON_RESUME` observer wired to `fsm.onForegroundRecheck(...)` for `REVOKED` / App Settings recovery.
