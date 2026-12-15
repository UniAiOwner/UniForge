"""P10: DeviceEnvironmentProfile, AdaptiveLayoutDecisionEngine, Navigation, Theme & Accessibility Tests."""

from __future__ import annotations

from pathlib import Path
import pytest

from uniforge.ui_designer import UniUiDesigner
from uniforge.ui_designer.architecture.device_profile import (
    DeviceEnvironmentProfile,
    DeviceFormFactor,
    FoldPosture,
    HingeType,
    OrientationMode,
    ThemePreference,
    WindowWidthClass,
    classify_device_profile,
)
from uniforge.ui_designer.architecture.layout_decision import AdaptiveLayoutDecisionEngine
from tests.ui_designer.fixtures import build_unimed_application_contract
from uniforge.ui_designer.core.models import TargetPlatform


def test_p10_device_profiler_classification_and_adversarial_bounds() -> None:
    compact = classify_device_profile(width_dp=390, height_dp=844)
    assert compact.width_class == WindowWidthClass.COMPACT
    assert compact.orientation == OrientationMode.PORTRAIT
    assert compact.form_factor == DeviceFormFactor.PHONE

    medium = classify_device_profile(width_dp=720, height_dp=1000)
    assert medium.width_class == WindowWidthClass.MEDIUM
    assert medium.form_factor == DeviceFormFactor.TABLET

    expanded = classify_device_profile(width_dp=1280, height_dp=800)
    assert expanded.width_class == WindowWidthClass.EXPANDED
    assert expanded.orientation == OrientationMode.LANDSCAPE

    foldable = classify_device_profile(
        width_dp=900,
        height_dp=720,
        fold_posture=FoldPosture.HALF_OPEN_BOOK,
        hinge_type=HingeType.SEPARATING,
        hinge_width_dp=24,
    )
    assert foldable.form_factor == DeviceFormFactor.FOLDABLE
    assert foldable.hinge_width_dp == 24

    # Adversarial: zero-sized window & hinge >= width fail closed
    with pytest.raises(ValueError):
        DeviceEnvironmentProfile(width_dp=0, height_dp=800)
    with pytest.raises(ValueError, match="Hinge width"):
        DeviceEnvironmentProfile(
            width_dp=100,
            height_dp=800,
            fold_posture=FoldPosture.HALF_OPEN_BOOK,
            hinge_width_dp=120,
        )


def test_p10_layout_decision_engine_compact_medium_expanded_foldable_a11y() -> None:
    engine = AdaptiveLayoutDecisionEngine()

    p_compact = classify_device_profile(width_dp=390, height_dp=844)
    p_medium = classify_device_profile(width_dp=700, height_dp=900)
    p_expanded = classify_device_profile(width_dp=1200, height_dp=800)

    d1 = engine.decide("dashboard", p_compact)
    d2 = engine.decide("dashboard", p_medium)
    d3 = engine.decide("dashboard", p_expanded)

    assert d1.strategy == "single_column" and d1.navigation_mode == "bottom_bar" and d1.columns == 1
    assert d2.strategy == "two_column" and d2.navigation_mode == "navigation_rail" and d2.columns == 2
    assert d3.pane_mode == "two_pane" and d3.navigation_mode == "navigation_rail" and d3.max_content_width_dp == 1040

    # Determinism
    assert engine.decide("dashboard", p_expanded) == d3

    # Foldable separating hinge
    p_fold = classify_device_profile(
        width_dp=900,
        height_dp=720,
        fold_posture=FoldPosture.HALF_OPEN_BOOK,
        hinge_type=HingeType.SEPARATING,
        hinge_width_dp=28,
    )
    d_fold = engine.decide("search", p_fold)
    assert d_fold.hinge_aware_split is True
    assert d_fold.hinge_gap_dp == 28
    assert d_fold.strategy == "hinge_split"

    # Accessibility: 2.0x font scale collapses columns and talkback boosts touch target
    p_a11y = classify_device_profile(
        width_dp=700,
        height_dp=900,
        font_scale=2.0,
        reduced_motion=True,
        touch_exploration_enabled=True,
        theme_preference=ThemePreference.DARK,
    )
    d_a11y = engine.decide("dashboard", p_a11y)
    assert d_a11y.columns == 1
    assert d_a11y.touch_target_dp >= 52
    assert d_a11y.reduced_motion is True


def test_p10_generated_adaptive_kotlin_contracts(tmp_path: Path) -> None:
    designer = UniUiDesigner()
    ctx = designer.build_product_context(
        "Pharmacy ERP with medicine batch inventory, FEFO expiry alerts and GS1 DataMatrix scanner",
        project_name="UniMed",
        platforms=[TargetPlatform.ANDROID],
    )
    ds = designer.generate_design_system(ctx)
    app_contract = build_unimed_application_contract()
    res = designer.compile_application(app_contract, ds, output_dir=tmp_path)
    assert res.artifacts

    adaptive_kt = (tmp_path / "app/src/main/java/com/uniforge/unimed/adaptive/AdaptiveLayoutScaffold.kt").read_text(encoding="utf-8")
    for token in ("WindowWidthBand", "FoldPostureState", "LocalConfiguration.current", "widthIn(max = maxContentDp.dp)", "supportingPane"):
        assert token in adaptive_kt

    nav_kt = (tmp_path / "app/src/main/java/com/uniforge/unimed/navigation/AppNavigation.kt").read_text(encoding="utf-8")
    for token in ("NavigationRail", "NavigationRailItem", "useRail", "launchSingleTop = true"):
        assert token in nav_kt

    theme_kt = (tmp_path / "app/src/main/java/com/uniforge/unimed/design/Theme.kt").read_text(encoding="utf-8")
    for token in ("ThemeModePreference", "dynamicLightColorScheme", "dynamicDarkColorScheme", "Build.VERSION_CODES.S"):
        assert token in theme_kt

    dash_kt = (tmp_path / "app/src/main/java/com/uniforge/unimed/screens/DashboardScreen.kt").read_text(encoding="utf-8")
    assert "heading()" in dash_kt
    assert "supportingPane" in dash_kt
