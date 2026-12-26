# P8.4 REC — GS1 Symbology & Parser Hardening

**Source:** [camera_generator.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/src/uniforge/ui_designer/android/camera_generator.py) (`Gs1DataMatrixParser.kt`)

## 1. Symbology Contract
- **Supported Symbology:** GS1 DataMatrix (`isDataMatrixSymbology = true`, `Barcode.FORMAT_DATA_MATRIX`).
- **AIM Identifiers:**
  - `]d2`: Accepted and stripped (canonical GS1 DataMatrix AIM identifier).
  - `]C1`: Explicitly **rejected** with `UNSUPPORTED_GS1_128_IDENTIFIER` (GS1-128 is outside DataMatrix-only scope).
  - Any other `]..` AIM prefix: Explicitly **rejected** with `UNSUPPORTED_AIM_IDENTIFIER`.
  - Raw GS1 element strings without AIM prefix (e.g. starting directly with AI `01`): Accepted when `isDataMatrixSymbology = true`.

## 2. Regulated Healthcare AI 17 Date Policy
- **Two-digit year rule:** `year = 2000 + yy` (supported range `2000..2099`).
- **Day `00` prohibition:** Rejected with `HEALTHCARE_DAY_00_PROHIBITED` per GS1 Healthcare regulation effective 1 Jan 2025.
- **Calendar & Leap-Year Validation:** Exact Gregorian month lengths + leap-year check `(year % 4 == 0 && year % 100 != 0) || (year % 400 == 0)` via `validateHealthcareExpiryYymmdd()`. Impossible dates (e.g. `250229`, `260431`, `261301`) fail closed with `INVALID_EXPIRY_DATE`.

## 3. Application Identifiers & Bounds
- `01` (GTIN-14): Mandatory; 14 digits + Mod-10 check digit (`MISSING_GTIN`, `INCOMPLETE_GTIN_14`, `INVALID_GTIN_CHECK_DIGIT`).
- `17` (Expiry): Optional; 6 digits `YYMMDD`.
- `10` (Batch/Lot) & `21` (Serial): Optional variable-length (1..20 chars), delimited by `\u001D`.
- Global bounds: `MAX_PAYLOAD_LENGTH = 512`, blank rejection, duplicate AI rejection (`DUPLICATE_AI`), unknown AI rejection (`UNKNOWN_AI`).
