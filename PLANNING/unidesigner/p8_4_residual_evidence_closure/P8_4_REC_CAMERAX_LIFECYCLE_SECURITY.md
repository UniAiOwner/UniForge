# P8.4 REC — CameraX Lifecycle & Security

**Status:** `PASS`

## Lifecycle & Resource Cleanup
- CameraX binds only when `CameraPermissionStatus.GRANTED` is active.
- `ProcessCameraProvider.bindToLifecycle(lifecycleOwner, CameraSelector.DEFAULT_BACK_CAMERA, preview, analysis)`.
- `ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST` + `imageProxy.close()` in `addOnCompleteListener`.
- `DisposableEffect(lifecycleOwner)` calls `unbindAll()` and `cameraExecutor.shutdown()`.
- Verified live on `RMX3998`: `CONNECT device 0 client for package com.uniforge.unimed` -> `DISCONNECT` on `KEYCODE_HOME` and Settings revocation.

## Security & Privacy
- `FLAG_SECURE` intact in `MainActivity.kt`.
- `<uses-feature android:name="android.hardware.camera" android:required="false" />`.
- Zero cloud OCR, zero image persistence, zero storage/location permissions.
- `PrivacyAndPermissionVerifier().inspect(...)`: `flag_secure_policy=PASS`, `camera_least_privilege=PASS`.
