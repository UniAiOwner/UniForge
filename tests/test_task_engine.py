"""Tests for UniForge TaskEngine (Planner, DAG Manager, and Wave Implementor)."""

import json
from pathlib import Path
from typer.testing import CliRunner
from uniforge.cli import app
from uniforge.spec_architect import SpecArchitect
from uniforge.task_engine import TaskEngine


def test_task_engine_plans_promotes_and_implements_waves(tmp_path: Path):
    architect = SpecArchitect()
    py_graph = architect.build_python_cli_graph("MiniTool")
    graph_file = tmp_path / "file_graph.json"
    graph_file.write_text(py_graph.model_dump_json(indent=2), encoding="utf-8")

    engine = TaskEngine(tmp_path)
    plan_res = engine.plan_from_graph(py_graph)
    assert plan_res["tasks_planned"] == 5
    assert plan_res["waves"] >= 3

    board0 = engine.get_board()
    assert board0.ready == 1  # Wave 0: domain_models
    assert board0.next_ready_tasks[0].task_id == "FILE-domain_models"

    # Implementing Wave 0 creates models.py and unlocks Wave 1 (data_store, domain_core)
    impl0 = engine.implement_next_wave(py_graph)
    assert impl0["implemented_count"] == 1
    assert (tmp_path / "src" / "minitool" / "models.py").exists()
    assert impl0["remaining_ready"] == 2

    # CLI status & implement --all finishes remaining waves
    res = CliRunner().invoke(app, ["task", "implement", str(graph_file), "--repo", str(tmp_path), "--all"])
    assert res.exit_code == 0

    st_res = CliRunner().invoke(app, ["task", "status", "--repo", str(tmp_path), "--json"])
    assert st_res.exit_code == 0
    board_final = json.loads(st_res.stdout)
    assert board_final["completed"] == 5
    assert board_final["ready"] == 0
    assert board_final["pending"] == 0
