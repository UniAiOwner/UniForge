"""Unit tests for UniGov self-upgrade: drift CLI, parent milestone rollup, and AST SHA-256 cache."""

import sqlite3
from pathlib import Path
from typer.testing import CliRunner

from unigov.cli import app
from unigov.db import init_schema
from unigov.executor import _rollup_completed_parents
from unigov.ast_graph import build_project_ast_graph
from unigov.self_audit import run_self_audit


def test_self_audit_reaches_100() -> None:
    report = run_self_audit()
    assert report.health_score == 100


def test_drift_cli_registered() -> None:
    runner = CliRunner()
    result = runner.invoke(app, ["drift", "--help"])
    assert result.exit_code == 0
    assert "--staged" in result.output


def test_parent_milestone_auto_rollup(tmp_path: Path) -> None:
    db_file = tmp_path / "governance.db"
    conn = sqlite3.connect(str(db_file))
    conn.row_factory = sqlite3.Row
    init_schema(conn)

    with conn:
        conn.execute(
            "INSERT INTO tasks (task_id, parent_id, level, title, description, status) "
            "VALUES ('M1', NULL, 'MILESTONE', 'Milestone 1', 'Top milestone', 'PENDING')"
        )
        conn.execute(
            "INSERT INTO tasks (task_id, parent_id, level, title, description, status) "
            "VALUES ('MOD1', 'M1', 'MODULE', 'Module 1', 'Child module', 'PENDING')"
        )
        conn.execute(
            "INSERT INTO tasks (task_id, parent_id, level, title, description, status) "
            "VALUES ('T1', 'MOD1', 'TASK', 'Task 1', 'First task', 'COMPLETED')"
        )
        conn.execute(
            "INSERT INTO tasks (task_id, parent_id, level, title, description, status) "
            "VALUES ('T2', 'MOD1', 'TASK', 'Task 2', 'Second task', 'PENDING')"
        )
        _rollup_completed_parents(conn, "T1")

    assert conn.execute("SELECT status FROM tasks WHERE task_id = 'MOD1'").fetchone()["status"] == "PENDING"
    assert conn.execute("SELECT status FROM tasks WHERE task_id = 'M1'").fetchone()["status"] == "PENDING"

    with conn:
        conn.execute("UPDATE tasks SET status = 'COMPLETED' WHERE task_id = 'T2'")
        _rollup_completed_parents(conn, "T2")

    assert conn.execute("SELECT status FROM tasks WHERE task_id = 'MOD1'").fetchone()["status"] == "COMPLETED"
    assert conn.execute("SELECT status FROM tasks WHERE task_id = 'M1'").fetchone()["status"] == "COMPLETED"
    conn.close()


def test_ast_graph_sha256_incremental_cache(tmp_path: Path) -> None:
    src = tmp_path / "app.py"
    src.write_text("def alpha():\n    return 1\n", encoding="utf-8")

    g1 = build_project_ast_graph(tmp_path)
    assert "app.py::alpha" in g1.symbols

    cache_db = tmp_path / ".unigov" / "ast_cache.db"
    assert cache_db.exists()

    # Cache hit
    g2 = build_project_ast_graph(tmp_path)
    assert "app.py::alpha" in g2.symbols

    # Invalidation on file modification
    src.write_text("def beta():\n    return 2\n", encoding="utf-8")
    g3 = build_project_ast_graph(tmp_path)
    assert "app.py::beta" in g3.symbols
    assert "app.py::alpha" not in g3.symbols

    # Stale cache entry pruned on deletion
    src.unlink()
    build_project_ast_graph(tmp_path)
    conn = sqlite3.connect(str(cache_db))
    count = conn.execute("SELECT COUNT(*) FROM file_ast_cache").fetchone()[0]
    conn.close()
    assert count == 0
