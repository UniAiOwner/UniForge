"""Wave 1 Invariant Tests: `unigov._pillar_ports`."""

from __future__ import annotations

import pytest

from unigov._pillar_ports import resolve_pillar_symbol


def test_resolve_pillar_symbol_loads_valid_symbol_and_raises_on_missing() -> None:
    cls = resolve_pillar_symbol("unigov.models", "ExtractedTask")
    assert cls.__name__ == "ExtractedTask"

    with pytest.raises(ModuleNotFoundError):
        resolve_pillar_symbol("unigov.does_not_exist", "X")
    with pytest.raises(AttributeError):
        resolve_pillar_symbol("unigov.models", "NonExistentSymbol")
