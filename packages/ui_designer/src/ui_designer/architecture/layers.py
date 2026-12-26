"""Canonical 14-Layer UI Engineering Registry (L01-L14) for UniUiDesigner."""

from __future__ import annotations

from typing import Dict, Tuple

from ui_designer.core.models import LayerDefinition, LayerId

CANONICAL_LAYERS: Tuple[LayerDefinition, ...] = (
    LayerDefinition(
        layer_id=LayerId.L01,
        name="OS Shell & Brand Entry",
        description="Application entry point, cold-start splash, adaptive icons, edge-to-edge system bars, and cutouts.",
        engineering_scope=("app_entry", "cold_start", "splash_screen", "icons", "edge_to_edge", "system_bars", "cutouts"),
        platforms=("android", "desktop"),
        required_capabilities=("os_shell_entry",),
        static_checks=("UD-L01-001", "UD-L01-002"),
        runtime_checks=("cold_start_screenshot", "system_bar_overlap", "cutout_overlap"),
        acceptance_criteria=("Edge-to-edge enabled on Android Activity", "Splash or manifest entry present without clipping"),
        rule_ids=("UD-L01-001", "UD-L01-002"),
    ),
    LayerDefinition(
        layer_id=LayerId.L02,
        name="Design Token Architecture",
        description="Primitive, semantic, component, and theme tokens with light/dark parity and dynamic color fallback.",
        engineering_scope=("primitive_tokens", "semantic_tokens", "component_tokens", "theme_polarity", "dynamic_color"),
        platforms=("android", "web", "cli", "desktop"),
        required_capabilities=("design_tokens",),
        static_checks=("UD-L02-001", "UD-L02-002"),
        runtime_checks=("theme_switch_parity", "rendered_dynamic_color"),
        acceptance_criteria=("Valid light/dark token coverage", "Semantic contrast pairs >= 4.5:1"),
        rule_ids=("UD-L02-001", "UD-L02-002"),
    ),
    LayerDefinition(
        layer_id=LayerId.L03,
        name="Typography & Optical Hierarchy",
        description="Typography scale, font weights, tabular numerals, dynamic sp scaling, and text overflow rules.",
        engineering_scope=("type_scale", "font_weights", "tabular_numerals", "dynamic_font_scaling", "text_overflow"),
        platforms=("android", "web", "desktop"),
        required_capabilities=("typography_scale",),
        static_checks=("UD-L03-001", "UD-L03-002"),
        runtime_checks=("font_scale_2_0x_snapshot", "currency_overflow_check"),
        acceptance_criteria=("Numeric/currency UI declares tnum when required", "Text uses sp units and explicit overflow handling"),
        rule_ids=("UD-L03-001", "UD-L03-002"),
    ),
    LayerDefinition(
        layer_id=LayerId.L04,
        name="Spatial Geometry & Layout Physics",
        description="4dp/8dp grid, shape/corner scale, density, alignment, flexible sizing, and anti-starvation.",
        engineering_scope=("spacing_grid", "corner_geometry", "density", "alignment", "anti_starvation"),
        platforms=("android", "web", "desktop"),
        required_capabilities=("layout_physics",),
        static_checks=("UD-L04-001",),
        runtime_checks=("multi_width_layout_measurement", "overflow_verification"),
        acceptance_criteria=("Flexible Row text uses Modifier.weight(1f) appropriately without starving sibling controls",),
        rule_ids=("UD-L04-001",),
    ),
    LayerDefinition(
        layer_id=LayerId.L05,
        name="Adaptive Form Factors & Insets",
        description="Compact/medium/expanded WindowSizeClass, tablets, foldables, WindowInsets, IME, and rotation.",
        engineering_scope=("window_size_class", "tablets", "foldables", "window_insets", "ime_padding", "rotation"),
        platforms=("android", "web", "desktop"),
        required_capabilities=("adaptive_layout",),
        static_checks=("UD-L05-001", "UD-L05-002"),
        runtime_checks=("phone_tablet_layout_diff", "ime_open_visibility", "rotation_state_check"),
        acceptance_criteria=("Adaptive container or WindowSizeClass present", "Inset handling declared for scrollable/bottom inputs"),
        rule_ids=("UD-L05-001", "UD-L05-002"),
    ),
    LayerDefinition(
        layer_id=LayerId.L06,
        name="Navigation & Information Topology",
        description="Navigation graph, bottom bar/rail, nested graphs, backstack, deep links, auth gating, predictive back.",
        engineering_scope=("nav_graph", "bottom_bar", "nav_rail", "backstack", "deep_links", "predictive_back"),
        platforms=("android", "web", "desktop"),
        required_capabilities=("navigation_topology",),
        static_checks=("UD-L06-001", "UD-L06-002"),
        runtime_checks=("navigation_flow_test", "backstack_restoration", "deep_link_execution"),
        acceptance_criteria=("No duplicate destination routes", "Predictive back or deep-link declarations valid when configured"),
        rule_ids=("UD-L06-001", "UD-L06-002"),
    ),
    LayerDefinition(
        layer_id=LayerId.L07,
        name="Component Library Anatomy",
        description="Atoms, molecules, organisms, inputs, controls, containers, feedback components, and variants.",
        engineering_scope=("atoms", "molecules", "organisms", "inputs", "controls", "containers", "variants"),
        platforms=("android", "web", "desktop"),
        required_capabilities=("component_contracts",),
        static_checks=("UD-L07-001",),
        runtime_checks=("interactive_component_gallery", "state_variant_rendering"),
        acceptance_criteria=("All UDC components have unique IDs and valid touch/state declarations",),
        rule_ids=("UD-L07-001",),
    ),
    LayerDefinition(
        layer_id=LayerId.L08,
        name="Screen State & Lifecycle",
        description="Loading, Content, Empty, Error, Offline, Partial states, process death, and state restoration.",
        engineering_scope=("loading", "content", "empty", "error", "offline", "process_death", "state_restoration"),
        platforms=("android", "web", "desktop"),
        required_capabilities=("screen_lifecycle",),
        static_checks=("UD-L08-001", "UD-L08-002"),
        runtime_checks=("process_death_restoration", "offline_online_transition", "retry_flow"),
        acceptance_criteria=("Sealed UI states cover UDC-declared states", "SavedStateHandle or restoration hook present when stateful"),
        rule_ids=("UD-L08-001", "UD-L08-002"),
    ),
    LayerDefinition(
        layer_id=LayerId.L09,
        name="Touch Ergonomics & Haptics",
        description="Minimum 48dp touch targets, thumb-zone ergonomics, gestures, focus order, keyboard nav, and haptics.",
        engineering_scope=("touch_targets_48dp", "thumb_zone", "gestures", "focus_order", "keyboard_nav", "haptics"),
        platforms=("android", "desktop"),
        required_capabilities=("touch_ergonomics",),
        static_checks=("UD-L09-001",),
        runtime_checks=("rendered_touch_bounds", "talkback_traversal", "keyboard_focus_order"),
        acceptance_criteria=("Clickable controls declare >=48dp minimum size without sub-48dp override",),
        rule_ids=("UD-L09-001",),
    ),
    LayerDefinition(
        layer_id=LayerId.L10,
        name="Motion & GPU Surfaces",
        description="Spring physics, transitions, gesture motion, surface effects, reduced motion, and infinite animation safety.",
        engineering_scope=("spring_physics", "transitions", "gesture_motion", "surfaces", "reduced_motion"),
        platforms=("android", "web", "desktop"),
        required_capabilities=("motion_system",),
        static_checks=("UD-L10-001",),
        runtime_checks=("frame_timing_jank", "reduced_motion_compliance"),
        acceptance_criteria=("Motion specs avoid unguarded infinite animations and honor reduced-motion",),
        rule_ids=("UD-L10-001",),
    ),
    LayerDefinition(
        layer_id=LayerId.L11,
        name="Media & Hardware UI",
        description="CameraX, barcode/QR scanner, image loading, permissions, sensors, charts, and thermal receipts.",
        engineering_scope=("camerax", "barcode_scanner", "image_loading", "permissions", "sensors", "charts", "receipts"),
        platforms=("android",),
        required_capabilities=("hardware_ui",),
        static_checks=("UD-L11-001",),
        runtime_checks=("permission_denial_flow", "mocked_camera_scanner", "chart_rendering"),
        acceptance_criteria=("Hardware permissions declare rationale or layer is explicitly NOT_APPLICABLE in UDC",),
        rule_ids=("UD-L11-001",),
    ),
    LayerDefinition(
        layer_id=LayerId.L12,
        name="Security & Privacy UX",
        description="Sensitive data masking, auth/biometrics, FLAG_SECURE policy, and destructive-action confirmation.",
        engineering_scope=("sensitive_masking", "biometrics", "flag_secure", "destructive_confirmation"),
        platforms=("android", "web", "desktop"),
        required_capabilities=("security_ux",),
        static_checks=("UD-L12-001", "UD-L12-002"),
        runtime_checks=("screenshot_block_verification", "destructive_confirm_flow"),
        acceptance_criteria=("FLAG_SECURE present when UDC sets flag_secure=true", "Destructive actions require confirmation"),
        rule_ids=("UD-L12-001", "UD-L12-002"),
    ),
    LayerDefinition(
        layer_id=LayerId.L13,
        name="Accessibility & Internationalization",
        description="TalkBack semantics, contentDescription, contrast, color-blind safety, RTL, localization, dynamic type.",
        engineering_scope=("talkback_semantics", "contrast", "color_blind_safety", "rtl", "localization", "dynamic_type"),
        platforms=("android", "web", "desktop"),
        required_capabilities=("accessibility_i18n",),
        static_checks=("UD-L13-001", "UD-L13-002", "UD-L13-003"),
        runtime_checks=("semantics_tree_audit", "rtl_arabic_urdu_snapshot", "font_scale_2_0x_audit"),
        acceptance_criteria=("Interactive icons expose contentDescription", "RTL-safe Start/End used when rtl_required=true"),
        rule_ids=("UD-L13-001", "UD-L13-002", "UD-L13-003"),
    ),
    LayerDefinition(
        layer_id=LayerId.L14,
        name="Performance & Visual QA",
        description="Recomposition stability, frame timing, Macrobenchmark, Baseline Profiles, and screenshot testing.",
        engineering_scope=("recomposition_stability", "frame_timing", "macrobenchmark", "baseline_profiles", "screenshot_tests"),
        platforms=("android", "web"),
        required_capabilities=("performance_visual_qa",),
        static_checks=("UD-L14-001", "UD-L14-002"),
        runtime_checks=("macrobenchmark_run", "roborazzi_paparazzi_diff", "recomposition_profiling"),
        acceptance_criteria=("UI state models use @Immutable/@Stable where stateful", "Screenshot/benchmark hooks present when required"),
        rule_ids=("UD-L14-001", "UD-L14-002"),
    ),
)


