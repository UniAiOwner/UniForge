# P8.4 Security, Privacy & Adversarial Report

**Phase:** P8.4 — UniMed CameraX & Permission Rationale UX
**Status:** PASS

## 1. Privacy & Least-Privilege Closure (`P7-F06`)
- `PrivacyAndPermissionVerifier().inspect(...)` on generated `UniMed`:
  - `flag_secure_policy`: `PASS` (`FLAG_SECURE` preserved in `MainActivity.kt`)
  - `camera_least_privilege`: `PASS` (Manifest `android.permission.CAMERA` paired with CameraX + rationale UI)
- `UniRetail` and `UniForge` boundary check (`test_uniretail_and_uniforge_exclude_camerax_boundary`): neither emits `CameraScannerPane.kt`, `Gs1DataMatrixParser.kt`, or CameraX dependencies.

## 2. Adversarial & Input Bounds
- `Gs1DataMatrixParser` enforces `MAX_PAYLOAD_LENGTH = 512`, rejects blank payloads, rejects non-DataMatrix symbologies, validates GTIN-14 Mod-10 check digits, validates YYMMDD ranges, and rejects duplicate AI `01`.
- No cloud OCR, no remote image upload, no storage permission (`WRITE_EXTERNAL_STORAGE` / `READ_MEDIA_IMAGES`) requested.

## 3. Protected Files Integrity
All three protected files remain untouched with identical SHA-256 hashes:
- `packages/unigov/src/unigov/cli.py`: `ff8175e2cba9987acf5a1bf42591a678fbff3afaea53532587d32374f288df93`
- `packages/unigov/src/unigov/sentinel.py`: `ea49993731a74a28441c4641c3c7d535cae706c52c15cf695f7cca0d8692a6ad`
- `PLANNING/unidesigner/release_checkpoint/P0_P5_COMMIT_CERTIFICATION.md`: `ee78fefeced6548cda6b813ba2d0da8eb2289bad29e8396a81b9609baed91e3e`
