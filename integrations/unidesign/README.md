# UniDesign Integration Bridge (`integrations/unidesign`)

One-way integration bridge connecting `products/unidesign/design/tokens/unidesign.tokens.json` with `packages/ui_designer/` without modifying `packages/*` or introducing circular dependencies.

## Architecture Boundary

- `integrations/unidesign` depends on `ui_designer.design_system` (`dtcg_codec`, `color_engine`) and reads `products/unidesign/design/tokens/unidesign.tokens.json`.
- `packages/ui_designer` has **zero** dependency on `integrations/unidesign` or `products/unidesign`.

## Capabilities

- `load_unidesign_tokens()` — parses and validates `unidesign.tokens.json` into `UniDesignTokenRegistry`.
- `to_dtcg_document()` — converts UniDesign Warm Editorial tokens into a W3C DTCG `DTCGDocument` via `ui_designer.design_system.dtcg_codec.parse_dtcg_json`.
- `compile_unidesign_compose_tokens()` — emits Jetpack Compose Kotlin token definitions via `compile_dtcg_to_compose_kotlin`.
- `verify_contrast_pairs()` / `UniDesignBridge.verify_and_report()` — validates all declared WCAG contrast pairs using `ui_designer.design_system.color_engine.contrast_ratio`.

## Verification

```bash
pytest -q tests/test_unidesign_integration.py
```
