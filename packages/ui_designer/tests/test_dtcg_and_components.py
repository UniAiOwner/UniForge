"""Tests for E03 Four-Tier DTCG Token Engine, Typography Engine, and Component Registry."""

from __future__ import annotations

import copy

import pytest

from ui_designer.core.intelligence_models import ComponentSpec
from ui_designer.design_system.component_registry import ComponentRegistry
from ui_designer.design_system.token_engine import TokenEngine
from ui_designer.design_system.typography_engine import TypographyEngine


def test_dtcg_4_tier_generation_validation_and_cycle_rejection() -> None:
    eng = TokenEngine()
    doc, _ = eng.generate_dtcg("TACTILE_SHOP_POS")
    for tier in ("primitive", "semantic", "component", "theme"):
        assert tier in doc

    res = eng.validate_dtcg(doc)
    assert res.valid is True
    assert res.resolved_count >= 20

    # Broken alias must fail
    broken = copy.deepcopy(doc)
    broken["semantic"]["primary"]["$value"] = "{primitive.color.brand.missing}"
    assert eng.validate_dtcg(broken).valid is False

    # Circular alias must fail
    cyclic = copy.deepcopy(doc)
    cyclic["semantic"]["a"] = {"$type": "color", "$value": "{semantic.b}"}
    cyclic["semantic"]["b"] = {"$type": "color", "$value": "{semantic.a}"}
    cyc_res = eng.validate_dtcg(cyclic)
    assert cyc_res.valid is False
    assert any("Circular" in err for err in cyc_res.errors)


def test_typography_and_component_registry_invariants() -> None:
    typo = TypographyEngine().build_typography("FINTECH_LEDGER", tabular_numerals_required=True)
    assert typo.tabular_numerals_required is True
    num_style = next(s for s in typo.styles if s.role == "numeric_currency")
    assert num_style.tabular_numerals is True

    reg = ComponentRegistry()
    doc, _ = TokenEngine().generate_dtcg("LINEAR_MINIMAL_WORKSPACE")
    assert reg.validate_against_tokens(doc) == []

    with pytest.raises(ValueError, match="Duplicate"):
        reg.register(
            ComponentSpec(
                component_id="primary_button",
                component_type="atom",
                token_refs={"background": "component.button.background"},
            )
        )

    reg.register(
        ComponentSpec(
            component_id="bad_chip",
            component_type="atom",
            token_refs={"background": "semantic.does_not_exist"},
        )
    )
    errs = reg.validate_against_tokens(doc)
    assert any("bad_chip" in e for e in errs)
