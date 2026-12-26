"""Tests for incremental target_files sync in UniMemory Project Intelligence."""

from __future__ import annotations

from pathlib import Path

from unimemory.engine import UniMemoryEngine


def test_sync_project_knowledge_target_files_is_incremental(tmp_path: Path) -> None:
    proj = tmp_path / "proj"
    proj.mkdir()
    (proj / "a.py").write_text("def alpha() -> int:\n    return 1\n", encoding="utf-8")
    (proj / "b.py").write_text("def beta() -> int:\n    return 2\n", encoding="utf-8")

    eng = UniMemoryEngine(db_path=tmp_path / "mem.db")
    try:
        res1 = eng.sync_project_knowledge(proj, project_scope="proj", target_files=["a.py"])
        assert res1["discovered"] == 1
        assert res1["changed"] == 1

        (proj / "a.py").unlink()
        res2 = eng.sync_project_knowledge(proj, project_scope="proj", target_files=["a.py"])
        assert res2["discovered"] == 0
        assert res2["deleted"] == 1
    finally:
        eng.close()
