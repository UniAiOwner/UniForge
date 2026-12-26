# P8.4 Master Architecture: UniMed CameraX & Permission Rationale UX

- **Gate:** `P8_4_0_ARCHITECTURE_FREEZE_PASS`
- **Target Package:** `com.uniforge.unimed` (`UniMed`)
- **Preserved Security:** `FLAG_SECURE` remains active on `MainActivity`; all frame processing is 100% local (zero cloud upload, zero frame persistence).
- **Manifest Hardware Declaration:** `<uses-feature android:name="android.hardware.camera" android:required="false" />` alongside `<uses-permission android:name="android.permission.CAMERA" />` so UniMed supports manual barcode/batch entry on devices without a camera or when permission is denied.

## Architecture Components (Generated for L11-Enabled Apps)
1. **Permission State Machine (`camera/CameraPermissionState.kt`):** Pure Kotlin 8-state FSM (`NOT_REQUESTED`, `RATIONALE_REQUIRED`, `REQUESTING`, `GRANTED`, `DENIED_CAN_ASK_AGAIN`, `DENIED_PERMANENTLY`, `REVOKED`, `UNAVAILABLE`) with lifecycle-aware foreground re-check.
2. **Deterministic GS1 DataMatrix Parser (`camera/Gs1DataMatrixParser.kt`):** Pure Kotlin parser supporting FNC1/GS1 prefixes (`]d2`), fixed-length AIs (`01` GTIN-14 with Mod-10 check-digit verification, `17` Expiry YYMMDD), variable-length AIs (`10` Batch/Lot, `21` Serial) with GS (`\u001D`) delimiter handling, raw payload preservation, and fail-safe error reporting.
3. **CameraX Lifecycle & Analyzer (`camera/CameraScannerPane.kt`):** `ProcessCameraProvider` + `Preview` + `PreviewView` + `ImageAnalysis` (`STRATEGY_KEEP_ONLY_LATEST`, dedicated single-thread executor, guaranteed `imageProxy.close()`, `CameraSelector.DEFAULT_BACK_CAMERA`, `DisposableEffect` unbind on exit) + ML Kit `BarcodeScanner` (`FORMAT_DATA_MATRIX`).
4. **Scanner UI & MVI Integration (`screens/ScannerSheet.kt` + `ScreenGenerator`):** Triggered only on explicit user action ("Scan GS1 Barcode"); never auto-requests camera on app startup; preserves `P7-F06` closure and clears `privacy.py` / `layer_audit.py` L11/L12 checks.
