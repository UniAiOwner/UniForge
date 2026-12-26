# `ui_designer.design_system`

Deterministic color math (WCAG 2.2, APCA, CIE tonal palettes), pure-Python W3C DTCG (`2025.10`) codec & Compose Kotlin emitter, 4-tier token engine, typography/motion engine, component registry, and perceived smoothness budgets.

## Modules & Key Symbols

- [`color_engine.py`](color_engine.py): `relative_luminance()`, `contrast_ratio()`, `ensure_contrast()`, `apca_contrast()`, `meets_apca_body()`, `meets_apca_large()`, `hex_to_cie_tone()`, `cie_tonal_palette()` — deterministic sRGB luminance, WCAG 2.2 auto-healing (`min_ratio` in `[1.0, 21.0]`), APCA perceptual contrast, and Material-style CIE tonal ladders.
- [`dtcg_codec.py`](dtcg_codec.py): `DTCGToken`, `DTCGDocument`, `parse_dtcg_json()`, `export_dtcg_json()`, `compile_dtcg_to_compose_kotlin()` — pure-Python Style Dictionary / Terrazzo parity (`$value`, `$type`, `$description`, `{group.token}` alias resolution) emitting Jetpack Compose `DesignTokens.kt`.
- [`token_engine.py`](token_engine.py): `TokenEngine` (`DTCG_VERSION = "2025.10"`) — generates and validates 4-tier DTCG documents (`primitive`, `semantic`, `component`, `theme`) across archetypes (`TACTILE_SHOP_POS`, `PHARMACY_PRECISION`, `FINTECH_LEDGER`, `LINEAR_MINIMAL_WORKSPACE`, `HIGH_CONTRAST_CLI`), including alias cycle checks and contrast healing.
- [`typography_engine.py`](typography_engine.py): `TypographyEngine` — typography scale and motion intelligence (`E03` Part 2).
- [`component_registry.py`](component_registry.py): `ComponentRegistry` — design-system component contracts (`E03` Part 3).
- [`smoothness_budget.py`](smoothness_budget.py): `SmoothnessBudgetSpec`, `SmoothnessGateViolation`, `FramePacingResult`, `evaluate_touch_feedback()`, `decide_loading_indicator()`, `evaluate_pagination()`, `evaluate_frame_pacing()` — enforces `<=100ms` tap feedback, `>=300ms` skeleton threshold, `<=50` unpaginated items, and 60/90/120Hz frame budgets (`16.67ms`, `11.11ms`, `8.33ms`).

## Invariants & Limitations

- **Zero Node.js Dependency**: DTCG parsing, alias resolution, and Kotlin emission run in pure Python without Style Dictionary or Terrazzo installed.
- **Finite Numeric Validation**: `ensure_contrast()` rejects non-finite `min_ratio` values and booleans.
