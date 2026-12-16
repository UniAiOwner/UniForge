"""Auto-Adaptive Display Engine tests across multi-viewport profiles and generated outputs."""

from __future__ import annotations

from pathlib import Path
import pytest

from tests.ui_designer.fixtures import build_unimed_application_contract
from uniforge.ui_designer import UniUiDesigner
from uniforge.ui_designer.architecture.adaptive_layout import (
    AdaptiveLayoutCompiler,
    compute_auto_layout_policy,
)
from uniforge.ui_designer.architecture.device_profile import (
    DisplayBand,
    WindowWidthClass,
    classify_device_profile,
)
from uniforge.ui_designer.core.models import TargetPlatform


@pytest.mark.parametrize(
    ("width_dp", "height_dp", "font_scale", "expected_band", "expected_cols", "expected_nav", "expected_pad"),
    [
        (320, 568, 1.0, DisplayBand.COMPACT_NARROW, 1, "bottom_bar", 12),
        (360, 800, 1.0, DisplayBand.COMPACT, 1, "bottom_bar", 16),
        (411, 915, 1.0, DisplayBand.COMPACT, 1, "bottom_bar", 16),
        (600, 960, 1.0, DisplayBand.MEDIUM, 2, "navigation_rail", 20),
        (840, 1080, 1.0, DisplayBand.EXPANDED, 3, "navigation_rail", 24),
        (1280, 800, 1.0, DisplayBand.EXPANDED, 3, "navigation_rail", 24),
        (600, 960, 1.3, DisplayBand.MEDIUM, 1, "navigation_rail", 20),
        (840, 1080, 1.3, DisplayBand.EXPANDED, 2, "navigation_rail", 24),
    ],
)
def test_auto_layout_policy_multi_viewport_and_font_scale(
    width_dp: int,
    height_dp: int,
    font_scale: float,
    expected_band: DisplayBand,
    expected_cols: int,
    expected_nav: str,
    expected_pad: int,
) -> None:
    profile = classify_device_profile(width_dp=width_dp, height_dp=height_dp, font_scale=font_scale)
    policy = compute_auto_layout_policy(profile, screen_type="dashboard")

    assert policy.display_band == expected_band
    assert policy.columns == expected_cols
    assert policy.navigation_mode == expected_nav
    assert policy.horizontal_padding_dp == expected_pad
    assert policy.min_touch_target_dp >= 48
    assert policy.anti_starvation_weight is True
    assert policy.ime_padding_required is True
    assert policy.scroll_required is True
    if width_dp >= 840:
        assert policy.width_class == WindowWidthClass.EXPANDED
    elif width_dp >= 600:
        assert policy.width_class == WindowWidthClass.MEDIUM
    else:
        assert policy.width_class == WindowWidthClass.COMPACT


def test_generated_android_shell_and_adaptive_provider(tmp_path: Path) -> None:
    designer = UniUiDesigner()
    ctx = designer.build_product_context(
        "Retail POS billing and inventory app",
        project_name="UniPos",
        platforms=[TargetPlatform.ANDROID],
    )
    ds = designer.generate_design_system(ctx)
    app_contract = build_unimed_application_contract()
    res = designer.compile_application(app_contract, ds, output_dir=tmp_path)
    assert res.artifacts

    app_shell_kt = (tmp_path / "app/src/main/java/com/uniforge/unimed/app/AppShell.kt").read_text(encoding="utf-8")
    assert "AutoAdaptiveProvider" in app_shell_kt
    assert "AppNavigation()" in app_shell_kt

    adaptive_kt = (
        tmp_path / "app/src/main/java/com/uniforge/unimed/adaptive/AdaptiveLayoutScaffold.kt"
    ).read_text(encoding="utf-8")
    for token in (
        "RuntimeDisplayProfile",
        "LocalDisplayProfile",
        "AutoAdaptiveProvider",
        "resolveRuntimeDisplayProfile",
        "COMPACT_NARROW",
        "WindowInsets.safeDrawing",
        "Modifier.weight(1f, fill = false)",
        "fontScale >= 1.3f",
    ):
        assert token in adaptive_kt


def test_emit_adaptive_web_responsive_assets() -> None:
    assets = AdaptiveLayoutCompiler().emit_adaptive_web("UniPos")
    assert set(assets.keys()) == {"auto-adaptive.css", "useAutoDisplayProfile.ts"}
    assert "min-width: var(--uf-touch-min);" in assets["auto-adaptive.css"]
    assert "safe-area-inset-top" in assets["auto-adaptive.css"]
    assert "ResizeObserver" in assets["useAutoDisplayProfile.ts"]
    assert "minTouchTargetPx: 48" in assets["useAutoDisplayProfile.ts"]
