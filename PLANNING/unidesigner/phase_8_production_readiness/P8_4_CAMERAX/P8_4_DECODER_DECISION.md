# P8.4.0 Decoder Selection Decision

- **Selected Decoder:** `com.google.mlkit:barcode-scanning:17.3.0` (`Barcode.FORMAT_DATA_MATRIX`, offline bundled/on-device, no cloud upload) paired with our deterministic Kotlin `Gs1DataMatrixParser`.
- **Rationale:** Already cached on host (`17.3.0`), integrates directly with CameraX `ImageAnalysis` (`InputImage.fromMediaImage`), supports ECC 200 DataMatrix, and preserves raw payload bytes for strict GS1 AI parsing.
- **Separation:** `ML Kit Barcode` (raw symbology decode) -> `Gs1DataMatrixParser` (AI boundaries, check-digit, GS separator) -> `UniMed UI` (user confirmation).
