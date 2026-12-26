"""Unit tests for UniForge Sovereign Master Planner."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from uniforge.planner import SovereignRoadmapPlanner


def test_planner_synthesizes_compiles_and_exports_markdown(tmp_path: Path) -> None:
    planner = SovereignRoadmapPlanner(tmp_path)
    tasks = planner.synthesize_master_plan()
    assert len(tasks) >= 15
    assert any(t.level == "MILESTONE" for t in tasks)
    assert any(t.level == "TASK" for t in tasks)

    inserted, deps = planner.compile_plan_to_unigov(tasks)
    assert inserted == len(tasks)
    assert deps > 0
    assert (tmp_path / ".unigov" / "state.db").exists()

    conn = sqlite3.connect(tmp_path / ".unigov" / "state.db")
    try:
        cnt = conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
        assert cnt == len(tasks)
    finally:
        conn.close()

    md_out = tmp_path / "PLANNING" / "ROADMAP.md"
    planner.export_markdown_plan(tasks, md_out)
    assert md_out.is_file()
    assert "UniAI-OS" in md_out.read_text(encoding="utf-8")
