"""Tests for UniUiDesigner Research-Backed Design Intelligence (`UDS-OVERNIGHT-2026-01`)."""

from __future__ import annotations

from uniforge.ui_designer.core.designer import UniUiDesigner
from uniforge.ui_designer.design_intelligence import (
    DesignDirectionProfile,
    generate_all_palettes,
    get_form_factor_profiles,
    get_research_sources,
    get_visual_languages,
    oklch_to_hex,
)


def test_oklch_deterministic_and_all_palettes_wcag_aa() -> None:
    assert oklch_to_hex(0.55, 0.12, 180.0) == oklch_to_hex(0.55, 0.12, 180.0)
    palettes = generate_all_palettes()
    assert len(palettes) == 33
    for pal in palettes:
        assert pal.wcag_aa_compliant is True
        assert pal.primary_contrast_ratio >= 4.5
        assert pal.text_contrast_ratio >= 4.5


def test_12_visual_languages_and_7_form_factors_present() -> None:
    sources = get_research_sources()
    assert len(sources) >= 10
    assert all(s.url.startswith("https://") for s in sources)

    languages = get_visual_languages()
    assert len(languages) == 12
    assert len({vl.profile for vl in languages}) == 12

    form_factors = get_form_factor_profiles()
    assert len(form_factors) == 7


def test_recommend_multiple_distinct_design_directions() -> None:
    designer = UniUiDesigner()
    recs = designer.recommend_design_directions(
        domain="pharmacy",
        purpose="Offline-first pharmacy inventory and billing",
        top_k=5,
    )
    assert len(recs) == 5
    assert len({r.profile for r in recs}) == 5
    assert recs[0].profile == DesignDirectionProfile.ENTERPRISE_PRO
    assert all(r.reasoning and r.evidence.source_ids for r in recs)

    a11y_recs = designer.recommend_design_directions(
        domain="healthcare",
        accessibility_priority=True,
        top_k=3,
    )
    assert any(r.profile == DesignDirectionProfile.ACCESSIBILITY_FIRST for r in a11y_recs)


def test_all_12_profiles_have_distinct_system_configurations() -> None:
    designer = UniUiDesigner()
    profiles = [designer.get_design_direction_profile(p) for p in DesignDirectionProfile]
    assert len({p.light_palette.palette_id for p in profiles}) == 12
    assert len({p.layout.composition_type for p in profiles}) >= 5


def test_odi2_40_directions_and_15_industry_profiles() -> None:
    from uniforge.ui_designer.design_intelligence import (
        build_40_design_directions,
        get_15_industry_profiles,
    )

    industries = get_15_industry_profiles()
    assert len(industries) == 15
    directions = build_40_design_directions()
    assert len(directions) == 40
    assert len({d.direction_id for d in directions}) == 40
    assert len({(d.composition, d.navigation, d.density, d.surface) for d in directions}) >= 20

    designer = UniUiDesigner()
    top1_profiles = set()
    for ind in industries:
        recs = designer.recommend_design_directions(
            domain=ind.industry_id,
            purpose=", ".join(ind.core_workflows),
            density_preference=ind.recommended_density,
            accessibility_priority=(ind.industry_id in {"healthcare", "public_services", "banking"}),
            top_k=5,
        )
        assert len({r.profile for r in recs}) == 5
        top1_profiles.add(recs[0].profile)
    assert len(top1_profiles) >= 5


