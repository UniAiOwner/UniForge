# P8.4 REC — Permission Revocation Recovery

**Device:** realme RMX3998 (`XGQ8JFZXEITGJ7IB`)
**Status:** `PASS` (Verified via Android Settings UI on RMX3998)

## Observed Flow
1. Starting from `android.permission.CAMERA: granted=true`, opened UniMed App Info -> **Permissions** -> **Camera** -> tapped **Don't allow**.
2. `dumpsys package com.uniforge.unimed` confirmed `android.permission.CAMERA: granted=false`.
3. Returned to `UniMed` (`KEYCODE_BACK` x3); `dumpsys media.camera` confirmed `DISCONNECT device 0 client for package com.uniforge.unimed (PID 31494)` with `Active Camera Clients:` cleared (`evidence/p84_revoked.xml`).
4. Manual entry (`Input`, `Continue`) remained available and functional without camera access.
5. Tapping **Scan GS1 Barcode** post-revocation cleanly displayed the pre-permission rationale card (`"GS1 DataMatrix Scanner"`, `"Continue to Camera"`, `"Cancel"`) without crashing or bypassing permission.
