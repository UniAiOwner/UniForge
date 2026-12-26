# P8.4 REC — GS1 & Permission FSM Kotlin Bytecode Test Matrix

Executed directly against compiled Kotlin `.class` files in `/tmp/p8_4_rec_unimed/app/build/tmp/kotlin-classes/debug` via `/tmp/p8_4_kt_driver/Gs1Driver.java`: **31 passed, 0 failed**.

| Case ID | Scenario | Expected Outcome | Result |
| :--- | :--- | :--- | :--- |
| `01_valid_d2` | `]d2` + GTIN + AI 17 + AI 10 + GS + AI 21 | `isValid=true`, all fields parsed | PASS |
| `02_reject_C1` | `]C1` GS1-128 prefix | `UNSUPPORTED_GS1_128_IDENTIFIER` | PASS |
| `03_reject_other_AIM` | `]Q3` AIM prefix | `UNSUPPORTED_AIM_IDENTIFIER` | PASS |
| `04_reject_non_datamatrix` | `isDataMatrixSymbology=false` | `UNSUPPORTED_SYMBOLOGY` | PASS |
| `05_invalid_gtin_nondigit` | Non-digit in AI 01 | `INVALID_GTIN_CHECK_DIGIT` | PASS |
| `06_invalid_mod10` | Wrong Mod-10 check digit | `INVALID_GTIN_CHECK_DIGIT` | PASS |
| `07_duplicate_ai01` | Two AI 01 elements | `DUPLICATE_AI` | PASS |
| `08_missing_ai01` | AI 17 + AI 10 without AI 01 | `MISSING_GTIN` | PASS |
| `09_valid_ai10_gs` | AI 10 terminated by `\u001D` | `batchLot="LOT42"`, `expiry="270615"` | PASS |
| `10_valid_ai21` | AI 01 + AI 21 | `serialNumber="SN12345"` | PASS |
| `11_ai17_valid` | `17260815` | `isValid=true` | PASS |
| `12_ai17_bad_month` | `17261301` | `INVALID_EXPIRY_DATE` | PASS |
| `13_ai17_bad_day` | `17260431` | `INVALID_EXPIRY_DATE` | PASS |
| `14_ai17_day00_prohibited` | `17260800` | `HEALTHCARE_DAY_00_PROHIBITED` | PASS |
| `15_leap_year_valid` | `17240229` | `isValid=true` | PASS |
| `16_nonleap_year_invalid` | `17250229` | `INVALID_EXPIRY_DATE` | PASS |
| `17_missing_gs_overflow` | Missing `\u001D` >20 chars | `INVALID_BATCH_LENGTH` | PASS |
| `18_max_512_boundary` | Exact 512-char payload | `isValid=true` | PASS |
| `19_exceed_512` | 513-char payload | `PAYLOAD_TOO_LARGE` | PASS |
| `20_empty_payload` | Blank string | `EMPTY_PAYLOAD` | PASS |
| `21_unknown_ai` | AI `99` | `UNKNOWN_AI` | PASS |
| `22_truncated_ai17` | 4-digit AI 17 | `INCOMPLETE_EXPIRY_DATE` | PASS |
| `23_reordered_fields` | `17` -> `21` -> `01` -> `10` | `isValid=true`, all fields parsed | PASS |
| `24_duplicate_ai21` | Two AI 21 elements | `DUPLICATE_AI` | PASS |
| `25a–25g` | Permission FSM (no-hw, rationale, requesting, denied, perm-denied, grant-resume, revoke-resume) | Exact state transitions | PASS (7/7) |
