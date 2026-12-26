# `ui_designer.architecture`

Canonical 14-layer UI engineering registry (`L01`–`L14`), adaptive layout & device profiling, navigation topology validation, MVI state compilation, Slack Circuit generation, and reversible AI action lifecycles.

## Modules & Key Symbols

- [`layers.py`](layers.py): `CANONICAL_LAYERS`, `CanonicalLayerRegistry`, `list_canonical_layers()`, `get_layer_definition()` — defines `L01` through `L14` with engineering scope, platforms, static/runtime checks, and rule IDs.
- [`device_profile.py`](device_profile.py): `classify_device_profile()`, `DeviceEnvironmentProfile`, `WindowWidthClass`, `DisplayBand` (including `COMPACT_NARROW` `<360dp`), `WindowHeightClass`, `DeviceFormFactor`, `FoldPosture`, `HingeType`, `OrientationMode`, `ThemePreference`, `AccessibilityProfile`.
- [`layout_decision.py`](layout_decision.py): `AdaptiveLayoutDecisionEngine`, `AdaptiveLayoutPlan`.
- [`adaptive_layout.py`](adaptive_layout.py): `AdaptiveLayoutCompiler` (`L05` WindowSizeClass & insets compiler), `AutoLayoutPolicy`, `compute_auto_layout_policy()`.
- [`navigation.py`](navigation.py): `NavigationCompiler` (`L06` navigation & information topology compiler).
- [`screen_graph.py`](screen_graph.py): `ScreenGraphEngine`, `ScreenGraphReport` — validates `ApplicationContract` screen reachability, route arguments (`{arg}`), target existence, and navigation cycles.
- [`screen_states.py`](screen_states.py): `ScreenStateCompiler` (`L08` MVI & screen state compiler).
- [`circuit_gen.py`](circuit_gen.py): `generate_circuit_screen_pair()` — generates Slack Circuit (`slackhq/circuit`) Presenter + stateless Ui Kotlin pairs.
- [`reversible_actions.py`](reversible_actions.py): `ReversibleActionEngine`, `ReversibleActionRecord`, `ActionApprovalContract`, `ActionAuditEntry` — manages AI-native action states (`INPUT_CAPTURED` -> `AWAITING_APPROVAL` -> `EXECUTED` / `REVERTED` / `ROLLBACK_FAILED`), SHA-256 state digests, and sensitive-key redaction.

## Invariants & Limitations

- **Layer Completeness**: `CANONICAL_LAYERS` maintains an exact 1:1 mapping for `L01`–`L14`, separating `static_checks` from `runtime_checks`.
- **Touch & Font-Scale Safety**: `AutoLayoutPolicy` enforces `min_touch_target_dp >= 48` and collapses dense layouts when `accessibility.font_scale >= 1.3`.
- **Sensitive Field Redaction**: `ReversibleActionEngine` redacts keys such as `password`, `secret`, `token`, `api_key`, `clipboard_raw`, and `pin` before audit logging.
