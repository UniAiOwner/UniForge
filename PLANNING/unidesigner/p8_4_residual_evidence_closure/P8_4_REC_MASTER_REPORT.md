# P8.4 Residual Evidence Closure — Master Report

**Mission ID:** UD-P8.4-REC-01
**Target:** UniForge / UniUiDesigner / UniMed (`com.uniforge.unimed`)
**Device:** realme RMX3998 (`XGQ8JFZXEITGJ7IB`, Android 16 / API 36)
**Verdict:** `P8_4_CONDITIONAL_PASS`

## Summary of Execution
1. **Work Package A (GS1 Symbology & Date Policy):** Hardened `Gs1DataMatrixParser.kt` in `camera_generator.py` to reject `]C1` (GS1-128) and other non-`d2` AIM identifiers, enforce regulated healthcare AI `17` calendar/leap-year/no-`00`-day validation (Jan 2025 policy), add explicit `errorCode` values, and verify all 24 parser + 7 FSM cases (`31/31 PASS`) directly on compiled Kotlin bytecode.
2. **Work Package B (Physical GS1 DataMatrix Scan):** ML Kit `FORMAT_DATA_MATRIX`, CameraX `STRATEGY_KEEP_ONLY_LATEST`, `imageProxy.close()`, and live Camera 0 preview are verified, but a live physical scan of a printed medicine strip was NOT executed (no printed medicine DataMatrix strip available in automated session) -> explicitly marked **`UNVERIFIED`**.
3. **Work Package C (Permission Settings Roundtrip & Revocation):** Verified `android.settings.APPLICATION_DETAILS_SETTINGS` -> `Permissions` -> `Camera` toggle -> `Don't allow` revocation in Settings UI (`granted=false`), clean Camera 0 `DISCONNECT`, manual-entry fallback, and post-revoke rationale/re-request flow on `RMX3998`. `DENIED_PERMANENTLY` 2-denial OS dialog trigger remains `UNVERIFIED` on-device (2nd tap hit `Allow` in automated coordinates) though verified in compiled Kotlin FSM (`25e_perm_denied`).
4. **Work Package D & E (Lifecycle, Security & Cross-App Isolation):** Verified `FLAG_SECURE`, no cloud upload/storage, `UniMed`-only CameraX isolation (`UniRetail` & `UniForge` excluded, casing & substring collisions tested).
5. **Work Package F & G (Builds, Regression & 14-Layer Audit):** Built all 3 APKs with full 64-char SHA-256 hashes, launched all 3 cold on `RMX3998`, passed `106/106` Python tests, `ruff`, `uniforge doctor` (`17/17`), and `L11`/`L12` `PASS` in 14-layer audit.
6. **Repository Protections:** Zero commits, zero pushes, protected SHA-256 hashes unchanged.
