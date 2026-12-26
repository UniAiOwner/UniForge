"""Regression tests for Swarm-audited UniForge workflow, wiring, and pre-commit fixes."""

from __future__ import annotations

from pathlib import Path
from typer.testing import CliRunner

from uniforge.cli import app
from uniforge.task_engine import TaskEngine
from uniforge.workspace import install_git_hooks


def test_task_engine_schema_started_at_and_cli_schedule(tmp_path: Path) -> None:
    engine = TaskEngine(tmp_path)
    conn = engine._connect()
    try:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(tasks)").fetchall()}
        assert {"layer", "is_baseline", "started_at"}.issubset(cols)
        # Insert a READY task created 10 minutes ago
        conn.execute(
            """
            INSERT INTO tasks (task_id, parent_id, level, title, description, target_files_json, status, created_at)
            VALUES ('T-OLD', NULL, 'TASK', '[domain] Old planned task', 'desc', '["a.py"]', 'READY', '2020-01-01T00:00:00Z')
            """
        )
        conn.commit()
    finally:
        conn.close()

    res = CliRunner().invoke(app, ["task", "schedule", "--repo", str(tmp_path), "--max-workers", "1"])
    assert res.exit_code == 0
    assert "T-OLD" in res.stdout
    assert "a.py" in res.stdout

    # Newly scheduled task must NOT be reclaimed immediately based on old created_at
    reclaim_res = engine.reclaim_stale_tasks(stale_after_seconds=120)
    assert "T-OLD" not in reclaim_res["reclaimed"]


def test_install_git_hooks_uses_skip_llm_and_scoped_uniskill_audit(tmp_path: Path) -> None:
    (tmp_path / ".git" / "hooks").mkdir(parents=True)
    ok = install_git_hooks(tmp_path)
    assert ok is True
    pre = (tmp_path / ".git" / "hooks" / "pre-commit").read_text(encoding="utf-8")
    assert "unigov check-drift --staged --skip-llm" in pre
    assert "git diff --cached --name-only" in pre
    assert "uniskill audit" in pre


def test_unireview_min_uqi_gate_fails_closed(tmp_path: Path) -> None:
    bad_file = tmp_path / "bad.py"
    bad_file.write_text("def f():\n    try:\n        return 1\n    except Exception:\n        pass\n", encoding="utf-8")
    res = CliRunner().invoke(app, ["unireview", str(bad_file), "--min-uqi", "9.9"])
    assert res.exit_code == 1