class CanonicalLayerRegistry:
    """Single source of truth for canonical L01-L14 definitions."""

    def __init__(self) -> None:
        self._layers: Dict[LayerId, LayerDefinition] = {
            layer.layer_id: layer for layer in CANONICAL_LAYERS
        }
        if len(self._layers) != 14:
            raise ValueError("CanonicalLayerRegistry must contain exactly 14 unique layers")

    def list_layers(self) -> Tuple[LayerDefinition, ...]:
        """Return all 14 layers in deterministic L01-L14 order."""
        return CANONICAL_LAYERS

    def get(self, layer_id: LayerId) -> LayerDefinition:
        """Retrieve a canonical layer definition by LayerId."""
        return self._layers[layer_id]

    def layer_ids(self) -> Tuple[LayerId, ...]:
        """Return all 14 canonical LayerIds in order."""
        return tuple(layer.layer_id for layer in CANONICAL_LAYERS)


_DEFAULT_REGISTRY = CanonicalLayerRegistry()


def list_canonical_layers() -> Tuple[LayerDefinition, ...]:
    """Return the canonical L01-L14 definitions."""
    return _DEFAULT_REGISTRY.list_layers()


def get_layer_definition(layer_id: LayerId) -> LayerDefinition:
    """Return the definition for a given canonical LayerId."""
    return _DEFAULT_REGISTRY.get(layer_id)
