"""OriginOS 7 Interaction, Ergonomics, Morph/Blur, and Adaptive Workbench Specs (O7-T2..T5)."""

from __future__ import annotations

from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictFloat,
    StrictInt,
    StrictStr,
)

OriginIslandState = Literal["COMPACT", "EXPANDED", "ACTION_REQUIRED", "DISMISSED", "RETURN_TO_SOURCE"]

_ALLOWED_ISLAND_TRANSITIONS: dict[OriginIslandState, set[OriginIslandState]] = {
    "COMPACT": {"EXPANDED", "ACTION_REQUIRED", "DISMISSED"},
    "EXPANDED": {"COMPACT", "ACTION_REQUIRED", "RETURN_TO_SOURCE", "DISMISSED"},
    "ACTION_REQUIRED": {"EXPANDED", "RETURN_TO_SOURCE", "DISMISSED"},
    "RETURN_TO_SOURCE": {"COMPACT", "DISMISSED"},
    "DISMISSED": {"COMPACT"},
}


class OriginIslandSpec(BaseModel):
    """State-machine specification for Origin Island live contextual capsules (O7-T2)."""

    model_config = ConfigDict(extra="forbid")

    current_state: OriginIslandState = "COMPACT"
    min_action_target_dp: StrictInt = Field(default=48, ge=48)
    spring_duration_ms: StrictInt = Field(default=260, gt=0)
    talkback_live_region: StrictStr = "polite"

    def transition(self, next_state: OriginIslandState) -> OriginIslandSpec:
        """Return a new validated OriginIslandSpec or fail closed on invalid transition."""
        allowed = _ALLOWED_ISLAND_TRANSITIONS[self.current_state]
        if next_state not in allowed:
            raise ValueError(f"Invalid OriginIsland transition: {self.current_state} -> {next_state}")
        return self.model_copy(update={"current_state": next_state})


class ThumbZoneErgonomicsSpec(BaseModel):
    """One-handed thumb-zone reachability and WindowInsets safety contract (O7-T3)."""

    model_config = ConfigDict(extra="forbid")

    primary_action_zone_bottom_ratio: StrictFloat = Field(default=0.40, ge=0.25, le=0.50)
    glanceable_header_top_ratio: StrictFloat = Field(default=0.35, ge=0.20, le=0.45)
    min_touch_target_dp: StrictInt = Field(default=48, ge=48)
    requires_ime_padding: StrictBool = True
    requires_nav_bar_insets: StrictBool = True


def evaluate_thumb_zone_ergonomics(
    action_y_ratio_from_top: float,
    target_dp: int,
    has_nav_bar_insets: bool,
    has_ime_padding: bool,
) -> tuple[bool, list[str]]:
    """Verify whether a primary action satisfies OriginOS 7 thumb-zone and inset rules."""
    reasons: list[str] = []
    if action_y_ratio_from_top < 0.60:
        reasons.append("Primary action outside bottom 40% thumb-zone.")
    if target_dp < 48:
        reasons.append("Interactive touch target < 48dp.")
    if not has_nav_bar_insets:
        reasons.append("Missing navigationBarsPadding() inset guard.")
    if not has_ime_padding:
        reasons.append("Missing imePadding() inset guard.")
    return (len(reasons) == 0, reasons)


class MorphTransitionSpec(BaseModel):
    """Interruptible shared-element card morphing specification (O7-T4)."""

    model_config = ConfigDict(extra="forbid")

    transition_id: StrictStr
    spring_damping_ratio: StrictFloat = Field(default=0.82, ge=0.5, le=1.0)
    spring_stiffness: StrictFloat = Field(default=420.0, gt=100.0)
    gesture_interruptible: StrictBool = True
    reduced_motion_fallback_ms: StrictInt = Field(default=90, ge=0, le=150)


class ControlledBlurPolicy(BaseModel):
    """Performance-safe RenderEffect blur policy for floating chrome only (O7-T4)."""

    model_config = ConfigDict(extra="forbid")

    surface_role: Literal["floating_dock", "dialog", "modal_sheet", "scrolling_card"]
    min_api_level: StrictInt = 31
    blur_radius_dp: StrictInt = Field(ge=0)
    reduce_transparency_solid_fallback: StrictBool = True


def get_originos7_morph_and_blur_specs() -> tuple[list[MorphTransitionSpec], list[ControlledBlurPolicy]]:
    """Return canonical OriginOS 7 morph transitions and performance-safe blur policies."""
    morphs = [
        MorphTransitionSpec(transition_id="card_to_detail_morph"),
        MorphTransitionSpec(transition_id="island_expand_morph", spring_stiffness=460.0),
        MorphTransitionSpec(transition_id="sheet_rise_morph", spring_damping_ratio=0.85, spring_stiffness=380.0),
    ]
    blurs = [
        ControlledBlurPolicy(surface_role="floating_dock", blur_radius_dp=24),
        ControlledBlurPolicy(surface_role="dialog", blur_radius_dp=20),
        ControlledBlurPolicy(surface_role="modal_sheet", blur_radius_dp=24),
        ControlledBlurPolicy(surface_role="scrolling_card", blur_radius_dp=0),
    ]
    return morphs, blurs


class WorkbenchLayoutSpec(BaseModel):
    """Adaptive multi-pane Origin Workbench specification across form factors (O7-T5)."""

    model_config = ConfigDict(extra="forbid")

    form_factor: Literal["compact", "medium", "expanded", "desktop"]
    min_width_dp: StrictInt
    pane_count: StrictInt = Field(ge=1, le=3)
    pane_ratios: list[StrictFloat]
    navigation_chrome: Literal["bottom_bar", "navigation_rail", "persistent_drawer"]
    grid_columns: StrictInt
    hinge_gap_dp: StrictInt = Field(default=16, ge=0)
    enforce_row_anti_starvation: StrictBool = True


def get_originos7_workbench_profiles() -> list[WorkbenchLayoutSpec]:
    """Return adaptive Origin Workbench layouts from compact phone to desktop."""
    return [
        WorkbenchLayoutSpec(
            form_factor="compact",
            min_width_dp=320,
            pane_count=1,
            pane_ratios=[1.0],
            navigation_chrome="bottom_bar",
            grid_columns=4,
            hinge_gap_dp=0,
        ),
        WorkbenchLayoutSpec(
            form_factor="medium",
            min_width_dp=600,
            pane_count=2,
            pane_ratios=[0.45, 0.55],
            navigation_chrome="navigation_rail",
            grid_columns=8,
            hinge_gap_dp=16,
        ),
        WorkbenchLayoutSpec(
            form_factor="expanded",
            min_width_dp=840,
            pane_count=2,
            pane_ratios=[0.40, 0.60],
            navigation_chrome="navigation_rail",
            grid_columns=12,
            hinge_gap_dp=16,
        ),
        WorkbenchLayoutSpec(
            form_factor="desktop",
            min_width_dp=1200,
            pane_count=3,
            pane_ratios=[0.24, 0.42, 0.34],
            navigation_chrome="persistent_drawer",
            grid_columns=12,
            hinge_gap_dp=20,
        ),
    ]
