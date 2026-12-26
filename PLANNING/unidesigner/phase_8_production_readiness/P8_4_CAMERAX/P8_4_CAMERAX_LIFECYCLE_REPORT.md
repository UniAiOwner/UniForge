# P8.4 CameraX Lifecycle & Preview Report

**Phase:** P8.4 — UniMed CameraX & Permission Rationale UX
**Status:** PASS (Compiled + Verified on RMX3998)

## 1. Dependencies & Manifest (`os_shell.py`)
- Added `<uses-feature android:name="android.hardware.camera" android:required="false" />` to `AndroidManifest.xml` when `android.permission.CAMERA` is present.
- Added cached Gradle dependencies when `CAMERA` is declared:
  - `androidx.camera:camera-core:1.4.1`
  - `androidx.camera:camera-camera2:1.4.1`
  - `androidx.camera:camera-lifecycle:1.4.1`
  - `androidx.camera:camera-view:1.4.1`
  - `com.google.mlkit:barcode-scanning:17.3.0`

## 2. Lifecycle & Resource Management (`CameraScannerPane.kt`)
- Uses `ProcessCameraProvider.getInstance(context)` bound to `LocalLifecycleOwner.current`.
- Preview rendered inside `AndroidView` hosting `PreviewView` (`Rect(96, 1486 - 984, 2206)` observed in accessibility/UI dumper).
- `ImageAnalysis.Builder().setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)` processes frames on a single-thread executor and closes `imageProxy.close()` in `addOnCompleteListener`.
- `DisposableEffect(lifecycleOwner)` calls `cameraProviderFuture.get().unbindAll()` and `cameraExecutor.shutdown()` on disposal.

## 3. Physical Device Lifecycle Proof (`RMX3998`)
- On grant: `dumpsys media.camera` recorded `CONNECT device 0 client for package com.uniforge.unimed (PID 20427)` and `BufferQueueProducer` active frames (`~16.5-18.1 fps`).
- On `KEYCODE_HOME`: `dumpsys media.camera` recorded `DISCONNECT device 0 client for package com.uniforge.unimed (PID 20427)` with `Active Camera Clients:` cleared.
