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


def test_task_scheduler_priority_and_retry_dead_letter(tmp_path: Path) -> None:
    from uniforge.spec_architect import FileGraphBlueprint, FileNode

    # Build a graph where all 3 nodes have 0 dependencies so all start READY,
    # spanning test, presentation, and domain layers to verify priority ordering.
    graph = FileGraphBlueprint(
        project_name="SchedApp",
        stack="flutter",
        nodes=[
            FileNode(
                file_id="auth_test",
                path="test/auth_test.dart",
                layer="test",
                responsibility="Auth widget test",
                depends_on=[],
            ),
            FileNode(
                file_id="login_page",
                path="lib/presentation/login_page.dart",
                layer="presentation",
                responsibility="Login UI",
                depends_on=[],
            ),
            FileNode(
                file_id="user_entity",
                path="lib/domain/user.dart",
                layer="domain",
                responsibility="User entity",
                depends_on=[],
            ),
            FileNode(
                file_id="app_main",
                path="lib/main.dart",
                layer="app",
                responsibility="App entrypoint",
                depends_on=["auth_test", "login_page", "user_entity"],
            ),
        ],
    )
    engine = TaskEngine(tmp_path)
    engine.plan_from_graph(graph)

    # 1. Priority order + max_workers=2 cap -> domain first, then presentation
    batch = engine.schedule_next_batch(max_workers=2, owner_agent="agent_a")
    assert [t.task_id for t in batch] == ["FILE-user_entity", "FILE-login_page"]
    assert all(t.status == "IN_PROGRESS" for t in batch)

    # 2. Retry within budget (max_retries=1): 1st fail -> READY, retry_count=1
    dom_id = batch[0].task_id
    s1 = engine.fail_task(dom_id, reason="transient timeout", max_retries=1)
    assert s1 == "READY"

    # 3. CLI schedule picks the remaining/ready highest-priority tasks
    cli_sched = CliRunner().invoke(
        app, ["task", "schedule", "--repo", str(tmp_path), "--max-workers", "1", "--json"]
    )
    assert cli_sched.exit_code == 0
    scheduled_items = json.loads(cli_sched.stdout)
    assert len(scheduled_items) == 1
    assert scheduled_items[0]["task_id"] == dom_id

    # 4. Second failure exceeds max_retries=1 -> dead-letter FAILED via CLI
    cli_fail = CliRunner().invoke(
        app,
        [
            "task",
            "fail",
            dom_id,
            "--repo",
            str(tmp_path),
            "--reason",
            "fatal crash",
            "--max-retries",
            "1",
        ],
    )
    assert cli_fail.exit_code == 0
    assert "FAILED" in cli_fail.stdout
    board = engine.get_board()
    assert board.failed == 1
    assert board.in_progress == 1  # presentation task still IN_PROGRESS
    assert board.ready == 1        # test task still READY

