# P8.4 REC — Final Certification

**Verdict:** `P8_4_CONDITIONAL_PASS`
**Mission ID:** UD-P8.4-REC-01
**Target:** UniForge / UniUiDesigner / UniMed (`com.uniforge.unimed`)
**Device:** realme RMX3998 (`XGQ8JFZXEITGJ7IB`, Android 16 / API 36)

## Certification Gate Table
| Gate | Outcome |
| :--- | :--- |
| Repository integrity & protected hashes | **Verified (Unchanged)** |
| GS1 DataMatrix symbology (`]d2` accepted, `]C1` rejected) | **Verified** |
| GTIN Mod-10 + AI 17 healthcare date policy (no `00` day, leap-year) | **Verified (31/31 Kotlin bytecode tests)** |
| Physical printed GS1 DataMatrix scan | **`UNVERIFIED`** (no physical medicine strip available) |
| Permanent permission denial & Settings roundtrip | **`UNVERIFIED` on-device** (verified in Kotlin FSM; Settings UI & revocation verified on-device) |
| Permission revocation recovery | **Verified on `RMX3998`** |
| CameraX lifecycle, cleanup & `FLAG_SECURE` | **Verified on `RMX3998`** |
| Cross-app isolation (`UniMed`-only) | **Verified** |
| All 3 APK builds + full 64-char SHA-256 | **Passed (3/3)** |
| Automated regression (`pytest`, `ruff`, `uniforge doctor`) | **Passed (`106/106`, `ruff` clean, `17/17` doctor)** |
| 14-layer audit (`L11`, `L12`) | **Passed (static)** |
| Git commit / push | **Not performed** |

## Answers to Mandatory Certification Questions
1. **Defective:** `Gs1DataMatrixParser.kt` stripped `]C1` (GS1-128) alongside `]d2`, accepted day `00` and invalid calendar dates like `250229` in AI `17`, and lacked structured `errorCode` values.
2. **Corrected:** Rejected `]C1` and non-`d2` AIM identifiers, implemented strict Jan 2025 healthcare AI `17` calendar/leap-year/no-`00`-day validation, added explicit `errorCode` fields, and tightened `compiler.py` project matching (`strip().lower() == "unimed"`).
3. **Files Changed:** `src/uniforge/ui_designer/android/camera_generator.py`, `src/uniforge/ui_designer/android/compiler.py`, `tests/ui_designer/test_p8_4_camerax_and_gs1.py`.
4. **Tests Added:** 31 real compiled Kotlin bytecode assertions (`Gs1Driver.java` covering 24 GS1 + 7 FSM cases) + `test_cross_app_isolation_matrix` & `test_gs1_parser_contract_and_healthcare_date_policy`.
5. **Passed/Failed:** `31/31` Kotlin bytecode tests passed; `106/106` Python tests passed; `ruff` passed; `17/17` `uniforge doctor` passed; `0` failures.
6. **Physical Tests Performed:** `UniMed`/`UniRetail`/`UniForge` cold launches on `RMX3998`, CameraX attach/disconnect, Settings UI navigation, and Settings permission revocation recovery.
7. **Unverified:** Live printed GS1 DataMatrix label scan (`REC-R01`), interactive 2-denial `DENIED_PERMANENTLY` Settings deep-link roundtrip (`REC-R02`), TalkBack/Macrobenchmark (`REC-R03`).
8. **Residual Risks:** `REC-R01` (P0 physical scan), `REC-R02` (P1 Settings deep-link), `REC-R03` (P2 TalkBack/Perf).
9. **Is `P7-F06` closed?** Yes, narrowly closed (`UniMed` `CAMERA` paired with CameraX + rationale + revocation recovery).
10. **Eligible for full `P8_4_PASS`?** Not yet — `REC-R01` and `REC-R02` physical proofs are required first.
11. **Final Verdict:** **`P8_4_CONDITIONAL_PASS`**.
12. **Smallest Next Logical Milestone:** Scan a real printed medicine GS1 DataMatrix label + complete the 2-denial Settings deep-link tap on `RMX3998` to upgrade `P8.4` to `P8_4_PASS` before any release commit or `P8.5`.
