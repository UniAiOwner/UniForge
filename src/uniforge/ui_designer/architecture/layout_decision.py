"""P10.2: Adaptive Layout Decision Engine."""

from __future__ import annotations

from typing import List

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr

from uniforge.ui_designer.architecture.device_profile import (
    DeviceEnvironmentProfile,
    DisplayBand,
    FoldPosture,
    HingeType,
    WindowWidthClass,
)


class AdaptiveLayoutPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    screen_type: StrictStr
    width_class: WindowWidthClass
    strategy: StrictStr  # single_column | two_column | master_detail | hinge_split
    columns: StrictInt = Field(ge=1, le=3)
    max_content_width_dp: StrictInt = Field(ge=320, le=1440)
    navigation_mode: StrictStr  # bottom_bar | navigation_rail | navigation_drawer
    pane_mode: StrictStr  # single_pane | two_pane | hinge_split
    component_variant: StrictStr  # compact | standard | expanded
    horizontal_padding_dp: StrictInt = Field(ge=12, le=48)
    vertical_spacing_dp: StrictInt = Field(ge=8, le=32)
    hinge_aware_split: StrictBool = False
    hinge_gap_dp: StrictInt = Field(default=0, ge=0)
    scroll_required: StrictBool = True
    touch_target_dp: StrictInt = Field(ge=48, le=96)
    reduced_motion: StrictBool = False
    fallback_applied: StrictBool = False
    decision_rationale: List[str] = Field(default_factory=list)


class AdaptiveLayoutDecisionEngine:
    """Deterministic, explainable P10 layout intelligence engine."""

    def decide(self, screen_type: str, profile: DeviceEnvironmentProfile) -> AdaptiveLayoutPlan:
        wclass = profile.width_class
        font_scale = profile.accessibility.font_scale
        touch_dp = max(48, profile.accessibility.min_touch_target_dp)
        reasons: List[str] = [f"width_dp={profile.width_dp} -> {wclass.value}"]

        # Base window-class decision
        if wclass == WindowWidthClass.EXPANDED:
            strategy = "master_detail" if screen_type in {"search", "list", "form", "settings"} else "multi_column"
            columns = 2 if screen_type in {"form", "settings"} else 3
            max_width = 1040
            nav_mode = "navigation_rail"
            pane_mode = "two_pane"
            variant = "expanded"
            h_pad, v_space = 24, 16
        elif wclass == WindowWidthClass.MEDIUM:
            strategy = "two_column" if screen_type in {"dashboard", "list", "form"} else "single_column"
            columns = 2 if strategy == "two_column" else 1
            max_width = 720
            nav_mode = "navigation_rail"
            pane_mode = "single_pane"
            variant = "standard"
            h_pad, v_space = 20, 14
        else:
            strategy = "single_column"
            columns = 1
            max_width = 600
            nav_mode = "bottom_bar"
            pane_mode = "single_pane"
            variant = "compact"
            if profile.display_band == DisplayBand.COMPACT_NARROW:
                h_pad, v_space = 12, 10
                reasons.append("width_dp < 360 -> compact_narrow padding (12dp)")
            else:
                h_pad, v_space = 16, 12

        # Foldable separating/occluding hinge handling
        hinge_split = False
        hinge_gap = 0
        if (
            profile.fold_posture in {FoldPosture.HALF_OPEN_BOOK, FoldPosture.HALF_OPEN_TABLETOP}
            and profile.hinge_type in {HingeType.SEPARATING, HingeType.OCCLUDING}
        ):
            hinge_split = True
            hinge_gap = max(16, profile.hinge_width_dp)
            strategy = "hinge_split"
            pane_mode = "hinge_split"
            columns = max(2, columns)
            reasons.append(f"fold_posture={profile.fold_posture.value}, hinge={profile.hinge_type.value} -> hinge_split")

        # Accessibility-aware adaptation: large font scaling collapses columns to prevent clipping
        if font_scale >= 1.3 and columns > 1 and not hinge_split:
            columns = max(1, columns - 1)
            reasons.append(f"font_scale={font_scale} >= 1.3 -> reduced columns to {columns} to prevent clipping")

        fallback = False
        if wclass == WindowWidthClass.UNKNOWN or profile.fold_posture == FoldPosture.UNKNOWN:
            fallback = True
            reasons.append("Unknown device/posture attribute handled via safe fallback")

        return AdaptiveLayoutPlan(
            screen_type=screen_type,
            width_class=wclass,
            strategy=strategy,
            columns=columns,
            max_content_width_dp=max_width,
            navigation_mode=nav_mode,
            pane_mode=pane_mode,
            component_variant=variant,
            horizontal_padding_dp=h_pad,
            vertical_spacing_dp=v_space,
            hinge_aware_split=hinge_split,
            hinge_gap_dp=hinge_gap,
            scroll_required=True,
            touch_target_dp=touch_dp,
            reduced_motion=profile.accessibility.reduced_motion,
            fallback_applied=fallback,
            decision_rationale=reasons,
        )
