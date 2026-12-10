"""OriginOS 7 Visual Foundation — Structured 10-Module Design Intelligence."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt, StrictStr

from uniforge.ui_designer.design_intelligence.models import ColorPalette
from uniforge.ui_designer.design_system.color_engine import (
    contrast_ratio,
    ensure_contrast,
)


class OriginOS7ModuleSpec(BaseModel):
    """Single documented, evidence-tagged module inside OriginOS7VisualFoundation."""

    model_config = ConfigDict(extra="forbid")

    module_id: StrictStr
    provenance: Literal["OBSERVED_ORIGIN7", "ENGINEERED_ADAPTATION", "HYBRID"]
    principles: list[StrictStr] = Field(default_factory=list)
    tokens: dict[str, Any] = Field(default_factory=dict)
    implementation_strategy: StrictStr


class OriginOS7VisualFoundation(BaseModel):
    """Complete 10-module OriginOS 7-inspired visual foundation for UniUiDesigner."""

    model_config = ConfigDict(extra="forbid")

    foundation_id: StrictStr = "originos7_visual_foundation_v1"
    light_palette: ColorPalette
    dark_palette: ColorPalette
    modules: dict[str, OriginOS7ModuleSpec]


class ComponentStateToken(BaseModel):
    """Light + Dark token contract for a single interaction state."""

    model_config = ConfigDict(extra="forbid")

    state: Literal["default", "active", "pressed", "focused", "disabled", "loading", "error"]
    light_container: StrictStr
    light_content: StrictStr
    dark_container: StrictStr
    dark_content: StrictStr
    scale_factor: StrictFloat = 1.0
    opacity: StrictFloat = 1.0
    requires_non_color_cue: bool = False
    a11y_rule: StrictStr


class ComponentMatrixEntry(BaseModel):
    """7-state Light/Dark specification for a reusable UI component."""

    model_config = ConfigDict(extra="forbid")

    component_id: StrictStr
    min_touch_target_dp: StrictInt = Field(ge=0)
    corner_radius_dp: StrictInt = Field(ge=0)
    states: dict[str, ComponentStateToken]


def _build_7state_entry(
    component_id: str,
    min_touch_target_dp: int,
    corner_radius_dp: int,
    light: ColorPalette,
    dark: ColorPalette,
) -> ComponentMatrixEntry:
    """Build uniform 7-state Light/Dark contract for a component."""
    states = {
        "default": ComponentStateToken(
            state="default",
            light_container=light.surface,
            light_content=light.text_primary,
            dark_container=dark.surface,
            dark_content=dark.text_primary,
            a11y_rule="Maintain >=4.5:1 contrast and clear resting affordance.",
        ),
        "active": ComponentStateToken(
            state="active",
            light_container=light.primary,
            light_content="#FFFFFF",
            dark_container=dark.primary,
            dark_content="#0E1520",
            a11y_rule="Announce selected/checked semantic state via accessibility semantics.",
        ),
        "pressed": ComponentStateToken(
            state="pressed",
            light_container=light.primary,
            light_content="#FFFFFF",
            dark_container=dark.primary,
            dark_content="#0E1520",
            scale_factor=0.97,
            a11y_rule="Interruptible spring scale-down (0.97x) + subtle Dynamic Glow.",
        ),
        "focused": ComponentStateToken(
            state="focused",
            light_container=light.surface_container,
            light_content=light.text_primary,
            dark_container=dark.surface_container,
            dark_content=dark.text_primary,
            requires_non_color_cue=True,
            a11y_rule="Render 2dp focus ring for keyboard/D-pad navigation.",
        ),
        "disabled": ComponentStateToken(
            state="disabled",
            light_container=light.outline,
            light_content=light.muted_text,
            dark_container=dark.outline,
            dark_content=dark.muted_text,
            opacity=0.38,
            a11y_rule="Mark semantics disabled and block click dispatch.",
        ),
        "loading": ComponentStateToken(
            state="loading",
            light_container=light.surface_container,
            light_content=light.primary,
            dark_container=dark.surface_container,
            dark_content=dark.primary,
            requires_non_color_cue=True,
            a11y_rule="Show spinner/shimmer + liveRegion loading announcement; prevent double-submit.",
        ),
        "error": ComponentStateToken(
            state="error",
            light_container="#FEE8EB",
            light_content=light.error,
            dark_container="#4A222A",
            dark_content=dark.error,
            requires_non_color_cue=True,
            a11y_rule="Pair error color with explicit icon + descriptive error text (never color-only).",
        ),
    }
    return ComponentMatrixEntry(
        component_id=component_id,
        min_touch_target_dp=min_touch_target_dp,
        corner_radius_dp=corner_radius_dp,
        states=states,
    )


def get_originos7_component_state_matrix() -> dict[str, ComponentMatrixEntry]:
    """Return the 7-state Light/Dark matrix for all 8 core OriginOS 7 components."""
    light, dark = build_originos7_palettes()
    specs = [
        ("primary_button", 48, 999),
        ("switch", 48, 999),
        ("slider", 48, 999),
        ("text_field", 48, 14),
        ("chip", 48, 999),
        ("bento_card", 48, 24),
        ("bottom_sheet", 0, 28),
        ("dialog", 0, 28),
    ]
    return {
        cid: _build_7state_entry(cid, touch_dp, radius_dp, light, dark)
        for cid, touch_dp, radius_dp in specs
    }


def build_originos7_palettes() -> tuple[ColorPalette, ColorPalette]:
    """Build WCAG-verified OriginOS 7 Light (Light/Shadow Space) & Dark (Tiered Charcoal) palettes."""
    light_surface = "#FFFFFF"
    light_primary = ensure_contrast("#2B6CB0", light_surface, min_ratio=4.5)
    light_secondary = ensure_contrast("#0F8B6D", light_surface, min_ratio=4.5)
    light_tertiary = ensure_contrast("#C97A16", light_surface, min_ratio=4.5)
    light_text_primary = ensure_contrast("#141A24", light_surface, min_ratio=7.0)
    light_text_secondary = ensure_contrast("#4B5565", light_surface, min_ratio=4.5)
    light_muted = ensure_contrast("#6B7688", light_surface, min_ratio=3.2)

    light = ColorPalette(
        palette_id="originos7_spatial_light",
        family="OriginOS 7 Spatial",
        harmony="analogous",
        mode="light",
        primary=light_primary,
        secondary=light_secondary,
        tertiary=light_tertiary,
        background="#EFF3F9",
        surface=light_surface,
        surface_container="#E8F4F0",
        elevated_surface="#FFFFFF",
        outline="#E2E8F0",
        text_primary=light_text_primary,
        text_secondary=light_text_secondary,
        muted_text=light_muted,
        success=ensure_contrast("#0F8B6D", light_surface, min_ratio=4.5),
        warning=ensure_contrast("#C97A16", light_surface, min_ratio=4.5),
        error=ensure_contrast("#D94E5C", light_surface, min_ratio=4.5),
        info=light_primary,
        primary_contrast_ratio=round(contrast_ratio(light_primary, light_surface), 2),
        text_contrast_ratio=round(contrast_ratio(light_text_primary, light_surface), 2),
        wcag_aa_compliant=True,
    )

    dark_surface = "#1E232E"
    dark_primary = ensure_contrast("#6CA8FF", dark_surface, min_ratio=4.5)
    dark_secondary = ensure_contrast("#3DD5A5", dark_surface, min_ratio=4.5)
    dark_tertiary = ensure_contrast("#F2B25C", dark_surface, min_ratio=4.5)
    dark_text_primary = ensure_contrast("#F0F4F8", dark_surface, min_ratio=7.0)
    dark_text_secondary = ensure_contrast("#A9B4C4", dark_surface, min_ratio=4.5)
    dark_muted = ensure_contrast("#7D8899", dark_surface, min_ratio=3.2)

    dark = ColorPalette(
        palette_id="originos7_spatial_dark",
        family="OriginOS 7 Spatial",
        harmony="analogous",
        mode="dark",
        primary=dark_primary,
        secondary=dark_secondary,
        tertiary=dark_tertiary,
        background="#12151C",
        surface=dark_surface,
        surface_container="#18342E",
        elevated_surface="#252C3A",
        outline="#333B4D",
        text_primary=dark_text_primary,
        text_secondary=dark_text_secondary,
        muted_text=dark_muted,
        success=dark_secondary,
        warning=dark_tertiary,
        error=ensure_contrast("#F27B85", dark_surface, min_ratio=4.5),
        info=dark_primary,
        primary_contrast_ratio=round(contrast_ratio(dark_primary, dark_surface), 2),
        text_contrast_ratio=round(contrast_ratio(dark_text_primary, dark_surface), 2),
        wcag_aa_compliant=True,
    )
    return light, dark


def _core_visual_modules() -> dict[str, OriginOS7ModuleSpec]:
    """Return Color, Typography, Material, Geometry, and Iconography specs."""
    return {
        "COLOR_SYSTEM": OriginOS7ModuleSpec(
            module_id="COLOR_SYSTEM",
            provenance="HYBRID",
            principles=[
                "OBSERVED_ORIGIN7: Neutral-first 60-30-10 balance with soft tinted surfaces.",
                "ENGINEERED_ADAPTATION: L0-L3 Light/Shadow Space & Tiered Charcoal Depth; zero pure #000000/#FFFFFF.",
            ],
            tokens={
                "light_l0_canvas": "#EFF3F9",
                "light_l1_card": "#FFFFFF",
                "light_l2_hero": "#E8F4F0",
                "light_l3_island": "#161C26",
                "dark_l0_canvas": "#12151C",
                "dark_l1_card": "#1E232E",
                "dark_l2_hero": "#18342E",
                "dark_l3_island": "#0A0C10",
            },
            implementation_strategy="Map L0-L3 and semantic pairs to MaterialTheme.colorScheme in Color.kt.",
        ),
        "TYPOGRAPHY_SYSTEM": OriginOS7ModuleSpec(
            module_id="TYPOGRAPHY_SYSTEM",
            provenance="HYBRID",
            principles=[
                "OBSERVED_ORIGIN7: vivo Sans clean letterforms & strong heading-to-body weight hierarchy.",
                "ENGINEERED_ADAPTATION: Roboto/Plus Jakarta Sans fallback + tabular-nums for all currency/IMEI/GTIN metrics.",
            ],
            tokens={
                "primary_family": "vivo Sans / Plus Jakarta Sans / Roboto",
                "mono_family": "JetBrains Mono",
                "scale_sp": {"display": 34, "headline": 24, "title": 18, "body": 15, "label": 12},
                "tabular_numerals": True,
            },
            implementation_strategy="Define Typography in Type.kt with fontFeatureSettings = 'tnum' on numeric styles.",
        ),
        "MATERIAL_ENGINE": OriginOS7ModuleSpec(
            module_id="MATERIAL_ENGINE",
            provenance="HYBRID",
            principles=[
                "OBSERVED_ORIGIN7: Dynamic Translucent Material & Frosted Glass card layering.",
                "ENGINEERED_ADAPTATION: Realistic/Natural/Soft material tiers; RenderEffect blur restricted to floating chrome (API 31+).",
            ],
            tokens={
                "tiers": ["realistic_opaque_card", "natural_tinted_hero", "soft_translucent_dock"],
                "card_alpha_light": 0.86,
                "card_alpha_dark": 0.88,
                "floating_blur_dp": 24,
            },
            implementation_strategy="Use translucent tinted Surface + optional API 31+ RenderEffect on floating bars with solid fallback.",
        ),
        "GEOMETRY_SYSTEM": OriginOS7ModuleSpec(
            module_id="GEOMETRY_SYSTEM",
            provenance="ENGINEERED_ADAPTATION",
            principles=[
                "OBSERVED_ORIGIN7: Soft G2 continuous-curvature corners across cards, pills, and docks.",
                "ENGINEERED_ADAPTATION: Strict 4dp spacing grid, 48dp minimum interactive touch target, anti-starvation Row weights.",
            ],
            tokens={
                "base_unit_dp": 4,
                "radius_dp": {"small": 14, "card": 24, "dialog": 28, "pill": 999},
                "min_touch_target_dp": 48,
            },
            implementation_strategy="Encode RoundedCornerShape tokens in Shape.kt and enforce 48.dp touch bounds.",
        ),
        "ICONOGRAPHY_SYSTEM": OriginOS7ModuleSpec(
            module_id="ICONOGRAPHY_SYSTEM",
            provenance="ENGINEERED_ADAPTATION",
            principles=[
                "Uniform stroke weight (2dp) inside pastel soft-rounded icon wells.",
                "Icon-only controls always require explicit TalkBack contentDescription.",
            ],
            tokens={"grid_dp": 24, "stroke_dp": 2.0, "well_radius_dp": 14},
            implementation_strategy="Use Material Symbols / rounded vector icons paired with pastel well containers.",
        ),
    }


def _engineering_validation_modules(light: ColorPalette, dark: ColorPalette) -> dict[str, OriginOS7ModuleSpec]:
    """Return Lighting, Motion, Tokens, Compose, and Visual Validation specs."""
    return {
        "LIGHTING_ENGINE": OriginOS7ModuleSpec(
            module_id="LIGHTING_ENGINE",
            provenance="HYBRID",
            principles=[
                "OBSERVED_ORIGIN7: Subtle Dynamic Glow on selected/active interactive controls.",
                "ENGINEERED_ADAPTATION: Luminance step + 1dp specular white rim in Light Mode; subtle 10% rim in Dark Mode.",
            ],
            tokens={"light_rim_alpha": 1.0, "dark_rim_alpha": 0.10, "glow_restricted_to_active": True},
            implementation_strategy="Render 1.dp BorderStroke specular rim on elevated cards; avoid heavy drop shadows.",
        ),
        "MOTION_ENGINE": OriginOS7ModuleSpec(
            module_id="MOTION_ENGINE",
            provenance="HYBRID",
            principles=[
                "OBSERVED_ORIGIN7: Origin Smooth Engine interruptible spring physics.",
                "ENGINEERED_ADAPTATION: DampingRatio 0.82, Stiffness 420f, with instant reduced-motion fallback.",
            ],
            tokens={"spring_damping_ratio": 0.82, "spring_stiffness": 420.0, "reduced_motion_ms": 90},
            implementation_strategy="Use spring() specs in Motion.kt; touch gestures always interrupt in-flight transitions.",
        ),
        "DESIGN_TOKENS": OriginOS7ModuleSpec(
            module_id="DESIGN_TOKENS",
            provenance="ENGINEERED_ADAPTATION",
            principles=["Single-source-of-truth Light + Dark token bundle with WCAG AA+ verification."],
            tokens={"light_palette_id": light.palette_id, "dark_palette_id": dark.palette_id},
            implementation_strategy="Export via DTCG JSON and consume directly in Kotlin Compose theme generation.",
        ),
        "COMPOSE_IMPLEMENTATION": OriginOS7ModuleSpec(
            module_id="COMPOSE_IMPLEMENTATION",
            provenance="ENGINEERED_ADAPTATION",
            principles=["Zero @Suppress annotations; WindowInsets-aware dialogs/navigation; 5-state resilience."],
            tokens={"targets": ["Color.kt", "Type.kt", "Shape.kt", "Surface.kt", "Motion.kt"]},
            implementation_strategy="Compile into Android Jetpack Compose Material 3 theme package.",
        ),
        "VISUAL_VALIDATION": OriginOS7ModuleSpec(
            module_id="VISUAL_VALIDATION",
            provenance="ENGINEERED_ADAPTATION",
            principles=[
                "WCAG AA+ contrast >= 4.5:1 (7.0:1 primary text), 2.0x font scaling safety, and RMX3998 device checks.",
            ],
            tokens={"min_primary_contrast": 4.5, "min_text_contrast": 7.0, "font_scale_target": 2.0},
            implementation_strategy="Verify via 14-Layer UI Audit + headless Robolectric + physical device inspection.",
        ),
    }


def get_originos7_visual_foundation() -> OriginOS7VisualFoundation:
    """Return the complete 10-module OriginOS 7 Visual Foundation specification."""
    light, dark = build_originos7_palettes()
    modules = {
        **_core_visual_modules(),
        **_engineering_validation_modules(light, dark),
    }
    return OriginOS7VisualFoundation(
        light_palette=light,
        dark_palette=dark,
        modules=modules,
    )
