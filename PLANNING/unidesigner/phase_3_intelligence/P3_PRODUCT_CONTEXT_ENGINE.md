# E01 Product & User Context Engine Specification

- **Module:** `src/uniforge/ui_designer/intelligence/product_context.py` (`ProductContextEngine`)
- **Domains & Archetypes:** `RETAIL_POS` (`TACTILE_SHOP_POS`), `PHARMACY` (`PHARMACY_PRECISION`), `FINTECH` (`FINTECH_LEDGER`), `CLI` (`HIGH_CONTRAST_CLI`), `WORKSPACE`/`GENERAL` (`LINEAR_MINIMAL_WORKSPACE`).
- **Ambiguity Fallback:** Ambiguous prompts deterministically select `LINEAR_MINIMAL_WORKSPACE` (`status=PARTIAL`, `confidence=0.45`) with explicit `assumptions` and `missing_information`.
- **P2 Layer Reuse:** Consumes `list_canonical_layers()` directly; excludes `L11` with justification when no hardware peripherals are declared.
