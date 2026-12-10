"""Design system package for UniUiDesigner 1.0."""

from uniforge.ui_designer.design_system.color_engine import (
    contrast_ratio,
    ensure_contrast,
    relative_luminance,
)
from uniforge.ui_designer.design_system.smoothness_budget import (
    FramePacingResult,
    SmoothnessBudgetSpec,
    SmoothnessGateViolation,
    decide_loading_indicator,
    evaluate_frame_pacing,
    evaluate_pagination,
    evaluate_touch_feedback,
)

__all__ = [
    "FramePacingResult",
    "SmoothnessBudgetSpec",
    "SmoothnessGateViolation",
    "contrast_ratio",
    "decide_loading_indicator",
    "ensure_contrast",
    "evaluate_frame_pacing",
    "evaluate_pagination",
    "evaluate_touch_feedback",
    "relative_luminance",
]
