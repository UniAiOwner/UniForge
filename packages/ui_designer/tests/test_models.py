"""Unit tests for foundational P1 models and DesignerRegistry."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from ui_designer.core.models import (
    AccessibilityConfiguration,
    LayerId,
    LayerStatus,
    ProductContext,
    TargetPlatform,
)
from ui_designer.core.registry import DesignerRegistry


def test_canonical_layer_status_uses_not_applicable_only() -> None:
    values = [s.value for s in LayerStatus]
    assert "NOT_APPLICABLE" in values
    assert "N_A" not in values
    assert len(list(LayerId)) == 14


def test_strict_models_reject_extra_fields_and_invalid_ranges() -> None:
    with pytest.raises(ValidationError):
        ProductContext(project_name="Demo", unknown_field="x")  # type: ignore[call-arg]

    with pytest.raises(ValidationError):
        AccessibilityConfiguration(touch_target_min_dp=32)

    with pytest.raises(ValidationError):
        AccessibilityConfiguration(min_contrast_ratio=float("nan"))

    with pytest.raises(ValidationError):
        AccessibilityConfiguration(font_scale_max=float("inf"))


def test_registry_defaults_and_duplicate_rejection() -> None:
    reg = DesignerRegistry()
    assert reg.list_contract_versions() == ["1.0"]
    assert reg.has_platform(TargetPlatform.ANDROID.value)
    assert reg.has_archetype("TACTILE_SHOP_POS")

    with pytest.raises(ValueError, match="Duplicate"):
        reg.register_platform("android", "duplicate")
    with pytest.raises(ValueError, match="Duplicate"):
        reg.register_contract_version("1.0", "duplicate")
    with pytest.raises(ValueError, match="Duplicate"):
        reg.register_archetype("TACTILE_SHOP_POS", "duplicate")
