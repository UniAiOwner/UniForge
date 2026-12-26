# P8.4 REC — Cross-App Isolation

**Status:** `PASS`

## Isolation Matrix (`test_cross_app_isolation_matrix` + `RMX3998` Launch)
- `compiler.py` gates CameraX emission on `"android.permission.CAMERA" in ir.shell.permissions and ir.project_name.strip().lower() == "unimed"`.
- Verified exclusions:
  - `UniMed` without `L11`/`CAMERA` -> excluded.
  - `UniRetail` (with or without `L11`) -> excluded (`New Sale` screen on `RMX3998`, no CameraX deps/UI).
  - `UniForge` (with or without `L11`) -> excluded (`Suite Status` screen on `RMX3998`, no CameraX deps/UI).
  - Substring collisions (`UniMedPlus`, `MyUniMed`) -> excluded.
  - Casing variations (`unimed`, `UNIMED`) -> enabled when `CAMERA` present.
  - Unsupported target platform (`WEB`) -> fail-closed `ValueError`.
