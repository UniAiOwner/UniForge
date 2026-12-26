# UniDesign Contract (`UDC`) Specification v1.0 (`WS-06`)

`UDC` is the canonical, machine-readable YAML/JSON schema connecting `UniUiDesigner`, Android Compose generation, `UniVerify`, `UniReview`, `UniGov`, and `UniMemory`.

---

## 1. Contract Schema Structure (Illustrative v1.0)

```yaml
contract_version: "1.0"
contract_id: "udc.uniretail.inventory_dashboard.v1"

product_context:
  project_name: "UniRetail"
  domain: "RETAIL_POS"
  archetype: "TACTILE_SHOP_POS"
  offline_first: true

target:
  platform: "android"                  # android | web | desktop | cli
  stack: "kotlin_compose"
  form_factors: ["compact", "medium", "expanded"]

design_tokens:
  dtcg_version: "2025.10"
  themes: ["light", "dark"]
  dynamic_color_fallback: "brand_preserving"
  typography_scale: "material3_adaptive"
  tabular_numerals_required: true

architecture:
  applicable_layers: ["L01", "L02", "L03", "L04", "L05", "L06", "L07", "L08", "L09", "L10", "L12", "L13", "L14"]
  excluded_layers:
    L11: "Screen displays stock summary only; barcode scanner lives in inventory.scan"

navigation:
  route: "inventory/dashboard"
  container: "adaptive_rail_or_bottom_bar"
  deep_links: ["uniretail://inventory"]
  predictive_back: true

states: ["loading", "content", "empty", "error", "offline"]

components:
  - id: "stock_summary_card"
    type: "organism"
    min_touch_target_dp: 48
    states: ["default", "low_stock", "sync_pending"]

accessibility:
  touch_target_min_dp: 48
  min_contrast_ratio: 4.5
  talkback_semantics: "required"
  rtl_required: true
  font_scale_max: 2.0

security_privacy:
  sensitive_screen: false
  flag_secure: false
  destructive_confirm_required: true

verification:
  static_14_layer: "required"
  visual_regression: "required"
  runtime_ui_test: "required"
  unireview_gate: true

governance:
  owner_pillar: "UniUiDesigner"
  approval_status: "DRAFT"             # DRAFT | APPROVED | SUPERSEDED
  approved_by: null

provenance:
  generated_by: "uniforge.ui_designer"
  source_patterns: ["m3_expressive_2026"]
  created_at: "2026-12-09T19:00:00+05:30"
  version_history:
    - version: "1.0"
      note: "Initial UDC specification"
```

---

## 2. Schema Validation, Compatibility & Integrity Rules

1. **Validation Engine:** Validated via `pydantic>=2.0.0` models (`UniDesignContract`) in `ui_designer/core/contracts.py`, with `ConfigDict(extra="forbid")` on core schema sections and an explicit `extensions: dict[str, Any]` namespace for forward-compatible metadata.
2. **Backward Compatibility & Migration:**
   - `contract_version` follows `MAJOR.MINOR`.
   - Minor bumps (`1.0 -> 1.1`) may add optional fields with defaults; `MAJOR` bumps require an explicit migrator registered in `core/contracts.py`.
3. **Required vs. Optional:**
   - **Required:** `contract_version`, `contract_id`, `product_context`, `target`, `architecture.applicable_layers`, `states`, `accessibility`, `verification`.
   - **Optional:** `navigation.deep_links`, `security_privacy`, `provenance.source_patterns`, `extensions`.
4. **Ownership & Integrity:**
   - `UniUiDesigner` authors `UDC`; `UniVerify` validates invariants (e.g., `touch_target_min_dp >= 48`, `min_contrast_ratio >= 4.5`, every `L01..L14` accounted for in `applicable_layers` or `excluded_layers`); `UniGov` records approval signatures and SHA-256 content hashes in `.unigov/state.db`.
