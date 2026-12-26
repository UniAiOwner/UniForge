# P4 Target App Validation: `UniRetail`

- **Domain:** Offline-first Retail POS (`RETAIL_POS` / `TACTILE_SHOP_POS`).
- **Generated Screens:** `BillingPosScreen.kt`, `InventoryDashboardScreen.kt`, `CustomerKhataScreen.kt` + MVI `*State.kt` (`Offline` state included), `AppNavigation.kt`, `MainActivity.kt`, `AndroidManifest.xml`, `Type.kt` (`tnum`).
- **Verification:** `android_compliance_passed=True`, `p2_audit_runtime_status=UNVERIFIED`, `gradle_build_status=UNVERIFIED`.
- **Business Logic Boundary:** No billing/UPI/GST domain math fabricated; UI state holders expose clean event boundaries.
