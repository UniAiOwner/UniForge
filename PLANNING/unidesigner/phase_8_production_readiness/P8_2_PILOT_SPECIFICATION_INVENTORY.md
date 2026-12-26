# P8.2 Canonical Pilot Specification Inventory

All three pilots are canonically grounded in `tests/ui_designer/test_android_security_and_pilots.py:50-56` and synthesized via `UniUiDesigner.build_product_context -> generate_design_system -> compose`:

| Pilot | Package / App ID | Canonical Brief | `FLAG_SECURE` | Permissions (`AndroidManifest.xml`) |
| :--- | :--- | :--- | :---: | :--- |
| **UniRetail** | `com.uniforge.uniretail` | Offline-first retail POS billing, inventory and GST receipt with barcode scanner | `false` | `android.permission.CAMERA` (L11 scanner) |
| **UniMed** | `com.uniforge.unimed` | Pharmacy ERP with medicine batch inventory, FEFO expiry alerts and GS1 DataMatrix scanner | `true` | `android.permission.CAMERA` (L11 GS1 DataMatrix) |
| **UniForge** | `com.uniforge.uniforge` | Developer tooling workspace dashboard with task DAG and review telemetry | `false` | None (app-scoped `DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION` only) |
