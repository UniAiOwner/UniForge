# P4 Target App Validation: `UniMed`

- **Domain:** Pharmacy ERP (`PHARMACY` / `PHARMACY_PRECISION`).
- **Generated Screens:** `DispenseCartScreen.kt`, `BatchExpiryScreen.kt`, `PurchaseBillScreen.kt` + MVI `*State.kt`, `AppNavigation.kt`, `MainActivity.kt` (`FLAG_SECURE` enabled), `AndroidManifest.xml` (`android.permission.CAMERA` justified by GS1 DataMatrix scanner).
- **Verification:** `android_compliance_passed=True`, `p2_audit_runtime_status=UNVERIFIED`, `gradle_build_status=UNVERIFIED`.
- **Business Logic Boundary:** No FEFO/batch inventory persistence invented inside the UI compiler.
