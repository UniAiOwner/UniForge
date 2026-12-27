"""Phase R2 tests: ThemeGenerator 9-axis Style Contract convergence & LocalUniStyle emission."""

from __future__ import annotations

import pytest

from ui_designer import UniUiDesigner
from ui_designer.android.ir import AndroidThemeIR, SurfacePhysicsIR
from ui_designer.android.theme_generator import ThemeGenerator
from ui_designer.design_intelligence.style_gate import (
    STYLE_PACK_CATALOG,
    ProjectStyleContract,
    StylePackId,
)
from ui_designer.design_system.color_engine import contrast_ratio


@pytest.fixture(scope="module")
def base_design_system():
    analysis = UniUiDesigner().analyze(
        "Offline-first mobile retail POS billing with barcode scanner and GST receipt",
        project_name="UniRetail",
    )
    return analysis["design_system"]


def test_r2_all_six_style_packs_and_warm_editorial_binding(base_design_system) -> None:
    """All 6 Style Packs + WARM_EDITORIAL bind 9-axis tokens into AndroidThemeIR and Theme.kt."""
    gen = ThemeGenerator()
    for pack in StylePackId:
        expected_pack = STYLE_PACK_CATALOG[pack.value]
        contract = ProjectStyleContract(
            project_name="UniRetail",
            style_pack_id=pack,
            archetype="WARM_EDITORIAL",
            composition_mode=expected_pack["default_composition"],
            operator_speed="pos_rapid",
        )
        ir = gen.build_ir(base_design_system, "com.uniforge.uniretail", style_contract=contract)
        assert isinstance(ir, AndroidThemeIR)
        assert isinstance(ir.surface_physics, SurfacePhysicsIR)
        assert ir.style_pack_id == pack.value
        assert ir.style_lock_sha256 is not None and len(ir.style_lock_sha256) == 64
        assert ir.surface_physics.elevation_mode == expected_pack["elevation_mode"]
        assert ir.surface_physics.card_radius_dp == expected_pack["card_radius_dp"]
        assert ir.surface_physics.border_width_dp == expected_pack["border_width_dp"]
        assert ir.surface_physics.blur_dp == float(expected_pack["blur_dp"])
        assert ir.surface_physics.min_touch_target_dp == 56
        assert ir.surface_physics.budget_no_blur is False

        files = dict(gen.emit_files(ir, "UniRetail", style_contract=contract))
        assert set(files.keys()) == {
            "design/Color.kt",
            "design/Type.kt",
            "design/Shape.kt",
            "design/Motion.kt",
            "design/Theme.kt",
        }
        theme_kt = files["design/Theme.kt"]
        assert "CompositionLocalProvider(LocalUniStyle provides uniStyle)" in theme_kt
        assert f'stylePackId = "{pack.value}"' in theme_kt
        assert f"UniElevationMode.{expected_pack['elevation_mode'].upper()}" in theme_kt
        assert f"UniCompositionMode.{expected_pack['default_composition'].upper()}" in theme_kt
        assert "budgetNoBlur = false" in theme_kt


def test_r2_budget_no_blur_scrim_fallback(base_design_system) -> None:
    """budget_no_blur disables Liquid Glass blur and emits budgetNoBlur = true."""
    gen = ThemeGenerator()
    contract = ProjectStyleContract(
        project_name="BudgetPOS",
        style_pack_id=StylePackId.LIQUID_GLASS,
        archetype="WARM_EDITORIAL",
        a11y_floor="budget_no_blur",
    )
    ir = gen.build_ir(base_design_system, "com.uniforge.budget", style_contract=contract)
    assert ir.surface_physics.elevation_mode == "controlled_glass_blur"
    assert ir.surface_physics.budget_no_blur is True
    assert ir.surface_physics.blur_dp == 0.0

    files = dict(gen.emit_files(ir, "BudgetPOS", style_contract=contract))
    theme_kt = files["design/Theme.kt"]
    assert "blurRadiusDp = 0," in theme_kt
    assert "budgetNoBlur = true," in theme_kt


def test_r2_wcag_contrast_across_packs_and_brand_seeds(base_design_system) -> None:
    """Resolved light/dark colors and outline meet WCAG >= 4.5:1 text and >= 3.0:1 non-text."""
    gen = ThemeGenerator()
    for pack in StylePackId:
        for seed in (None, "#EA580C", "#FACC15"):
            contract = ProjectStyleContract(
                project_name="ContrastCheck",
                style_pack_id=pack,
                archetype="WARM_EDITORIAL",
                brand_seed=seed,
            )
            ir = gen.build_ir(base_design_system, "com.uniforge.contrast", style_contract=contract)
            assert contrast_ratio(ir.light_colors["on-surface"], ir.light_colors["surface"]) >= 4.5
            assert contrast_ratio(ir.light_colors["on-primary"], ir.light_colors["primary"]) >= 4.5
            assert contrast_ratio(ir.dark_colors["on-surface"], ir.dark_colors["surface"]) >= 4.5
            assert contrast_ratio(ir.dark_colors["on-primary"], ir.dark_colors["primary"]) >= 4.5
            assert contrast_ratio(ir.light_colors["outline"], ir.light_colors["surface"]) >= 3.0


def test_r2_deterministic_emission_and_legacy_compatibility(base_design_system) -> None:
    """Repeated compilation with identical contracts is byte-identical; legacy no-contract calls still work."""
    gen = ThemeGenerator()
    c1 = ProjectStyleContract(
        project_name="DeterministicApp",
        style_pack_id=StylePackId.TACTILE_25D,
        archetype="WARM_EDITORIAL",
        brand_seed="#0F766E",
    )
    c2 = ProjectStyleContract(
        project_name="DeterministicApp",
        style_pack_id=StylePackId.TACTILE_25D,
        archetype="WARM_EDITORIAL",
        brand_seed="#0F766E",
    )
    ir1 = gen.build_ir(base_design_system, "com.uniforge.det", style_contract=c1)
    ir2 = gen.build_ir(base_design_system, "com.uniforge.det", style_contract=c2)
    assert ir1.style_lock_sha256 == ir2.style_lock_sha256
    assert gen.emit_files(ir1, "DetApp", style_contract=c1) == gen.emit_files(ir2, "DetApp", style_contract=c2)

    legacy_ir = gen.build_ir(base_design_system, "com.uniforge.legacy")
    assert legacy_ir.style_pack_id is None
    legacy_files = dict(gen.emit_files(legacy_ir, "LegacyApp"))
    assert "CompositionLocalProvider(LocalUniStyle provides uniStyle)" in legacy_files["design/Theme.kt"]
