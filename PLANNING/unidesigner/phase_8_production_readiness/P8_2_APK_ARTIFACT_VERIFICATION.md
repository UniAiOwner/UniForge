# P8.2 APK Artifact Verification (`aapt dump badging` & ZIP Integrity)

All three APKs were inspected directly using `/home/uniai/Android/Sdk/build-tools/35.0.0/aapt dump badging` and Python `zipfile.ZipFile.testzip()`:

| Pilot | Package | `sdkVersion` / `targetSdk` | Permissions (`aapt`) | ZIP Integrity |
| :--- | :--- | :---: | :--- | :---: |
| **UniRetail** | `com.uniforge.uniretail` | `26` / `35` | `android.permission.CAMERA`, `DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION` | **PASS (`zip_ok=True`)** |
| **UniMed** | `com.uniforge.unimed` | `26` / `35` | `android.permission.CAMERA`, `DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION` | **PASS (`zip_ok=True`)** |
| **UniForge** | `com.uniforge.uniforge` | `26` / `35` | `DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION` | **PASS (`zip_ok=True`)** |
