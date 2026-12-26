"""Design system package for UniUiDesigner 1.0."""

from ui_designer.design_system.color_engine import (
    apca_contrast,
    cie_tonal_palette,
    contrast_ratio,
    ensure_contrast,
    hex_to_cie_tone,
    meets_apca_body,
    meets_apca_large,
    relative_luminance,
)
from ui_designer.design_system.dtcg_codec import (
    DTCGDocument,
    DTCGToken,
    compile_dtcg_to_compose_kotlin,
    export_dtcg_json,
    parse_dtcg_json,
)
from ui_designer.design_system.smoothness_budget import (
    FramePacingResult,
    SmoothnessBudgetSpec,
    SmoothnessGateViolation,
    decide_loading_indicator,
    evaluate_frame_pacing,
    evaluate_pagination,
    evaluate_touch_feedback,
)

__all__ = [
    "DTCGDocument",
    "DTCGToken",
    "FramePacingResult",
    "SmoothnessBudgetSpec",
    "SmoothnessGateViolation",
    "apca_contrast",
    "cie_tonal_palette",
    "compile_dtcg_to_compose_kotlin",
    "contrast_ratio",
    "decide_loading_indicator",
    "ensure_contrast",
    "evaluate_frame_pacing",
    "evaluate_pagination",
    "evaluate_touch_feedback",
    "export_dtcg_json",
    "hex_to_cie_tone",
    "meets_apca_body",
    "meets_apca_large",
    "parse_dtcg_json",
    "relative_luminance",
]
