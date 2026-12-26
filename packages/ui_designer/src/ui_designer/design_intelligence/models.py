"""Typed Pydantic v2 Knowledge Contracts for UniUiDesigner Design Intelligence (`UDS-OVERNIGHT-2026-01`)."""

from __future__ import annotations

from enum import Enum
from typing import Dict, List, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictFloat, StrictInt, StrictStr


class DesignDirectionProfile(str, Enum):
    """Twelve distinct, rule-driven visual & architectural design directions."""

    PREMIUM_MINIMAL = "PREMIUM_MINIMAL"
    EXPRESSIVE_MODERN = "EXPRESSIVE_MODERN"
    ENTERPRISE_PRO = "ENTERPRISE_PRO"
    SOFT_DEPTH = "SOFT_DEPTH"
    GLASS_MODERN = "GLASS_MODERN"
    EDITORIAL = "EDITORIAL"
    DATA_DENSE = "DATA_DENSE"
    ORGANIC_MODERN = "ORGANIC_MODERN"
    COMMERCE_PREMIUM = "COMMERCE_PREMIUM"
    ACCESSIBILITY_FIRST = "ACCESSIBILITY_FIRST"
    NEO_BRUTALIST = "NEO_BRUTALIST"
    DARK_PROFESSIONAL = "DARK_PROFESSIONAL"


class DesignSource(BaseModel):
    """Provenance record for an external design system, UX study, or reference."""

    model_config = ConfigDict(extra="forbid")

    source_id: StrictStr
    name: StrictStr
    category: Literal[
        "official_design_system",
        "platform_guideline",
        "ux_research",
        "accessibility_standard",
        "color_science",
        "typography_standard",
        "product_pattern",
    ]
    url: StrictStr
    date_accessed: StrictStr = "2026-12-10"
    credibility_score: StrictFloat = Field(ge=0.0, le=1.0)
    key_takeaways: List[StrictStr] = Field(default_factory=list)


class DesignObservation(BaseModel):
    """Single source-backed design insight or empirical UX finding."""

    model_config = ConfigDict(extra="forbid")

    observation_id: StrictStr
    source_id: StrictStr
    topic: StrictStr
    finding: StrictStr
    why_it_works: StrictStr
    appropriate_for: List[StrictStr] = Field(default_factory=list)
    risks: List[StrictStr] = Field(default_factory=list)
    confidence: StrictFloat = Field(ge=0.0, le=1.0)


class VisualLanguage(BaseModel):
    """Structured visual language definition with rules and anti-patterns."""

    model_config = ConfigDict(extra="forbid")

    language_id: StrictStr
    profile: DesignDirectionProfile
    name: StrictStr
    category: Literal["minimal_editorial", "digital_expressive", "enterprise", "consumer_commerce", "specialized"]
    principles: List[StrictStr]
    suitable_domains: List[StrictStr]
    color_behavior: StrictStr
    typography_behavior: StrictStr
    layout_geometry: StrictStr
    surface_treatment: StrictStr
    component_style: StrictStr
    motion_behavior: StrictStr
    accessibility_risks: List[StrictStr]
    avoid_when: List[StrictStr]
    source_ids: List[StrictStr] = Field(default_factory=list)


class ColorPalette(BaseModel):
    """WCAG-validated structured color role palette."""

    model_config = ConfigDict(extra="forbid")

    palette_id: StrictStr
    family: StrictStr
    harmony: Literal["monochromatic", "analogous", "complementary", "split_complementary", "triadic", "neutral"]
    mode: Literal["light", "dark", "high_contrast"]
    primary: StrictStr
    secondary: StrictStr
    tertiary: StrictStr
    background: StrictStr
    surface: StrictStr
    surface_container: StrictStr
    elevated_surface: StrictStr
    outline: StrictStr
    text_primary: StrictStr
    text_secondary: StrictStr
    muted_text: StrictStr
    success: StrictStr
    warning: StrictStr
    error: StrictStr
    info: StrictStr
    primary_contrast_ratio: StrictFloat = Field(ge=1.0, le=21.0)
    text_contrast_ratio: StrictFloat = Field(ge=1.0, le=21.0)
    wcag_aa_compliant: StrictBool


class TypographyScale(BaseModel):
    """Reusable typographic scale with optical sizing and tabular numeral rules."""

    model_config = ConfigDict(extra="forbid")

    scale_id: StrictStr
    name: StrictStr
    font_family_primary: StrictStr
    font_family_mono: StrictStr
    display_sp: StrictInt
    headline_sp: StrictInt
    title_sp: StrictInt
    body_sp: StrictInt
    label_sp: StrictInt
    line_height_multiplier: StrictFloat
    tabular_numerals: StrictBool = True
    supports_devanagari_fallback: StrictBool = True
    suitable_directions: List[DesignDirectionProfile] = Field(default_factory=list)


