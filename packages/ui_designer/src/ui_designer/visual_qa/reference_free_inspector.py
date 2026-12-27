"""Gate 5 Reference-Free Visual Inspector, Keyed Baselines & Law ACC-001 AST Guard."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from pydantic import BaseModel, Field

from ui_designer.design_system.color_engine import apca_contrast, contrast_ratio

_FLOAT_CURRENCY_RE = re.compile(
    r"\b(?:price|amount|total|cost|dp|mop|nls|paise|rupees|balance|tax|gst|discount)\w*\s*:\s*(?:Float|Double)\b"
)


class SemanticBox(BaseModel):
    """Rendered UI element bounding box in dp for reference-free visual QA."""

    node_id: str
    role: str = "widget"
    text: str = ""
    left_dp: float
    top_dp: float
    right_dp: float
    bottom_dp: float
    container_right_dp: Optional[float] = None
    container_bottom_dp: Optional[float] = None
    interactive: bool = False
    bottom_pinned: bool = False
    viewport_height_dp: float = 800.0
    fg_hex: Optional[str] = None
    bg_hex: Optional[str] = None
    is_large_text: bool = False


class ReferenceFreeQAReport(BaseModel):
    passed: bool
    overlap_count: int = 0
    clipped_text_count: int = 0
    sub_48dp_count: int = 0
    bottom_margin_violations: int = 0
    contrast_violations: int = 0
    currency_float_violations: int = 0
    violations: List[str] = Field(default_factory=list)


def build_baseline_key(
    *,
    route: str,
    style_pack_id: str,
    width_dp: int,
    font_scale: float,
    theme_mode: str,
    rtl: bool,
    ui_state: str,
) -> str:
    """Deterministic multi-style baseline key preventing cross-style false passes."""
    clean_route = route.strip("/").replace("/", "_") or "root"
    dir_tag = "rtl" if rtl else "ltr"
    return f"{clean_route}__{style_pack_id}__w{width_dp}__fs{font_scale:.1f}__{theme_mode}__{dir_tag}__{ui_state}"


def check_law_acc_001_kotlin(kotlin_source: str) -> List[str]:
    """Gate 2 Law ACC-001 guard: reject Float/Double currency parameters."""
    violations: List[str] = []
    for idx, line in enumerate(kotlin_source.splitlines(), start=1):
        m = _FLOAT_CURRENCY_RE.search(line)
        if m:
            violations.append(f"LAW_ACC_001_VIOLATION: line {idx} uses Float/Double for currency '{m.group(0)}'")
    return violations


def inspect_layout_bounds(
    boxes: Sequence[SemanticBox],
    *,
    min_touch_dp: float = 48.0,
    min_bottom_clearance_dp: float = 44.0,
    kotlin_sources: Sequence[str] = (),
) -> ReferenceFreeQAReport:
    """Enforce overlap==0, clipped==0, hitbox>=48dp, bottom clearance>=44dp, APCA/WCAG, & Law ACC-001."""
    violations: List[str] = []
    overlaps = 0
    clipped = 0
    sub_48 = 0
    bottom_viols = 0
    contrast_viols = 0

    for i, a in enumerate(boxes):
        w = max(0.0, a.right_dp - a.left_dp)
        h = max(0.0, a.bottom_dp - a.top_dp)
        if a.interactive and (w < min_touch_dp or h < min_touch_dp):
            sub_48 += 1
            violations.append(f"SUB_48DP_HITBOX: '{a.node_id}' is {w:.1f}x{h:.1f}dp (< {min_touch_dp}dp)")

        if a.text and a.container_right_dp is not None and a.right_dp > a.container_right_dp + 0.5:
            clipped += 1
            violations.append(f"CLIPPED_TEXT_X: '{a.node_id}' right={a.right_dp} > container={a.container_right_dp}")
        if a.text and a.container_bottom_dp is not None and a.bottom_dp > a.container_bottom_dp + 0.5:
            clipped += 1
            violations.append(f"CLIPPED_TEXT_Y: '{a.node_id}' bottom={a.bottom_dp} > container={a.container_bottom_dp}")

        if a.bottom_pinned:
            clearance = a.viewport_height_dp - a.bottom_dp
            if clearance < min_bottom_clearance_dp:
                bottom_viols += 1
                violations.append(
                    f"BOTTOM_NAV_CLEARANCE: '{a.node_id}' clearance={clearance:.1f}dp < {min_bottom_clearance_dp}dp"
                )

        if a.fg_hex and a.bg_hex:
            lc = abs(apca_contrast(a.fg_hex, a.bg_hex))
            min_lc = 45.0 if a.is_large_text else 60.0
            wcag = contrast_ratio(a.fg_hex, a.bg_hex)
            if lc < min_lc or wcag < (3.0 if a.is_large_text else 4.5):
                contrast_viols += 1
                violations.append(
                    f"CONTRAST_FAIL: '{a.node_id}' APCA={lc:.1f} (min {min_lc}), WCAG={wcag:.2f}:1"
                )

        for b in boxes[i + 1 :]:
            ix = max(0.0, min(a.right_dp, b.right_dp) - max(a.left_dp, b.left_dp))
            iy = max(0.0, min(a.bottom_dp, b.bottom_dp) - max(a.top_dp, b.top_dp))
            if ix * iy > 1.0:
                overlaps += 1
                violations.append(f"SIBLING_OVERLAP: '{a.node_id}' overlaps '{b.node_id}' ({ix * iy:.1f}dp^2)")

    acc_viols: List[str] = []
    for src in kotlin_sources:
        acc_viols.extend(check_law_acc_001_kotlin(src))
    violations.extend(acc_viols)

    return ReferenceFreeQAReport(
        passed=len(violations) == 0,
        overlap_count=overlaps,
        clipped_text_count=clipped,
        sub_48dp_count=sub_48,
        bottom_margin_violations=bottom_viols,
        contrast_violations=contrast_viols,
        currency_float_violations=len(acc_viols),
        violations=violations,
    )


def write_ui_qa_proof(
    repo_root: Path,
    *,
    style_pack_id: str,
    report: ReferenceFreeQAReport,
    gates: Dict[str, str],
) -> Path:
    """Persist machine-readable `.unigov/ui_qa_proof.json` for release gating."""
    proof_path = Path(repo_root).resolve() / ".unigov" / "ui_qa_proof.json"
    proof_path.parent.mkdir(parents=True, exist_ok=True)
    payload: Dict[str, Any] = {
        "status": "PASS" if report.passed else "FAIL",
        "style_pack_id": style_pack_id,
        "gates": gates,
        "report": report.model_dump(),
        "verified_at": datetime.now(timezone.utc).isoformat(),
    }
    proof_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return proof_path
