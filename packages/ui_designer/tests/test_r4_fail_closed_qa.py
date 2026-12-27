"""Phase R4 Tests: 100% Deterministic Fail-Closed QA, Masked Pixel APCA & 18-Case Covering Array."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import pytest
from PIL import Image, ImageDraw

from ui_designer.autonomous.models import (
    ApplicationBrief,
    AutonomyLevel,
)
from ui_designer.autonomous.visual_feedback import VisualFeedbackController
from ui_designer.core.designer import UniUiDesigner
from ui_designer.core.models import TargetPlatform
from ui_designer.design_intelligence.style_gate import (
    ProjectStyleContract,
    StyleLockMissingError,
    StylePackId,
    save_style_lock,
)
from ui_designer.verification.orchestrator import P5RuntimeOrchestrator
from ui_designer.visual_qa import (
    QAProofError,
    SemanticBox,
    apca_contrast,
    build_baseline_key,
    inspect_layout_bounds,
    sample_rendered_region_apca,
    verify_ui_qa_proof,
    write_ui_qa_proof,
)

# 18-case orthogonal covering array:
# 6 style packs x 3 widths (360, 412, 840dp) x font_scale (1.0, 2.0) x theme (light, dark)
# x direction (LTR, RTL) x a11y_floor (aa_48dp, aaa_52dp, budget_no_blur) x 6 FSM states
_COVERING_ARRAY_18: List[Dict[str, Any]] = [
    {"pack": StylePackId.BENTO_GRID, "width_dp": 360, "font_scale": 1.0, "theme": "light", "rtl": False, "a11y": "aa_48dp", "fsm": "content"},
    {"pack": StylePackId.BENTO_GRID, "width_dp": 412, "font_scale": 2.0, "theme": "dark", "rtl": True, "a11y": "aaa_52dp", "fsm": "loading"},
    {"pack": StylePackId.BENTO_GRID, "width_dp": 840, "font_scale": 2.0, "theme": "light", "rtl": False, "a11y": "budget_no_blur", "fsm": "empty"},
    {"pack": StylePackId.TACTILE_25D, "width_dp": 360, "font_scale": 2.0, "theme": "dark", "rtl": False, "a11y": "aaa_52dp", "fsm": "error"},
    {"pack": StylePackId.TACTILE_25D, "width_dp": 412, "font_scale": 1.0, "theme": "light", "rtl": True, "a11y": "budget_no_blur", "fsm": "offline"},
    {"pack": StylePackId.TACTILE_25D, "width_dp": 840, "font_scale": 2.0, "theme": "dark", "rtl": True, "a11y": "aa_48dp", "fsm": "permission_denied"},
    {"pack": StylePackId.LIQUID_GLASS, "width_dp": 360, "font_scale": 2.0, "theme": "light", "rtl": True, "a11y": "budget_no_blur", "fsm": "loading"},
    {"pack": StylePackId.LIQUID_GLASS, "width_dp": 412, "font_scale": 2.0, "theme": "dark", "rtl": False, "a11y": "aa_48dp", "fsm": "content"},
    {"pack": StylePackId.LIQUID_GLASS, "width_dp": 840, "font_scale": 1.0, "theme": "light", "rtl": True, "a11y": "aaa_52dp", "fsm": "error"},
    {"pack": StylePackId.MINIMAL_EDITORIAL, "width_dp": 360, "font_scale": 1.0, "theme": "dark", "rtl": True, "a11y": "aa_48dp", "fsm": "empty"},
    {"pack": StylePackId.MINIMAL_EDITORIAL, "width_dp": 412, "font_scale": 2.0, "theme": "light", "rtl": False, "a11y": "aaa_52dp", "fsm": "offline"},
    {"pack": StylePackId.MINIMAL_EDITORIAL, "width_dp": 840, "font_scale": 2.0, "theme": "dark", "rtl": False, "a11y": "budget_no_blur", "fsm": "content"},
    {"pack": StylePackId.NEO_BRUTALIST, "width_dp": 360, "font_scale": 2.0, "theme": "light", "rtl": False, "a11y": "aaa_52dp", "fsm": "permission_denied"},
    {"pack": StylePackId.NEO_BRUTALIST, "width_dp": 412, "font_scale": 1.0, "theme": "dark", "rtl": True, "a11y": "budget_no_blur", "fsm": "content"},
    {"pack": StylePackId.NEO_BRUTALIST, "width_dp": 840, "font_scale": 2.0, "theme": "light", "rtl": True, "a11y": "aa_48dp", "fsm": "loading"},
    {"pack": StylePackId.M3_EXPRESSIVE, "width_dp": 360, "font_scale": 2.0, "theme": "dark", "rtl": False, "a11y": "budget_no_blur", "fsm": "offline"},
    {"pack": StylePackId.M3_EXPRESSIVE, "width_dp": 412, "font_scale": 2.0, "theme": "light", "rtl": True, "a11y": "aa_48dp", "fsm": "error"},
    {"pack": StylePackId.M3_EXPRESSIVE, "width_dp": 840, "font_scale": 1.0, "theme": "dark", "rtl": False, "a11y": "aaa_52dp", "fsm": "empty"},
]


def _render_synthetic_box_png(
    out_path: Path,
    *,
    width_dp: int,
    height_dp: int,
    bg_rgb: Tuple[int, int, int],
    fg_rgb: Tuple[int, int, int],
    boxes: List[SemanticBox],
) -> Path:
    img = Image.new("RGB", (width_dp, height_dp), bg_rgb)
    draw = ImageDraw.Draw(img)
    for box in boxes:
        x1, y1 = int(box.left_dp), int(box.top_dp)
        x2, y2 = int(box.right_dp), int(box.bottom_dp)
        draw.rectangle((x1, y1, x2, y2), fill=bg_rgb)
        # Draw simulated glyph strokes inside the box
        draw.rectangle((x1 + 8, y1 + 10, max(x1 + 12, x2 - 8), y1 + 18), fill=fg_rgb)
        if y2 - y1 >= 36:
            draw.rectangle((x1 + 8, y1 + 24, max(x1 + 12, x2 - 16), y1 + 32), fill=fg_rgb)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG")
    return out_path


def _build_sample_contract(tmp_path: Path):
    designer = UniUiDesigner()
    ctx = designer.build_product_context(
        "Offline POS billing and inventory workspace",
        project_name="UniPosR4",
        platforms=[TargetPlatform.ANDROID],
    )
    ds = designer.generate_design_system(ctx)
    bundle = designer.compose(ctx, ds)
    return bundle.contracts[0]


def test_r4_apca_contrast_srgb_and_masked_pixel_sampling(tmp_path: Path) -> None:
    # Body text: dark on light (>= 60) and light on dark (|Lc| >= 60)
    assert apca_contrast((15, 23, 42), (248, 250, 252)) >= 60.0
    assert abs(apca_contrast(np.array([248, 250, 252]), np.array([15, 23, 42]))) >= 60.0
    # Low-contrast pair (< 45)
    assert abs(apca_contrast((130, 136, 144), (148, 163, 184))) < 45.0

    boxes = [
        SemanticBox(
            node_id="header_title",
            text="Inventory",
            left_dp=16.0,
            top_dp=16.0,
            right_dp=240.0,
            bottom_dp=64.0,
            is_large_text=True,
        ),
        SemanticBox(
            node_id="body_row",
            text="Item total",
            left_dp=16.0,
            top_dp=80.0,
            right_dp=240.0,
            bottom_dp=132.0,
            interactive=True,
        ),
    ]
    good_png = _render_synthetic_box_png(
        tmp_path / "good.png",
        width_dp=360,
        height_dp=800,
        bg_rgb=(248, 250, 252),
        fg_rgb=(15, 23, 42),
        boxes=boxes,
    )
    res_good = sample_rendered_region_apca(good_png, boxes)
    assert len(res_good) == 2
    assert all(r.passed and r.abs_lc >= 60.0 for r in res_good)


@pytest.mark.parametrize("case", _COVERING_ARRAY_18, ids=lambda c: f"{c['pack'].value}-w{c['width_dp']}-{c['theme']}-{c['a11y']}-{c['fsm']}")
def test_r4_18_case_orthogonal_covering_array(tmp_path: Path, case: Dict[str, Any]) -> None:
    assert len(_COVERING_ARRAY_18) == 18
    save_style_lock(
        tmp_path,
        ProjectStyleContract(
            project_name="UniPosR4",
            style_pack_id=case["pack"],
            a11y_floor=case["a11y"],
        ),
    )
    is_dark = case["theme"] == "dark"
    bg_rgb = (15, 23, 42) if is_dark else (248, 250, 252)
    fg_rgb = (248, 250, 252) if is_dark else (15, 23, 42)
    fg_hex = "#F8FAFC" if is_dark else "#0F172A"
    bg_hex = "#0F172A" if is_dark else "#F8FAFC"

    w_dp = int(case["width_dp"])
    is_budget = case["a11y"] == "budget_no_blur"
    boxes = [
        SemanticBox(
            node_id="title_header",
            text=f"State:{case['fsm']}",
            left_dp=16.0,
            top_dp=16.0,
            right_dp=float(w_dp - 16),
            bottom_dp=72.0,
            container_right_dp=float(w_dp),
            container_bottom_dp=800.0,
            fg_hex=fg_hex,
            bg_hex=bg_hex,
            is_large_text=True,
            surface_alpha=1.0,
            blur_dp=0.0,
        ),
        SemanticBox(
            node_id="primary_cta",
            text="Confirm",
            left_dp=16.0,
            top_dp=680.0,
            right_dp=float(w_dp - 16),
            bottom_dp=740.0,
            container_right_dp=float(w_dp),
            container_bottom_dp=800.0,
            interactive=True,
            bottom_pinned=True,
            viewport_height_dp=800.0,
            fg_hex=fg_hex,
            bg_hex=bg_hex,
            surface_alpha=1.0,
            blur_dp=0.0,
        ),
    ]
    png_path = _render_synthetic_box_png(
        tmp_path / "render.png",
        width_dp=w_dp,
        height_dp=800,
        bg_rgb=bg_rgb,
        fg_rgb=fg_rgb,
        boxes=boxes,
    )
    report = inspect_layout_bounds(
        boxes,
        kotlin_sources=["fun BillLine(totalPaise: Long) = totalPaise"],
        budget_no_blur=is_budget,
        rendered_image=png_path,
    )
    assert report.passed is True, f"Violations: {report.violations}"

    key = build_baseline_key(
        route="billing",
        style_pack_id=case["pack"].value,
        width_dp=w_dp,
        font_scale=float(case["font_scale"]),
        theme_mode=case["theme"],
        rtl=bool(case["rtl"]),
        ui_state=case["fsm"],
    )
    assert case["pack"].value in key

    img_sha = hashlib.sha256(png_path.read_bytes()).hexdigest()
    write_ui_qa_proof(
        tmp_path,
        style_pack_id=case["pack"].value,
        report=report,
        gates={"gate1": "PASS", "gate2": "PASS", "gate5": "PASS"},
        artifact_sha256=img_sha,
    )
    proof = verify_ui_qa_proof(tmp_path, expected_artifact_sha256=img_sha)
    assert proof["verdict"] == "PASS"


def test_r4_covering_array_produces_18_unique_baseline_keys() -> None:
    keys = {
        build_baseline_key(
            route="billing",
            style_pack_id=c["pack"].value,
            width_dp=c["width_dp"],
            font_scale=c["font_scale"],
            theme_mode=c["theme"],
            rtl=c["rtl"],
            ui_state=c["fsm"],
        )
        for c in _COVERING_ARRAY_18
    }
    assert len(keys) == 18


# --- 5 Mandatory Negative Controls ---


def test_r4_negative_control_1_missing_style_lock_raises(tmp_path: Path) -> None:
    """Negative Control 1: Missing `.unigov/ui_style_lock.json` -> StyleLockMissingError."""
    contract = _build_sample_contract(tmp_path)
    orch = P5RuntimeOrchestrator()
    with pytest.raises(StyleLockMissingError):
        orch.verify(contract, tmp_path, require_style_lock=True)

    plan = UniUiDesigner().plan_application_from_brief(
        ApplicationBrief(
            app_name="UniPosR4",
            package_name="com.uniforge.uniposr4",
            purpose="Retail POS",
            screen_names=["Home"],
        )
    )
    with pytest.raises(StyleLockMissingError):
        VisualFeedbackController().run_feedback_loop(
            tmp_path,
            plan,
            autonomy_level=AutonomyLevel.LEVEL_2_GENERATE,
            require_qa_proof=True,
        )


def test_r4_negative_control_2_float_currency_blocks_qa_proof(tmp_path: Path) -> None:
    """Negative Control 2: Float/Double currency -> Law ACC-001 failure & QA proof BLOCKED."""
    save_style_lock(tmp_path, ProjectStyleContract(project_name="UniPosR4"))
    kt_dir = tmp_path / "app" / "src" / "main" / "kotlin"
    kt_dir.mkdir(parents=True, exist_ok=True)
    (kt_dir / "InvoiceMath.kt").write_text("fun calcTotal(pricePaise: Double): Double = pricePaise", encoding="utf-8")

    contract = _build_sample_contract(tmp_path)
    orch = P5RuntimeOrchestrator()
    with pytest.raises(QAProofError, match="BLOCKED"):
        orch.verify(contract, tmp_path, require_style_lock=True, require_qa_proof=True)

    proof = json.loads((tmp_path / ".unigov" / "ui_qa_proof.json").read_text(encoding="utf-8"))
    assert proof["verdict"] == "BLOCKED"
    assert proof["report"]["currency_float_violations"] >= 1


def test_r4_negative_control_3_masked_pixel_apca_below_45_blocks_qa_proof(tmp_path: Path) -> None:
    """Negative Control 3: Masked pixel APCA |Lc| < 45 text contrast -> QA proof BLOCKED."""
    save_style_lock(tmp_path, ProjectStyleContract(project_name="UniPosR4"))
    low_contrast_box = [
        SemanticBox(
            node_id="faint_label",
            text="Low Contrast",
            left_dp=16.0,
            top_dp=16.0,
            right_dp=240.0,
            bottom_dp=80.0,
            interactive=True,
        )
    ]
    bad_png = _render_synthetic_box_png(
        tmp_path / "low_contrast.png",
        width_dp=360,
        height_dp=800,
        bg_rgb=(148, 163, 184),
        fg_rgb=(128, 138, 152),
        boxes=low_contrast_box,
    )
    sampled = sample_rendered_region_apca(bad_png, low_contrast_box)
    assert sampled[0].abs_lc < 45.0
    assert sampled[0].passed is False

    contract = _build_sample_contract(tmp_path)
    with pytest.raises(QAProofError, match="BLOCKED"):
        P5RuntimeOrchestrator().verify(
            contract,
            tmp_path,
            require_style_lock=True,
            require_qa_proof=True,
            semantic_boxes=low_contrast_box,
            rendered_image=bad_png,
        )

    proof = json.loads((tmp_path / ".unigov" / "ui_qa_proof.json").read_text(encoding="utf-8"))
    assert proof["verdict"] == "BLOCKED"
    assert proof["report"]["masked_apca_violations"] == 1


def test_r4_negative_control_4_small_hitbox_and_bottom_clearance_blocks_qa_proof(tmp_path: Path) -> None:
    """Negative Control 4: < 48dp hitbox or < 44dp bottom nav clearance -> QA proof BLOCKED."""
    save_style_lock(tmp_path, ProjectStyleContract(project_name="UniPosR4"))
    bad_boxes = [
        SemanticBox(
            node_id="tiny_btn",
            left_dp=16.0,
            top_dp=16.0,
            right_dp=56.0,
            bottom_dp=52.0,
            interactive=True,
        ),
        SemanticBox(
            node_id="bottom_cta",
            left_dp=16.0,
            top_dp=720.0,
            right_dp=300.0,
            bottom_dp=780.0,
            interactive=True,
            bottom_pinned=True,
            viewport_height_dp=800.0,
        ),
    ]
    contract = _build_sample_contract(tmp_path)
    with pytest.raises(QAProofError, match="BLOCKED"):
        P5RuntimeOrchestrator().verify(
            contract,
            tmp_path,
            require_style_lock=True,
            require_qa_proof=True,
            semantic_boxes=bad_boxes,
        )

    proof = json.loads((tmp_path / ".unigov" / "ui_qa_proof.json").read_text(encoding="utf-8"))
    assert proof["verdict"] == "BLOCKED"
    assert proof["report"]["sub_48dp_count"] == 1
    assert proof["report"]["bottom_margin_violations"] == 1


def test_r4_negative_control_5_budget_no_blur_transparency_collapse_blocks_qa_proof(tmp_path: Path) -> None:
    """Negative Control 5: `budget_no_blur` low-opacity transparency collapse -> QA proof BLOCKED."""
    save_style_lock(
        tmp_path,
        ProjectStyleContract(
            project_name="UniPosR4",
            style_pack_id=StylePackId.LIQUID_GLASS,
            a11y_floor="budget_no_blur",
        ),
    )
    collapsed_boxes = [
        SemanticBox(
            node_id="glass_sheet",
            left_dp=16.0,
            top_dp=16.0,
            right_dp=300.0,
            bottom_dp=120.0,
            interactive=True,
            surface_alpha=0.25,
            blur_dp=0.0,
        )
    ]
    contract = _build_sample_contract(tmp_path)
    with pytest.raises(QAProofError, match="BLOCKED"):
        P5RuntimeOrchestrator().verify(
            contract,
            tmp_path,
            require_style_lock=True,
            require_qa_proof=True,
            semantic_boxes=collapsed_boxes,
        )

    proof = json.loads((tmp_path / ".unigov" / "ui_qa_proof.json").read_text(encoding="utf-8"))
    assert proof["verdict"] == "BLOCKED"
    assert proof["report"]["transparency_collapse_violations"] == 1


def test_r4_visual_feedback_strict_qa_proof_enforces_sha256_and_verdict(tmp_path: Path) -> None:
    save_style_lock(tmp_path, ProjectStyleContract(project_name="UniPosR4"))
    plan = UniUiDesigner().plan_application_from_brief(
        ApplicationBrief(
            app_name="UniPosR4",
            package_name="com.uniforge.uniposr4",
            purpose="Retail POS",
            screen_names=["Home"],
        )
    )
    good_boxes = [
        SemanticBox(
            node_id="btn_ok",
            left_dp=16.0,
            top_dp=16.0,
            right_dp=180.0,
            bottom_dp=80.0,
            interactive=True,
            fg_hex="#0F172A",
            bg_hex="#F8FAFC",
        )
    ]
    rep = inspect_layout_bounds(good_boxes)
    expected_sha = "a" * 64
    write_ui_qa_proof(
        tmp_path,
        style_pack_id=StylePackId.BENTO_GRID.value,
        report=rep,
        gates={"gate1": "PASS", "gate5": "PASS"},
        artifact_sha256=expected_sha,
    )

    res = VisualFeedbackController().run_feedback_loop(
        tmp_path,
        plan,
        autonomy_level=AutonomyLevel.LEVEL_2_GENERATE,
        require_qa_proof=True,
        expected_artifact_sha256=expected_sha,
    )
    assert res.screens_evaluated == 1

    with pytest.raises(QAProofError, match="SHA256_MISMATCH"):
        VisualFeedbackController().run_feedback_loop(
            tmp_path,
            plan,
            autonomy_level=AutonomyLevel.LEVEL_2_GENERATE,
            require_qa_proof=True,
            expected_artifact_sha256="b" * 64,
        )