class LayoutPattern(BaseModel):
    """Spatial grid, spacing rhythm, and composition pattern."""

    model_config = ConfigDict(extra="forbid")

    layout_id: StrictStr
    name: StrictStr
    base_unit_dp: StrictInt
    grid_columns_compact: StrictInt
    grid_columns_medium: StrictInt
    grid_columns_expanded: StrictInt
    density: Literal["spacious", "balanced", "compact", "high_density"]
    composition_type: Literal["single_column", "bento_grid", "master_detail", "editorial_split", "dense_table", "pos_split"]
    card_corner_radius_dp: StrictInt
    horizontal_margin_dp: StrictInt
    item_gap_dp: StrictInt
    source_ids: List[StrictStr] = Field(default_factory=list)


class ComponentPattern(BaseModel):
    """Reusable component anatomy, variants, states, and anti-patterns."""

    model_config = ConfigDict(extra="forbid")

    component_id: StrictStr
    category: Literal["navigation", "content", "input", "feedback", "interaction"]
    name: StrictStr
    purpose: StrictStr
    anatomy: List[StrictStr]
    variants: List[StrictStr]
    states: List[StrictStr]
    accessibility_requirements: List[StrictStr]
    anti_patterns: List[StrictStr]


class InteractionPattern(BaseModel):
    """Gesture, keyboard, and feedback interaction contract."""

    model_config = ConfigDict(extra="forbid")

    interaction_id: StrictStr
    trigger: StrictStr
    feedback_channel: Literal["visual", "haptic", "audio", "semantic_announcement"]
    latency_budget_ms: StrictInt
    accessibility_fallback: StrictStr


class MotionPattern(BaseModel):
    """Physics/easing motion token with reduced-motion fallback."""

    model_config = ConfigDict(extra="forbid")

    motion_id: StrictStr
    name: StrictStr
    trigger: StrictStr
    duration_ms: StrictInt
    easing: StrictStr
    interruptible: StrictBool = True
    reduced_motion_fallback: StrictStr


class FormFactorProfile(BaseModel):
    """Device-class density, grid, and navigation ergonomics."""

    model_config = ConfigDict(extra="forbid")

    form_factor_id: StrictStr
    device_class: Literal["mobile_compact", "mobile_foldable", "tablet", "desktop_web", "pos_kiosk", "wearable", "automotive"]
    min_width_dp: StrictInt
    max_width_dp: StrictInt
    navigation_pattern: StrictStr
    min_touch_target_dp: StrictInt
    density_cap: Literal["spacious", "balanced", "compact", "high_density"]
    input_methods: List[StrictStr]


class DesignPattern(BaseModel):
    """Cross-cutting reusable UX/UI pattern."""

    model_config = ConfigDict(extra="forbid")

    pattern_id: StrictStr
    domain: StrictStr
    name: StrictStr
    why_it_works: StrictStr
    when_to_use: List[StrictStr]
    when_to_avoid: List[StrictStr]
    source_ids: List[StrictStr] = Field(default_factory=list)
    confidence: StrictFloat = Field(ge=0.0, le=1.0)


class DesignQualityRule(BaseModel):
    """Measurable rule governing generated UI quality and accessibility."""

    model_config = ConfigDict(extra="forbid")

    rule_id: StrictStr
    category: Literal["contrast", "typography", "spacing", "touch_target", "hierarchy", "motion", "layout"]
    description: StrictStr
    threshold: StrictStr
    source_ids: List[StrictStr] = Field(default_factory=list)


class DesignEvidence(BaseModel):
    """Links a recommendation back to verified sources and rules."""

    model_config = ConfigDict(extra="forbid")

    source_ids: List[StrictStr]
    rule_ids: List[StrictStr]
    rationale: StrictStr


class DesignSystemProfile(BaseModel):
    """Complete synthesized design direction profile ready for UniUiDesigner."""

    model_config = ConfigDict(extra="forbid")

    profile: DesignDirectionProfile
    visual_language: VisualLanguage
    light_palette: ColorPalette
    dark_palette: ColorPalette
    typography: TypographyScale
    layout: LayoutPattern
    motion: MotionPattern


class DesignRecommendation(BaseModel):
    """Context-aware design direction recommendation with transparent reasoning."""

    model_config = ConfigDict(extra="forbid")

    rank: StrictInt = Field(ge=1)
    profile: DesignDirectionProfile
    fit_score: StrictFloat = Field(ge=0.0, le=1.0)
    system_profile: DesignSystemProfile
    reasoning: List[StrictStr]
    trade_offs: List[StrictStr]
    evidence: DesignEvidence
    metadata: Dict[StrictStr, StrictStr] = Field(default_factory=dict)
