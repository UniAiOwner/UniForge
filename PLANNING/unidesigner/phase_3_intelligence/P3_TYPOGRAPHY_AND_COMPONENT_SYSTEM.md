# Typography & Component Registry Specification

- **Typography (`design_system/typography_engine.py`):** `display`, `headline`, `title`, `body`, `label`, `numeric_currency` (`tabular_numerals=True` for `RETAIL_POS`, `PHARMACY`, `FINTECH`), `dynamic_sp_up_to_2.0x`, and `MotionSpec` with `reduced_motion_fallback`.
- **Component Registry (`design_system/component_registry.py`):** Registers `primary_button` (`atom`), `text_input` (`atom`), `summary_card` (`molecule`), `nav_destination_bar` (`organism`), enforces unique IDs & `>=48dp` touch bounds, and validates `token_refs` against DTCG leaves.
