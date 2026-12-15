"""Comprehensive P11 Visual Intelligence & Design Refinement test suite (unit + adversarial)."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from tests.ui_designer.fixtures import build_unimed_application_contract
from uniforge.ui_designer.core.designer import UniUiDesigner
from uniforge.ui_designer.verification.models import VisualComparisonStatus
from uniforge.ui_designer.visual_intelligence import (
    RefinementEngine,
    RefinementProposal,
    VisualAnalysisRequest,
    VisualComparisonRequest,
    VisualFindingCategory,
    VisualIngestionEngine,
    VisualIngestionError,
    VisualInput,
    VisualSourceKind,
)


def _make_clean_screen(path: Path, *, width: int = 1080, height: int = 2400) -> None:
    img = Image.new("RGB", (width, height), "#F8FAFC")
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, width, 160), fill="#0F766E")
    d.rectangle((48, 220, width - 48, 520), fill="#FFFFFF", outline="#0F766E", width=3)
    d.rectangle((48, 580, 460, 720), fill="#0F766E")
    d.rectangle((0, height - 180, width, height), fill="#FFFFFF", outline="#0F766E", width=2)
    img.save(path, format="PNG")


def test_ingestion_rejects_corrupt_magic_and_unsafe_svg(tmp_path: Path) -> None:
    fake_png = tmp_path / "bad.png"
    fake_png.write_bytes(b"NOT_A_PNG")
    engine = VisualIngestionEngine(allowed_root=tmp_path)
    with pytest.raises(VisualIngestionError, match="magic bytes"):
        engine.ingest(VisualInput(screen_id="s1", image_path=str(fake_png)))

    bad_svg = tmp_path / "xss.svg"
    bad_svg.write_text('<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>', encoding="utf-8")
    with pytest.raises(VisualIngestionError, match="unsafe script"):
        engine.ingest(VisualInput(screen_id="s2", image_path=str(bad_svg), source_kind=VisualSourceKind.SVG_DIAGRAM))

    entity_svg = tmp_path / "xxe.svg"
    entity_svg.write_text('<!DOCTYPE svg><svg xmlns="http://www.w3.org/2000/svg"></svg>', encoding="utf-8")
    with pytest.raises(VisualIngestionError, match="DOCTYPE"):
        engine.ingest(VisualInput(screen_id="s3", image_path=str(entity_svg), source_kind=VisualSourceKind.SVG_DIAGRAM))


def test_ingestion_rejects_symlink_and_path_escape(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    target = outside / "real.png"
    _make_clean_screen(target, width=360, height=640)

    root = tmp_path / "sandbox"
    root.mkdir()
    link = root / "link.png"
    link.symlink_to(target)

    engine = VisualIngestionEngine(allowed_root=root)
    with pytest.raises(VisualIngestionError, match="Symlink"):
        engine.ingest(VisualInput(screen_id="sym", image_path=str(link)))
    with pytest.raises(VisualIngestionError, match="escapes"):
        engine.ingest(VisualInput(screen_id="esc", image_path=str(target)))


def test_visual_analysis_detects_clipping_and_sub48dp_touch_target(tmp_path: Path) -> None:
    bad_path = tmp_path / "cramped.png"
    img = Image.new("RGB", (1080, 2400), "#FFFFFF")
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, 1080, 160), fill="#0F766E")
    d.rectangle((0, 240, 1080, 480), fill="#CBD5E1")  # touches horizontal edges
    d.rectangle((48, 540, 260, 620), fill="#0F766E")   # button height 80px < 126px (48dp @ 420dpi)
    img.save(bad_path, format="PNG")

    designer = UniUiDesigner()
    doc, report = designer.analyze_visual(
        VisualAnalysisRequest(
            visual_input=VisualInput(screen_id="cramped", image_path=str(bad_path), density_dpi=420),
            expected_token_colors={"color.primary": "#0F766E", "color.surface": "#FFFFFF"},
        )
    )
    categories = {f.category for f in report.findings}
    assert doc.ocr_used is False
    assert VisualFindingCategory.CLIPPING in categories
    assert VisualFindingCategory.TOUCH_TARGET in categories


def test_refinement_engine_enforces_approval_whitelist_and_rollback() -> None:
    engine = RefinementEngine()
    state = {"screen_horizontal_padding_dp": "0"}
    prop = RefinementProposal(
        proposal_id="ref-001",
        screen_id="dashboard",
        finding_id="f-001",
        target_layer="adaptive_layout",
        target_key="screen_horizontal_padding_dp",
        current_value="0",
        proposed_value="16",
        rationale="Add safe horizontal margin",
    )

    dry = engine.execute(prop, state=state, dry_run=True)
    assert dry.action == "dry_run" and dry.applied is False
    assert state["screen_horizontal_padding_dp"] == "0"

    denied = engine.execute(prop, state=state, dry_run=False, approved_by=None)
    assert denied.action == "rejected" and denied.applied is False

    applied = engine.execute(prop, state=state, dry_run=False, approved_by="shoeb")
    assert applied.applied is True and applied.snapshot_id is not None
    assert state["screen_horizontal_padding_dp"] == "16"

    rolled = engine.rollback(applied.snapshot_id, state=state)
    assert rolled.action == "rollback" and rolled.applied is True
    assert state["screen_horizontal_padding_dp"] == "0"

    bad_key = prop.model_copy(update={"target_key": "arbitrary_unbounded_field"})
    rejected_key = engine.execute(bad_key, state=state, dry_run=False, approved_by="shoeb")
    assert rejected_key.action == "rejected"


def test_visual_regression_viewport_mask_and_drift(tmp_path: Path) -> None:
    base = tmp_path / "base.png"
    cand = tmp_path / "cand.png"
    _make_clean_screen(base, width=720, height=1280)
    _make_clean_screen(cand, width=720, height=1280)

    # Modify only inside ignored clock region
    with Image.open(cand) as im:
        d = ImageDraw.Draw(im)
        d.rectangle((20, 20, 120, 60), fill="#FF0000")
        im.save(cand, format="PNG")

    designer = UniUiDesigner()
    masked_rep = designer.compare_visual_intelligence(
        VisualComparisonRequest(
            screen_id="dash",
            baseline_path=str(base),
            candidate_path=str(cand),
            expected_viewport=(720, 1280),
            ignored_regions=[(15, 15, 130, 65)],
        )
    )
    assert masked_rep.status == VisualComparisonStatus.VISUAL_PASS
    assert masked_rep.viewport_matched is True

    wrong_vp = designer.compare_visual_intelligence(
        VisualComparisonRequest(
            screen_id="dash",
            baseline_path=str(base),
            candidate_path=str(cand),
            expected_viewport=(1080, 2400),
        )
    )
    assert wrong_vp.status == VisualComparisonStatus.VISUAL_FAIL
    assert wrong_vp.viewport_matched is False


def test_unimed_9_screen_visual_suite_integration(tmp_path: Path) -> None:
    app = build_unimed_application_contract()
    designer = UniUiDesigner()
    reqs = []
    for scr in app.screens:
        p = tmp_path / f"{scr.screen_id}.png"
        _make_clean_screen(p, width=720, height=1280)
        reqs.append(
            VisualAnalysisRequest(
                visual_input=VisualInput(
                    screen_id=scr.screen_id,
                    image_path=str(p),
                    flag_secure_active=True,
                ),
                expected_token_colors={"color.primary": "#0F766E", "color.surface": "#FFFFFF"},
            )
        )
    pairs, suite = designer.evaluate_visual_suite(reqs)
    assert len(pairs) == 9
    assert suite.overall_score >= 80.0
    assert suite.consistency_score >= 85.0
