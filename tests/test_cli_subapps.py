"""Direct unit tests for `src/uniforge/cli_subapps/` (`repo_spec_task` & `android_rag_design`)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typer.testing import CliRunner

from uniforge.cli import app


def test_cli_subapp_repo_spec_and_task_commands(tmp_path: Path) -> None:
    (tmp_path / "app.py").write_text("def hello() -> int:\n    return 1\n", encoding="utf-8")
    (tmp_path / "PLAN.md").write_text("# Plan\n- Task 1\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)

    runner = CliRunner()
    res_repo = runner.invoke(app, ["repo", "audit", str(tmp_path)])
    assert res_repo.exit_code == 0, res_repo.output

    res_spec = runner.invoke(app, ["spec", "audit", str(tmp_path / "PLAN.md")])
    assert res_spec.exit_code == 1, res_spec.output
    assert "FAIL PLAN.md" in res_spec.output

    res_task_plan = runner.invoke(app, ["task", "plan", "--repo", str(tmp_path)])
    assert res_task_plan.exit_code in (0, 1)

    res_task_status = runner.invoke(app, ["task", "status", "--repo", str(tmp_path)])
    assert res_task_status.exit_code == 0, res_task_status.output


def test_cli_subapp_android_rag_design_and_invent_commands(tmp_path: Path) -> None:
    runner = CliRunner()
    res_android = runner.invoke(app, ["android", "doctor"])
    assert res_android.exit_code == 0, res_android.output

    res_rag = runner.invoke(app, ["rag", "status", "--json"])
    assert res_rag.exit_code == 0, res_rag.output
    rag_data = json.loads(res_rag.stdout)
    assert isinstance(rag_data, dict)

    res_dk = runner.invoke(app, ["design", "knowledge"])
    assert res_dk.exit_code == 0, res_dk.output

    res_inv = runner.invoke(app, ["invent", "research", "SQLite WAL", "--offline-only"])
    assert res_inv.exit_code == 0, res_inv.output


def test_cli_auto_build_multi_stack_and_python_cli_passes(tmp_path: Path) -> None:
    runner = CliRunner()

    py_repo = tmp_path / "py_app"
    py_repo.mkdir()
    subprocess.run(["git", "init", "-q", str(py_repo)], check=True)
    res_py = runner.invoke(
        app,
        ["auto-build", "Offline retail khata CLI", "--repo", str(py_repo), "--name", "KhataBox", "--stack", "python_cli", "--json"],
    )
    assert res_py.exit_code == 0, res_py.output
    py_data = json.loads(res_py.stdout)
    assert py_data["last_completed_stage"] == 4
    assert py_data["wiring_passed"] is True
    assert py_data["tests_passed"] is True
    assert py_data["tasks_completed"] >= 5

    next_repo = tmp_path / "next_app"
    res_next = runner.invoke(
        app,
        ["auto-build", "Web ledger", "--repo", str(next_repo), "--name", "WebApp", "--stack", "nextjs_postgres", "--json"],
    )
    assert res_next.exit_code == 0, res_next.output
    next_data = json.loads(res_next.stdout)
    assert next_data["wiring_passed"] is True
    assert (next_repo / "src" / "domain" / "types.ts").is_file()

    kt_repo = tmp_path / "kt_app"
    res_kt = runner.invoke(
        app,
        ["auto-build", "Android khata", "--repo", str(kt_repo), "--name", "ShopApp", "--stack", "kotlin_android", "--dry-run", "--json"],
    )
    assert res_kt.exit_code == 0, res_kt.output
    kt_data = json.loads(res_kt.stdout)
    assert kt_data["planned_files"] >= 10
