# P8.4 GS1 DataMatrix Decoding & Parsing Report

**Phase:** P8.4 — UniMed CameraX & Permission Rationale UX
**Status:** PARTIAL / STATICALLY VERIFIED (Live physical GS1 label scan not performed)

## 1. Capability Separation (Mandatory)
1. **Camera Preview:** Verified live on `RMX3998` (`Camera ID: 0`, `BufferQueueProducer`).
2. **Barcode Decoding:** ML Kit `BarcodeScanning.getClient(...)` configured for `Barcode.FORMAT_DATA_MATRIX` (offline on-device, zero cloud upload). Compiled cleanly in `:app:assembleDebug`.
3. **Deterministic GS1 Parsing (`Gs1DataMatrixParser.kt`):**
   - Strips symbology identifiers `]d2` and `]C1`.
   - Enforces `MAX_PAYLOAD_LENGTH = 512`, rejects blank inputs and non-DataMatrix symbologies.
   - Parses AI `01` (GTIN-14 with Mod-10 check-digit verification), AI `17` (YYMMDD expiry validation), AI `10` (variable-length batch/lot terminated by `\u001D`), and AI `21` (variable-length serial terminated by `\u001D`).
   - Rejects duplicate AI `01` and truncated Application Identifiers.
4. **Business / Medicine Lookup:** Explicitly NOT implemented in P8.4; confirmed scan populates the screen `query` field only.

## 2. Verification Boundary
- Parser logic and error/safety contracts are verified via generated Kotlin compilation and `tests/ui_designer/test_p8_4_camerax_and_gs1.py`.
- Live physical camera capture of a printed GS1 DataMatrix medicine strip was NOT executed in this automated ADB session.
