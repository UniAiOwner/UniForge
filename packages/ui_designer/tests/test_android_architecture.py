"""Tests for P4 Architecture Compilers: Navigation, MVI ScreenState, and AdaptiveLayout."""

from __future__ import annotations

import pytest

from ui_designer import UniUiDesigner
from ui_designer.architecture.adaptive_layout import AdaptiveLayoutCompiler
from ui_designer.architecture.navigation import NavigationCompiler
from ui_designer.architecture.screen_states import ScreenStateCompiler


def test_navigation_compiler_validation_and_kotlin_emission() -> None:
    designer = UniUiDesigner()
    res = designer.analyze("Offline retail POS app", project_name="ShopNav")
    bundle = res["udc_bundle"]
    nav_comp = NavigationCompiler()
    spec = nav_comp.compile_spec(bundle.navigation, bundle.contracts, form_factors=["compact", "medium", "expanded"])
    assert spec["container_type"] == "adaptive_navigation_suite"
    kt = nav_comp.emit_kotlin("com.example.shop", spec, {r["route"]: f"S{i}Screen" for i, r in enumerate(spec["routes"])})
    assert "NavHost(" in kt
    assert "BackHandler(" in kt

    # Duplicate route rejection
    bad_nav = bundle.navigation.model_copy(update={"routes": ["a", "a"], "entry_route": "a"})
    with pytest.raises(ValueError, match="Duplicate"):
        nav_comp.compile_spec(bad_nav, bundle.contracts, form_factors=["compact"])


def test_screen_state_and_adaptive_layout_emitters() -> None:
    state_kt = ScreenStateCompiler().emit_state_kotlin(
        package_name="com.example.shop",
        pascal_prefix="BillingPos",
        declared_states=["loading", "content", "empty", "error", "offline"],
        offline_enabled=True,
    )
    assert "@Immutable" in state_kt
    assert "sealed interface BillingPosUiState" in state_kt
    assert "SavedStateHandle" in state_kt
    assert "data class Offline" in state_kt

    adaptive_kt = AdaptiveLayoutCompiler().emit_adaptive_kotlin(
        package_name="com.example.shop",
        form_factors=["compact", "medium", "expanded"],
        ime_padding_required=True,
    )
    assert "WindowWidthBand" in adaptive_kt
    assert ".imePadding()" in adaptive_kt
    assert ".navigationBarsPadding()" in adaptive_kt
