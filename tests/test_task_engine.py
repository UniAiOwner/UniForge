"""Tests for UniForge TaskEngine (Planner, DAG Manager, and Wave Implementor)."""

import json
from pathlib import Path
from typer.testing import CliRunner
from uniforge.cli import app
from uniforge.spec_architect import SpecArchitect
from uniforge.task_engine import TaskEngine
from uniforge.task_engine_models import LAYER_PRIORITY, TaskItem
from uniforge.task_engine_runtime import is_stale_task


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


def test_task_engine_verification_wave_and_stale_deadlock_recovery(tmp_path: Path):
    architect = SpecArchitect()
    py_graph = architect.build_python_cli_graph("GateApp")
    engine = TaskEngine(tmp_path)
    plan_res = engine.plan_from_graph(py_graph, include_verification_wave=True)
    # 5 file tasks + 3 verification gate tasks (VERIFY-WIRING, VERIFY-BUILD, VERIFY-REPO)
    assert plan_res["tasks_planned"] == 8

    # Schedule a task, simulate stale lease, reclaim it
    batch = engine.schedule_next_batch(max_workers=1, owner_agent="crashed_worker")
    assert len(batch) == 1
    tid = batch[0].task_id
    rec = engine.reclaim_stale_tasks(stale_after_seconds=0)
    assert tid in rec["reclaimed"]

    # Exhaust retries -> downstream tasks blocked by FAILED dependency are flagged DEADLOCKED
    engine.fail_task(tid, reason="permanent error", max_retries=0)
    dl = engine.reclaim_stale_tasks(stale_after_seconds=120)
    assert len(dl["deadlocked"]) >= 1


def test_task_engine_autonomous_loop(tmp_path: Path):
    architect = SpecArchitect()
    py_graph = architect.build_python_cli_graph("LoopApp")
    engine = TaskEngine(tmp_path)
    engine.plan_from_graph(py_graph)

    def _worker(task):
        for rel in task.target_files:
            p = tmp_path / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("# implemented\n", encoding="utf-8")
        return True

    res = engine.run_autonomous_loop(_worker, max_workers=2, use_git_checkpoint=False)
    assert len(res["completed"]) == 5
    assert len(res["failed"]) == 0
    assert engine.get_board().completed == 5


def test_task_engine_submodules_direct_contract() -> None:
    assert LAYER_PRIORITY["domain"] < LAYER_PRIORITY["test"]
    item = TaskItem(task_id="T-1", level="TASK", title="Test", description="Desc", status="READY")
    assert item.status == "READY"
    assert is_stale_task("T-1", "2020-01-01T00:00:00Z", now_ts=1_700_000_000.0, stale_after_seconds=60) is True


def test_task_engine_uf3_verifying_failure_cannot_jump_to_completed(tmp_path: Path) -> None:
    import pytest
    from unigov.uf3_contracts import IllegalLifecycleTransitionError, TaskState
    from univerify.assurance_gate import EvidenceItem, EvidenceKind

    architect = SpecArchitect()
    py_graph = architect.build_python_cli_graph("UF3GuardApp")
    engine = TaskEngine(tmp_path)
    engine.plan_from_graph(py_graph)

    tid = "FILE-domain_models"
    for st, kwargs in [
        (TaskState.UNDERSTANDING, {}),
        (TaskState.ANALYSIS, {}),
        (TaskState.PLANNING, {}),
        (TaskState.AWAITING_AUTHORIZATION, {}),
        (TaskState.AUTHORIZED, {"authorization_granted": True}),
        (TaskState.EXECUTING, {}),
        (TaskState.VERIFYING, {}),
    ]:
        engine.transition_uf3_state(tid, st, **kwargs)

    with pytest.raises(IllegalLifecycleTransitionError):
        engine.complete_task(tid)

    # Assertion-only evidence fails verification -> FAILED (not COMPLETED)
    res = engine.verify_task_with_uf3_gate(
        tid,
        revision_id="rev-guard-1",
        evidence_items=[
            EvidenceItem(
                evidence_id="ev-assert",
                kind=EvidenceKind.ASSERTION,
                revision_id="rev-guard-1",
                source="agent",
                summary="Unverified claim",
            )
        ],
    )
    assert res["passed"] is False
    assert engine.get_uf3_machine(tid).state == TaskState.FAILED


