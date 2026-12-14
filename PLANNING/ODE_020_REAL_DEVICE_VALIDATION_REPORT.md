# ODE-020 — UniRetail Real Android Device Validation Report (`UF-MOTE-ADAPT-08`)

**Campaign ID:** `ODE-020` (`UF-MOTE-ADAPT-08`)  
**Final Verdict:** `ODE_020_COMPLETED_WITH_CARRIED_CONDITIONS`  
**Previous Blocker Resolved:** Stage 2 (`ODE-020 Phase 2A`) recovered exact signing identity match (`/home/uniai/.android/debug.keystore`, cert SHA-256 `6ece426f31ec1d3c3451907555a8dada038d48288be49e455160cd34fb5388a3`), enabling non-destructive `adb install -r` with zero data loss.

---

## 1. Device Preflight Results
- **Target Device Serial:** `XGQ8JFZXEITGJ7IB` (`usb:1-2`, authorized `device`)
- **Model / Product:** `RMX3998` (`RMX3998IN`, `RE5C94L1`)
- **OS / API Level:** Android `16` (SDK `36`)
- **Screen Resolution & Density:** `1080x2400`, `480 dpi`
- **Target Package:** `com.unicore.uniretail`

---

## 2. APK Build & Artifact Digest (`SANDBOX_GRADLE_BWRAP`)
- **Invocation:** `uniforge invoke uniretail.gradle.assemble --task-id ODE-020-PHASE2A-BUILD`
- **Outcome:** `COMPLETED`, `exit_code=0` (7m 58s)
- **APK Path:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniRetail/app/build/outputs/apk/debug/app-debug.apk`
- **APK SHA-256:** `66a7fd7548bfc7d57c7e9083915ad4acb3bbebca29d594e8a52290d746adf849`
- **Signing Cert SHA-256:** `6ece426f31ec1d3c3451907555a8dada038d48288be49e455160cd34fb5388a3` (exact match with installed package)

---

## 3. Safe Device Installation & Application Version
- **Command:** `adb -s XGQ8JFZXEITGJ7IB install -r .../app-debug.apk`
- **Outcome:** `Performing Streamed Install` → **`Success`**
- **Data Preservation:** Existing application data preserved (`5415` settled customer records intact; zero uninstall, zero `pm clear`).
- **Updated Package Metadata:** `versionCode=1`, `versionName=1.0.0`, `minSdk=26`, `targetSdk=35`, `lastUpdateTime=2026-12-13 07:44:17`

---

## 4. Actual Navigation Results (Verified via ADB + UIAutomator)
1. **App Launch:** `com.unicore.uniretail/.MainActivity` launched cleanly to Showroom Dashboard.
2. **Khata Book Navigation:** Tapped `Khata Book` tile (`[48,1336][360,1570]`) → `Khata Book` screen opened.
3. **Showroom Khata Aging Card:** `Aging Breakdown (0 Overdue)`, `Due: ₹0`, `All accounts settled — no pending receivables.` rendered cleanly.
4. **Customer Ledger Detail:** Tapped first customer row (`[48,1714][1032,2221]`) → Customer Ledger Detail opened with `Customer Aging Summary`, `Due: ₹0`, `All accounts settled — no pending receivables.`
5. **Back Navigation:** `KEYCODE_BACK` returned cleanly to `Khata Book`.

---

## 5. Real Device Screenshots & Visual Inspection
*(Customer PII omitted from report text per privacy invariant.)*

| Step | State | Resolution | SHA-256 | File |
|---|---|---|---|---|
| 1 | Dashboard Launch | `1080x2400` | `8f76b0b02f6f1828eb5c1af554f1a26aaafb12420a1eefc2a5c423f98d3c4208` | `ode020_step1_launch.png` |
| 2 | Khata Book + Showroom Aging | `1080x2400` | `2eb287691fb705f1ca222308ae73f60539ea9d5b8e08f71078bf6dea66648efb` | `ode020_step2_khata_book.png` |
| 3 | Customer Ledger Detail + Aging | `1080x2400` | `c1e004f152d798c7c6bf26d5c69c45f1bf222e5f57db1ce276f6d45ac8b6999e` | `ode020_step3_customer_detail.png` |

**Visual Inspection Findings:**
- **Readability & Contrast:** Crisp green/dark-ink typography on light cards; `₹0` currency formatting clean; zero clipping or text truncation on aging cards.
- **Minor Layout Polish Observation (Non-Blocking):** In `Khata Book` header, `"Khata Book"` wraps onto 2 lines and `"All Customers"` tab chip is taller (2 lines) than `"Udhaar Due 0"` and `"Settled 5415"` (1 line).

---

## 6. Financial Display Validation & Honest Limitations
- **Verified on Device:** Settled state (`₹0` total outstanding, `0 Overdue`, `Due: ₹0`) matches the `5415` settled customer records on device.
- **Carried Condition (Unmodified Production Data):** Because all `5415` existing records on the device have `₹0` balance, the populated 4-bucket (`0–15`, `16–30`, `31–60`, `60+` days) and `Unapplied Advances` UI state was **not** visually exercised on the device (to avoid mutating real customer records). That multi-bucket logic remains verified at unit-test level via `KhataStateAgingIntegrationTest` (Law ACC-001 integer paise `Long`).

---

## 7. Master Roadmap Closure Status
- **`UF_RCA_001_STATUS`:** `UF_RCA_001_VERIFIED_WITH_CARRIED_RISKS`
- **`ODE_020_PHASE_2A_SIGNING_RECOVERY_STATUS`:** `READY_FOR_NON_DESTRUCTIVE_INSTALL` (Completed)
- **`ODE_020_PHASE_2B_DEVICE_VALIDATION_STATUS`:** `ODE_020_COMPLETED_WITH_CARRIED_CONDITIONS`
