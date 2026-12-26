"""Tests for the Canonical 14-Layer Registry (`L01` - `L14`)."""

from __future__ import annotations

from ui_designer.architecture.layers import (
    CANONICAL_LAYERS,
    CanonicalLayerRegistry,
    get_layer_definition,
    list_canonical_layers,
)
from ui_designer.core.models import LayerId


def test_registry_contains_exactly_14_ordered_canonical_layers() -> None:
    reg = CanonicalLayerRegistry()
    layers = reg.list_layers()
    assert len(layers) == 14
    assert [layer.layer_id for layer in layers] == list(LayerId)
    assert len({layer.layer_id for layer in layers}) == 14
    assert list_canonical_layers() == CANONICAL_LAYERS


def test_every_layer_has_complete_metadata_and_deterministic_lookup() -> None:
    for lid in LayerId:
        layer = get_layer_definition(lid)
        assert layer.name.strip() != ""
        assert layer.description.strip() != ""
        assert len(layer.platforms) >= 1
        assert len(layer.static_checks) >= 1
        assert len(layer.runtime_checks) >= 1
        assert len(layer.acceptance_criteria) >= 1
        assert len(layer.rule_ids) >= 1
