"""ODE-015: End-to-End Orchestration, CLI Wiring, and Automatic MA-05 Context Acceptance Suite."""

from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path
from unittest.mock import patch

import pytest
from typer.testing import CliRunner

from uniforge.activator import _sync_unigov_tasks, activate_project
from uniforge.cli import app as uniforge_cli_app
from unigov.db import get_db, init_workspace_folders
from unigov.progressive_context import (
    ContextCandidate,
    ContextCategory,
    ContextProvenance,
    EpistemicKind,
    ExclusionReason,
    LoadingStage,
    ProgressiveContextBuilder,
    ProgressiveContextContract,
)
from unigov.turn_ledger import AgentTurnLedger
from unigov.unified_invocation import (
    CLIInvocationAdapter,
    InvocationStatus,
    build_default_dispatcher,
)


def _make_workspace(tmp_path: Path) -> Path:
    ws = tmp_path / "ws"
    ws.mkdir(parents=True, exist_ok=True)
    (ws / "main.py").write_text("def hello():\n    return 'world'\n", encoding="utf-8")
    return ws


def test_01_successful_activation_and_malformed_row_resilience(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNICORTEX_BRAIN_MEMORY_DB", str(tmp_path / "brain.db"))
    ws = _make_workspace(tmp_path)
    runner = CliRunner()
    res = runner.invoke(uniforge_cli_app, ["activate", str(ws), "--json"])
    assert res.exit_code == 0, res.output
    data = json.loads(res.stdout)
    assert data["ready"] is True
    assert data["gov_status"] == "INITIALIZED"
    assert data["task_count"] >= 1

    # Inject a whitespace/malformed target_files_json row (the exact bug seen on UniRetail)
    with sqlite3.connect(ws / ".unigov" / "state.db") as conn:
        conn.execute(
            "INSERT INTO tasks (task_id, level, layer, title, description, status, target_files_json) "
            "VALUES ('CORRUPT-ROW', 'TASK', 'CORE', 'Whitespace Row', 'test', 'PENDING', '   ')"
        )
        conn.commit()
    sync_out = _sync_unigov_tasks(ws)
    assert sync_out["ok"] is True
    assert sync_out["task_count"] >= 2


def test_02_baseline_sync_timeout_fails_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNICORTEX_BRAIN_MEMORY_DB", str(tmp_path / "brain.db"))
    ws = _make_workspace(tmp_path)

    def _slow_sync(*_args, **_kwargs):
        return {"ok": False, "task_count": 0, "error": "unigov-baseline-sync timed out after 0.1s"}

    with patch("uniforge.activator._sync_unigov_tasks", side_effect=_slow_sync):
        res = CliRunner().invoke(uniforge_cli_app, ["activate", str(ws), "--json"])
    assert res.exit_code == 1
    data = json.loads(res.stdout)
    assert data["ready"] is False
    assert data["gov_status"] == "FAILED"
    assert any("timed out" in e for e in data["errors"])


def test_03_baseline_sync_failure_fails_closed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNICORTEX_BRAIN_MEMORY_DB", str(tmp_path / "brain.db"))
    ws = _make_workspace(tmp_path)
    with patch("uniforge.activator._sync_unigov_tasks", return_value={"ok": False, "task_count": 0, "error": "DB corrupt"}):
        res = CliRunner().invoke(uniforge_cli_app, ["activate", str(ws), "--json"])
    assert res.exit_code == 1
    data = json.loads(res.stdout)
    assert data["ready"] is False
    assert data["gov_status"] == "FAILED"


def test_04_repeated_activation_is_idempotent(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNICORTEX_BRAIN_MEMORY_DB", str(tmp_path / "brain.db"))
    ws = _make_workspace(tmp_path)
    r1 = activate_project(ws, scan_timeout_seconds=3.0)
    r2 = activate_project(ws, scan_timeout_seconds=3.0)
    assert r1["ready"] is True
    assert r2["ready"] is True
    assert r2["gov_status"] == "ACTIVE"
    assert r2["task_count"] == r1["task_count"]


def test_05_uniforge_uniskill_help() -> None:
    res = CliRunner().invoke(uniforge_cli_app, ["uniskill", "--help"])
    assert res.exit_code == 0, res.output
    assert "route" in res.output
    assert "status" in res.output


def test_06_uniforge_uniskill_command_dispatch(tmp_path: Path) -> None:
    res = CliRunner().invoke(uniforge_cli_app, ["uniskill", "route", "Kotlin Khata integer paise"])
    assert res.exit_code == 0, res.output


def test_07_08_09_automatic_ma05_skill_and_memory_context_feeding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws = _make_workspace(tmp_path)
    init_workspace_folders(ws)
    get_db(ws, require_init=False).close()

    # Seed the same registry-bound project database used by the invocation dispatcher.
    from unimemory.project_intelligence.registry import ProjectRegistry

    memory_registry = ProjectRegistry(storage_root=ws / ".uniforge")
    memory_registry.register_project(ws.name, ws)
    eng = memory_registry.open_project_engine(ws.name)
    try:
        eng.set_working(
            key="khata_aging",
            value="KhataAgingSummary enforces Law ACC-001 64-bit integer paise",
        )
        eng.record_episode(
            project=ws.name,
            goal="Implement KhataAgingSummary",
            steps_taken=["Created KhataAgingSummary.kt", "Verified Law ACC-001"],
            errors_encountered=[],
            root_cause_lesson="Use Long integer paise for KhataAgingSummary",
        )
    finally:
        eng.close()

    disp = build_default_dispatcher(ws)
    res = CLIInvocationAdapter(disp).invoke(
        capability_id="unigov.status",
        context_query="KhataAgingSummary Law ACC-001",
    )
    assert res.status == InvocationStatus.COMPLETED
    assert res.context_diagnostics["candidates_evaluated"] >= 1
    assert res.context_diagnostics["selected_count"] >= 1


def test_10_empty_candidate_behavior_never_fabricates(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    mem_db = tmp_path / "empty_brain.db"
    monkeypatch.setenv("UNICORTEX_BRAIN_MEMORY_DB", str(mem_db))

    ws = _make_workspace(tmp_path)
    init_workspace_folders(ws)
    get_db(ws, require_init=False).close()

    with patch("uniskill.registry.DEFAULT_DB_PATH", tmp_path / "nonexistent_skills.db"):
        disp = build_default_dispatcher(ws)
        res = CLIInvocationAdapter(disp).invoke(
            capability_id="unigov.status",
            context_query="zzzz_unmatched_query_xyzzy",
        )
    assert res.status == InvocationStatus.COMPLETED
    assert res.context_diagnostics["candidates_evaluated"] == 0
    assert res.context_diagnostics["selected_count"] == 0


def test_11_context_provenance_and_exclusion_rules(tmp_path: Path) -> None:
    ws = _make_workspace(tmp_path)
    contract = ProgressiveContextContract(
        task_id="t-11",
        task_description="Check security exclusion",
        project_scope=ws.name,
    )
    bad_candidate = ContextCandidate(
        item_id="bad-traversal",
        category=ContextCategory.RETRIEVED_EVIDENCE,
        stage=LoadingStage.STAGE_3_RETRIEVED_EVIDENCE,
        content="secret payload",
        file_path="../../etc/passwd",
        provenance=ContextProvenance(
            source_type="test",
            source_id="bad",
            source_ref="../../etc/passwd",
            retrieval_method="test",
            selection_reason="test",
            epistemic_kind=EpistemicKind.UNVERIFIED_CONTENT,
        ),
    )
    pkg = ProgressiveContextBuilder(workspace_root=ws).build(contract, [bad_candidate])
    assert pkg.diagnostics["selected_count"] == 0
    assert pkg.excluded_items[0].reason == ExclusionReason.SECURITY_REJECTED


def test_12_13_uniforge_invoke_enforces_governance_and_ledger(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("UNICORTEX_BRAIN_MEMORY_DB", str(tmp_path / "brain.db"))
    ws = _make_workspace(tmp_path)
    init_workspace_folders(ws)
    get_db(ws, require_init=False).close()

    runner = CliRunner()
    ok_res = runner.invoke(
        uniforge_cli_app,
        ["invoke", "unigov.status", "--project", str(ws), "--context-query", "status check", "--json"],
    )
    assert ok_res.exit_code == 0, ok_res.output
    ok_data = json.loads(ok_res.stdout)
    assert ok_data["status"] == "COMPLETED"
    ledger = AgentTurnLedger(ws / ".unigov" / "turn_ledger.db", workspace_root=ws)
    valid, _ = ledger.verify_turn_integrity(ok_data["turn_id"])
    assert valid is True

    # Governed capability must remain AUTHORIZATION_PENDING even with context_query
    gov_res = runner.invoke(
        uniforge_cli_app,
        [
            "invoke",
            "unigov.governed.action",
            "--project",
            str(ws),
            "--input-json",
            '{"action":"promote"}',
            "--context-query",
            "promote skill",
            "--json",
        ],
    )
    assert gov_res.exit_code == 2
    gov_data = json.loads(gov_res.stdout)
    assert gov_data["status"] == "AUTHORIZATION_PENDING"
    assert gov_data["exit_code"] == 2


def test_14_uniretail_activation_completes_within_bounded_time() -> None:
    uniretail = Path("/media/uniai/UniAi/PROJECTS_MIGRATED/UniRetail")
    if not uniretail.exists():
        pytest.skip("UniRetail workspace not present")
    t0 = time.monotonic()
    res = CliRunner().invoke(uniforge_cli_app, ["activate", str(uniretail), "--timeout", "3.0", "--json"])
    elapsed = time.monotonic() - t0
    assert res.exit_code == 0, res.output
    data = json.loads(res.stdout)
    assert data["ready"] is True
    assert data["gov_status"] in ("ACTIVE", "INITIALIZED")
    assert elapsed < 15.0, f"Activation took too long: {elapsed:.2f}s"
