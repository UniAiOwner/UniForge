"""Isolate UNICORTEX_HOME per test so host ~/.unicortex/uniexec audit state is never mutated."""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _isolate_unicortex_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNICORTEX_HOME", str(tmp_path / ".unicortex"))
