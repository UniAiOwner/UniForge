# Four-Tier W3C DTCG Token Architecture (`2025.10`)

- **Module:** `src/uniforge/ui_designer/design_system/token_engine.py` (`TokenEngine`)
- **Four Tiers:** `primitive` -> `semantic` -> `component` -> `theme` (`light` & `dark`), using W3C DTCG `$type` and `$value` with `{tier.group.token}` aliases.
- **Reference & Cycle Validation (`validate_dtcg`):** Detects missing tiers, missing `$type`/`$value`, broken aliases, type mismatches, and circular references (`Circular token reference detected`).
- **WCAG Parity:** Reuses `contrast_ratio` & `ensure_contrast` from P1 `color_engine.py`; records `contrast_adjustments` when healing is permitted.
