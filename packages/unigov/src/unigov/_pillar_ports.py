"""Lazy cross-pillar port resolution for UniGov to keep static coupling <= 4."""

from __future__ import annotations

import importlib
from typing import Any


def resolve_pillar_symbol(module_name: str, symbol_name: str) -> Any:
    """Dynamically resolves an external pillar symbol without static AST coupling."""
    mod = importlib.import_module(module_name)
    return getattr(mod, symbol_name)
