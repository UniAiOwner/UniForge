# P8.4 REC — Physical Printed GS1 DataMatrix Scan

**Status:** `UNVERIFIED`
**Target Device:** realme RMX3998 (`XGQ8JFZXEITGJ7IB`, Android 16 / API 36)

## 1. Verified Components
- ML Kit `com.google.mlkit:barcode-scanning:17.3.0` (`Barcode.FORMAT_DATA_MATRIX`) bundled in `/tmp/p8_4_rec_unimed/app/build/outputs/apk/debug/app-debug.apk`.
- Live rear Camera (`Camera ID: 0`) `CONNECT` and `BufferQueueProducer` frames verified on `RMX3998`.
- `Gs1DataMatrixParser` verified on 24 compiled Kotlin bytecode test vectors.

## 2. Unverified Physical Step
- No physical printed pharmaceutical GS1 DataMatrix strip/box was presented in front of the RMX3998 rear camera during this automated ADB session.
- Per audit rules, no synthetic/QR substitute or fabricated scan output is claimed.

## 3. Exact Manual Procedure to Close
1. Launch `UniMed` (`com.uniforge.unimed/.MainActivity`), tap **Scan GS1 Barcode**, grant Camera permission.
2. Point rear camera at a genuine printed GS1 DataMatrix medicine strip (record printed GTIN, Batch, Expiry, Serial beforehand).
3. Verify decoded `query` field matches printed GTIN/payload and confirm no inventory/billing record is mutated.
