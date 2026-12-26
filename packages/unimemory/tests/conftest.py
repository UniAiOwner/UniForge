"""
Ensure all UniMemory tests isolate default / CLI engine calls from the live global
`~/.unicortex/brain_memory.db` via a disposable temporary `UNICORTEX_BRAIN_MEMORY_DB`.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import unimemory.engine as _engine_mod


@pytest.fixture(autouse=True)
def _isolate_default_brain_memory_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    disposable_db = tmp_path / "disposable_global_brain_memory.db"
    monkeypatch.setenv("UNICORTEX_BRAIN_MEMORY_DB", str(disposable_db))
    monkeypatch.setenv("UNICORTEX_HOME", str(tmp_path / ".unicortex"))
    _engine_mod._ENGINE_INSTANCE = None
    yield
    if _engine_mod._ENGINE_INSTANCE is not None:
        try:
            _engine_mod._ENGINE_INSTANCE.close()
        except OSError as exc:
            _ = exc
        _engine_mod._ENGINE_INSTANCE = None