def test_originos7_visual_foundation_and_corpus() -> None:
    from uniforge.ui_designer.design_intelligence import (
        get_design_patterns,
        get_design_quality_rules,
        get_layout_patterns,
        get_motion_patterns,
        get_originos7_visual_foundation,
        get_typography_scales,
    )

    foundation = get_originos7_visual_foundation()
    expected_modules = {
        "COLOR_SYSTEM",
        "TYPOGRAPHY_SYSTEM",
        "MATERIAL_ENGINE",
        "GEOMETRY_SYSTEM",
        "ICONOGRAPHY_SYSTEM",
        "LIGHTING_ENGINE",
        "MOTION_ENGINE",
        "DESIGN_TOKENS",
        "COMPOSE_IMPLEMENTATION",
        "VISUAL_VALIDATION",
    }
    assert set(foundation.modules.keys()) == expected_modules
    for pal in (foundation.light_palette, foundation.dark_palette):
        assert pal.wcag_aa_compliant is True
        assert pal.primary_contrast_ratio >= 4.5
        assert pal.text_contrast_ratio >= 7.0
        assert pal.background not in {"#000000", "#FFFFFF"}

    assert any(s.source_id == "src_vivo_originos7" for s in get_research_sources())
    assert any(t.scale_id == "type_originos7_spatial" for t in get_typography_scales())
    assert any(l.layout_id == "lay_originos7_bento" for l in get_layout_patterns())
    assert any(m.motion_id == "mot_originos7_fluid" for m in get_motion_patterns())
    assert any(p.pattern_id == "pat_originos7_60_30_10" for p in get_design_patterns())
    assert any(r.rule_id == "DQR-ORIGIN7-603010" for r in get_design_quality_rules())


def test_originos7_component_state_matrix() -> None:
    from uniforge.ui_designer.design_intelligence import get_originos7_component_state_matrix

    matrix = get_originos7_component_state_matrix()
    expected_components = {
        "primary_button",
        "switch",
        "slider",
        "text_field",
        "chip",
        "bento_card",
        "bottom_sheet",
        "dialog",
    }
    expected_states = {"default", "active", "pressed", "focused", "disabled", "loading", "error"}
    assert set(matrix.keys()) == expected_components
    for cid, entry in matrix.items():
        assert set(entry.states.keys()) == expected_states
        if cid not in {"bottom_sheet", "dialog"}:
            assert entry.min_touch_target_dp >= 48
        assert entry.states["pressed"].scale_factor < 1.0
        assert entry.states["disabled"].opacity < 0.5
        assert entry.states["error"].requires_non_color_cue is True


def test_originos7_island_ergonomics_morph_and_workbench() -> None:
    import pytest

    from uniforge.ui_designer.design_intelligence import (
        OriginIslandSpec,
        ThumbZoneErgonomicsSpec,
        evaluate_thumb_zone_ergonomics,
        get_originos7_morph_and_blur_specs,
        get_originos7_workbench_profiles,
    )

    # O7-T2: Origin Island FSM
    island = OriginIslandSpec()
    expanded = island.transition("EXPANDED")
    action = expanded.transition("ACTION_REQUIRED")
    returned = action.transition("RETURN_TO_SOURCE")
    assert returned.transition("COMPACT").current_state == "COMPACT"
    with pytest.raises(ValueError, match="Invalid OriginIsland transition"):
        island.transition("RETURN_TO_SOURCE")

    # O7-T3: Thumb-Zone Ergonomics
    spec = ThumbZoneErgonomicsSpec()
    assert spec.min_touch_target_dp >= 48
    ok, reasons = evaluate_thumb_zone_ergonomics(0.75, 52, True, True)
    assert ok is True and reasons == []
    bad, bad_reasons = evaluate_thumb_zone_ergonomics(0.20, 40, False, False)
    assert bad is False and len(bad_reasons) == 4

    # O7-T4: Morph & Controlled Blur
    morphs, blurs = get_originos7_morph_and_blur_specs()
    assert len(morphs) == 3
    assert all(m.gesture_interruptible and m.reduced_motion_fallback_ms > 0 for m in morphs)
    blur_map = {b.surface_role: b for b in blurs}
    assert blur_map["floating_dock"].blur_radius_dp > 0
    assert blur_map["scrolling_card"].blur_radius_dp == 0

    # O7-T5: Adaptive Workbench
    profiles = get_originos7_workbench_profiles()
    assert [p.form_factor for p in profiles] == ["compact", "medium", "expanded", "desktop"]
    assert all(abs(sum(p.pane_ratios) - 1.0) < 1e-6 and p.enforce_row_anti_starvation for p in profiles)
