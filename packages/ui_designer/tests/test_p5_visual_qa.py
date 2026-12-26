"""Tests for P5 Visual QA Baseline Manager and Pixel-Diff Comparison Engine."""

from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from ui_designer.verification.models import VisualComparisonStatus
from ui_designer.visual_qa.baseline import VisualBaselineManager
from ui_designer.visual_qa.comparison import VisualComparisonEngine


def _make_rgb_png(path: Path, color: tuple[int, int, int] = (255, 255, 255), box_color: tuple[int, int, int] | None = None) -> Path:
    img = Image.new("RGB", (64, 64), color)
    if box_color is not None:
        draw = ImageDraw.Draw(img)
        draw.rectangle([16, 16, 48, 48], fill=box_color)
    img.save(path)
    return path


def test_baseline_approval_tamper_and_traversal_protection(tmp_path: Path) -> None:
    mgr = VisualBaselineManager(tmp_path / "baselines")
    shot = _make_rgb_png(tmp_path / "shot.png")

    # Unapproved capture must NOT be returned as baseline
    assert mgr.get_approved_baseline("home") is None

    approved = mgr.approve_baseline("home", shot, approved_by="shoeb", reason="P5 golden")
    assert approved.is_file()
    assert mgr.get_approved_baseline("home") == approved

    # Tampered baseline image fails SHA-256 verification
    _make_rgb_png(approved, color=(0, 0, 0))
    assert mgr.get_approved_baseline("home") is None

    with pytest.raises(ValueError, match="Unsafe baseline"):
        mgr.get_approved_baseline("../escape")


def test_visual_comparison_pass_fail_mismatch_corrupt_and_ignored_region(tmp_path: Path) -> None:
    comp = VisualComparisonEngine()
    base = _make_rgb_png(tmp_path / "base.png", (255, 255, 255))
    same = _make_rgb_png(tmp_path / "same.png", (255, 255, 255))
    changed = _make_rgb_png(tmp_path / "changed.png", (255, 255, 255), box_color=(200, 0, 0))
    corrupt = tmp_path / "corrupt.png"
    corrupt.write_bytes(b"corrupt_bytes")

    assert comp.compare(screenshot_path=same, baseline_path=None).status == VisualComparisonStatus.BASELINE_MISSING

    pass_res = comp.compare(screenshot_path=same, baseline_path=base, diff_output_path=tmp_path / "diff_ok.png")
    assert pass_res.status == VisualComparisonStatus.VISUAL_PASS
    assert pass_res.diff_ratio == 0.0

    fail_res = comp.compare(screenshot_path=changed, baseline_path=base)
    assert fail_res.status == VisualComparisonStatus.VISUAL_FAIL
    assert (fail_res.diff_ratio or 0.0) > 0.02

    # Ignoring the changed region brings diff back to 0.0
    ignored_res = comp.compare(screenshot_path=changed, baseline_path=base, ignored_regions=[(16, 16, 48, 48)])
    assert ignored_res.status == VisualComparisonStatus.VISUAL_PASS

    corrupt_res = comp.compare(screenshot_path=corrupt, baseline_path=base)
    assert corrupt_res.status == VisualComparisonStatus.VISUAL_FAIL
