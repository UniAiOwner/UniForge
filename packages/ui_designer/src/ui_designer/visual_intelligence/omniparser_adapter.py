"""
Microsoft OmniParser (v2) DPI-Aware Visual Grounding Adapter.
Probes local OmniParser availability honestly (AVAILABLE vs UNAVAILABLE) and
normalizes OmniParser pixel detections into DPI-accurate dp UI elements with
48dp touch-target compliance checks.
"""

from __future__ import annotations

import importlib.util
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class OmniParserState(str, Enum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"


class OmniParserProbe(BaseModel):
    state: OmniParserState
    package_installed: bool = False
    weights_dir: Optional[str] = None
    reason: str = ""


class ParsedUIElement(BaseModel):
    element_id: str
    element_type: str
    label: str = ""
    interactivity: bool = False
    bbox_px: List[float]
    width_dp: float
    height_dp: float
    meets_48dp_touch: bool = True


class OmniParserScreenMap(BaseModel):
    image_width_px: int
    image_height_px: int
    dpi: float
    elements: List[ParsedUIElement] = Field(default_factory=list)
    sub_48dp_interactive_ids: List[str] = Field(default_factory=list)


def probe_omniparser(weights_dir: Optional[Path] = None) -> OmniParserProbe:
    """Honest runtime probe for OmniParser package & local model weights."""
    pkg_ok = importlib.util.find_spec("omniparser") is not None
    w_ok = bool(weights_dir and weights_dir.is_dir())
    if pkg_ok and (weights_dir is None or w_ok):
        return OmniParserProbe(
            state=OmniParserState.AVAILABLE,
            package_installed=True,
            weights_dir=str(weights_dir) if weights_dir else None,
        )
    reasons = []
    if not pkg_ok:
        reasons.append("python package 'omniparser' not installed")
    if weights_dir is not None and not w_ok:
        reasons.append(f"weights directory missing: {weights_dir}")
    return OmniParserProbe(
        state=OmniParserState.UNAVAILABLE,
        package_installed=pkg_ok,
        weights_dir=str(weights_dir) if w_ok else None,
        reason="; ".join(reasons) or "OmniParser unavailable",
    )


def parse_omniparser_detections(
    raw_elements: List[Dict[str, Any]],
    image_width_px: int = 1080,
    image_height_px: int = 2400,
    dpi: float = 420.0,
) -> OmniParserScreenMap:
    """
    Converts OmniParser detections (`bbox`: [x1, y1, x2, y2] normalized [0..1] or px)
    into DPI-scaled dp dimensions and flags interactive elements < 48x48dp.
    """
    if dpi <= 0 or image_width_px <= 0 or image_height_px <= 0:
        raise ValueError("image dimensions and dpi must be positive")

    scale = 160.0 / dpi
    parsed: List[ParsedUIElement] = []
    sub_48_ids: List[str] = []

    for idx, raw in enumerate(raw_elements):
        bbox = raw.get("bbox") or [0.0, 0.0, 0.0, 0.0]
        if len(bbox) != 4:
            continue
        x1, y1, x2, y2 = [float(v) for v in bbox]
        # Auto-detect normalized [0..1] coordinates vs pixel coordinates
        if max(abs(x1), abs(y1), abs(x2), abs(y2)) <= 1.0:
            x1 *= image_width_px
            x2 *= image_width_px
            y1 *= image_height_px
            y2 *= image_height_px

        w_px = max(0.0, x2 - x1)
        h_px = max(0.0, y2 - y1)
        w_dp = round(w_px * scale, 2)
        h_dp = round(h_px * scale, 2)
        interactive = bool(raw.get("interactivity", False))
        meets_48 = (not interactive) or (w_dp >= 48.0 and h_dp >= 48.0)
        el_id = str(raw.get("id") or f"el-{idx}")
        if not meets_48:
            sub_48_ids.append(el_id)

        parsed.append(
            ParsedUIElement(
                element_id=el_id,
                element_type=str(raw.get("type", "icon")),
                label=str(raw.get("content", "")),
                interactivity=interactive,
                bbox_px=[round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)],
                width_dp=w_dp,
                height_dp=h_dp,
                meets_48dp_touch=meets_48,
            )
        )

    return OmniParserScreenMap(
        image_width_px=image_width_px,
        image_height_px=image_height_px,
        dpi=dpi,
        elements=parsed,
        sub_48dp_interactive_ids=sub_48_ids,
    )
