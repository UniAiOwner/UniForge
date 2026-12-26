# P2 Static Accessibility Analysis

- **Module:** `src/uniforge/ui_designer/verification/accessibility.py` (`AccessibilityStaticAnalyzer`)
- **Color Contrast (`UD-L13-002`):** Reuses `contrast_ratio()` and `ensure_contrast()` from `ui_designer.design_system.color_engine`. Non-hex/dynamic refs (`@color/...`, `rgba(...)`) emit `UNVERIFIED` instead of fabricated `PASS`.
- **Touch Bounds (`UD-L09-001`):** Flags explicit `<48dp` modifiers on `Button(` / `IconButton(` / `.clickable`; notes static bounds cannot prove rendered hitboxes.
- **Semantics (`UD-L13-001`):** Flags `IconButton(` containing `Icon(... contentDescription = null)`.
- **RTL (`UD-L13-003`) & Typography (`UD-L03-001`, `UD-L03-002`):** Flags `Left`/`Right` arrangement/padding when `rtl_required=true`, `.dp` `fontSize`, and missing `tnum` when `tabular_numerals_required=true`.
