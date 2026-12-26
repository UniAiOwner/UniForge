"""Unit tests for `unimemory.config` invariants."""

from __future__ import annotations

from unimemory import config


def test_unimemory_config_wal_pragmas_and_bounds() -> None:
    assert config.PRAGMAS["journal_mode"] == "WAL"
    assert config.PRAGMAS["foreign_keys"] == "ON"
    assert int(config.PRAGMAS["busy_timeout"]) >= 1000
    assert config.DEFAULT_TOP_K > 0
    assert config.MAX_WORKING_ITEMS >= config.DEFAULT_TOP_K
    assert config.WORKING_MEMORY_TTL_HOURS > 0
    assert config.BM25_THRESHOLD < 0
    assert config.DEFAULT_DB_PATH.parent == config.DEFAULT_UNICORTEX_DIR
