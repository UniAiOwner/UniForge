"""Tests for migrated WCAG 2.2 color engine and legacy compatibility."""

from __future__ import annotations

import pytest

from uniforge import design_engine as legacy_design_engine
from ui_designer.design_system.color_engine import (
    contrast_ratio,
    ensure_contrast,
    relative_luminance,
)


def test_wcag_math_boundaries_and_determinism() -> None:
    assert relative_luminance("#000000") == 0.0
    assert relative_luminance("#FFFFFF") == 1.0
    assert contrast_ratio("#000000", "#FFFFFF") == 21.0
    assert contrast_ratio("#FFFFFF", "#000000") == 21.0
    assert contrast_ratio("#336699", "#336699") == 1.0
    # Missing '#' and 3-char shorthand supported consistently with legacy implementation
    assert contrast_ratio("000", "fff") == 21.0

    healed_a = ensure_contrast("#CBD5E1", "#FFFFFF", min_ratio=4.5)
    healed_b = ensure_contrast("#CBD5E1", "#FFFFFF", min_ratio=4.5)
    assert healed_a == healed_b
    assert contrast_ratio(healed_a, "#FFFFFF") >= 4.5


@pytest.mark.parametrize("bad_color", ["", "#12", "#12345", "#GGGGGG", "not-hex", "1234567"])
def test_invalid_hex_colors_raise_value_error(bad_color: str) -> None:
    with pytest.raises(ValueError):
        relative_luminance(bad_color)


def test_ensure_contrast_rejects_invalid_min_ratio() -> None:
    with pytest.raises(ValueError):
        ensure_contrast("#000000", "#FFFFFF", min_ratio=float("nan"))
    with pytest.raises(ValueError):
        ensure_contrast("#000000", "#FFFFFF", min_ratio=0.5)


def test_legacy_design_engine_delegates_to_canonical_color_engine() -> None:
    assert legacy_design_engine.relative_luminance is relative_luminance
    assert legacy_design_engine.contrast_ratio is contrast_ratio
    assert legacy_design_engine.ensure_contrast is ensure_contrast
