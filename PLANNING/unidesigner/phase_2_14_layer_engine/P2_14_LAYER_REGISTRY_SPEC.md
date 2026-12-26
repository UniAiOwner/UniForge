# P2 Canonical 14-Layer Registry Specification

**Module:** `src/uniforge/ui_designer/architecture/layers.py`  
**Model:** `LayerDefinition` (`L01` through `L14` in deterministic tuple `CANONICAL_LAYERS`)  
**Registry Class:** `CanonicalLayerRegistry` (single source of truth; no duplicate definitions).

| ID | Name | Static Rule IDs | Runtime Requirements (Deferred to P5) |
| :--- | :--- | :--- | :--- |
| L01 | OS Shell & Brand Entry | `UD-L01-001`, `UD-L01-002` | `cold_start_screenshot`, `system_bar_overlap`, `cutout_overlap` |
| L02 | Design Token Architecture | `UD-L02-001`, `UD-L02-002` | `theme_switch_parity`, `rendered_dynamic_color` |
| L03 | Typography & Optical Hierarchy | `UD-L03-001`, `UD-L03-002` | `font_scale_2_0x_snapshot`, `currency_overflow_check` |
| L04 | Spatial Geometry & Layout Physics | `UD-L04-001` | `multi_width_layout_measurement`, `overflow_verification` |
| L05 | Adaptive Form Factors & Insets | `UD-L05-001`, `UD-L05-002` | `phone_tablet_layout_diff`, `ime_open_visibility`, `rotation_state_check` |
| L06 | Navigation & Information Topology | `UD-L06-001`, `UD-L06-002` | `navigation_flow_test`, `backstack_restoration`, `deep_link_execution` |
| L07 | Component Library Anatomy | `UD-L07-001` | `interactive_component_gallery`, `state_variant_rendering` |
| L08 | Screen State & Lifecycle | `UD-L08-001`, `UD-L08-002` | `process_death_restoration`, `offline_online_transition`, `retry_flow` |
| L09 | Touch Ergonomics & Haptics | `UD-L09-001` | `rendered_touch_bounds`, `talkback_traversal`, `keyboard_focus_order` |
| L10 | Motion & GPU Surfaces | `UD-L10-001` | `frame_timing_jank`, `reduced_motion_compliance` |
| L11 | Media & Hardware UI | `UD-L11-001` | `permission_denial_flow`, `mocked_camera_scanner`, `chart_rendering` |
| L12 | Security & Privacy UX | `UD-L12-001`, `UD-L12-002` | `screenshot_block_verification`, `destructive_confirm_flow` |
| L13 | Accessibility & Internationalization | `UD-L13-001`, `UD-L13-002`, `UD-L13-003` | `semantics_tree_audit`, `rtl_arabic_urdu_snapshot`, `font_scale_2_0x_audit` |
| L14 | Performance & Visual QA | `UD-L14-001`, `UD-L14-002` | `macrobenchmark_run`, `roborazzi_paparazzi_diff`, `recomposition_profiling` |
