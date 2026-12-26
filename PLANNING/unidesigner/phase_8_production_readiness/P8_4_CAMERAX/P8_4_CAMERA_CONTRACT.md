# P8.4.0 Camera Use-Case & Contract

- **Trigger:** User taps `"Scan GS1 Barcode"` on `UniMed` screens (never auto-triggered on launch).
- **Camera Hardware:** Rear camera (`DEFAULT_BACK_CAMERA`), `android.hardware.camera` declared `required="false"` to preserve manual entry fallback.
- **Session Scope:** Preview + ImageAnalysis only (no `ImageCapture`, no `VideoCapture`, no disk persistence of frames).
- **Business Boundary:** Decoded GTIN/batch/expiry/serial is returned as a structured `Gs1ScanResult` for user review; no inventory or billing mutation occurs automatically.
