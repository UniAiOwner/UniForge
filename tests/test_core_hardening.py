"""Focused hardening tests for UniForge core modules and CLI sub-apps."""

from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import patch

import pytest
from typer.testing import CliRunner

from uniforge.android_engine import AndroidEngine
from uniforge.cli import app as root_cli_app
from uniforge.cli_subapps.android_rag_design import (
    android_app,
    design_app,
    invent_app,
    rag_app,
)
from uniforge.cli_subapps.repo_spec_task import repo_app, spec_app, task_app
from uniforge.genesis import VisionGenesisArchitect
from uniforge.mcp_bridge import UniForgeMcpBridge
from uniforge.planner import SovereignRoadmapPlanner
from uniforge.skill_runtime import ExecutionRequestContract, LiveUniExecPort
from uniforge.sqlite_utils import sqlite_connection


def test_mcp_bridge_rpc_times_out_on_stalled_server(tmp_path: Path) -> None:
    stalled_script = tmp_path / "stalled_mcp.py"
    stalled_script.write_text(
        "import sys, time\n"
        "time.sleep(10)\n",
        encoding="utf-8",
    )
    bridge = UniForgeMcpBridge(aiforge_root=tmp_path, timeout_seconds=1)
    start = time.monotonic()
    with pytest.raises(TimeoutError):
        bridge._rpc(
            [sys.executable, str(stalled_script)],
            [{"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}],
        )
    elapsed = time.monotonic() - start
    assert elapsed < 4.0

    res = bridge.call_tool("any_tool", command=[sys.executable, str(stalled_script)])
    assert res.ok is False
    assert res.error is not None and "TimeoutError" in res.error


def test_planner_path_confinement_and_wal(tmp_path: Path) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()
    outside = tmp_path / "outside.md"
    planner = SovereignRoadmapPlanner(ws)
    tasks = planner.synthesize_master_plan()
    planner.compile_plan_to_unigov(tasks)

    with sqlite_connection(planner.db_path, readonly=True) as conn:
        mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
        assert str(mode).lower() == "wal"

    with pytest.raises(ValueError, match="Path traversal blocked"):
        planner.export_markdown_plan(tasks, Path("../outside.md"))

    link_path = ws / "escape_link.md"
    link_path.symlink_to(outside)
    with pytest.raises(ValueError, match="symlink"):
        planner.export_markdown_plan(tasks, link_path)


def test_genesis_write_if_allowed_blocks_traversal_and_symlinks(tmp_path: Path) -> None:
    target = tmp_path / "proj"
    target.mkdir()
    outside = tmp_path / "outside.txt"
    created: list[str] = []

    with pytest.raises(ValueError, match="Path traversal blocked"):
        VisionGenesisArchitect._write_if_allowed(target, "../outside.txt", "bad", True, created)
    assert not outside.exists()

    symlink_dest = target / "linked.txt"
    symlink_dest.symlink_to(outside)
    with pytest.raises(ValueError, match="symlink"):
        VisionGenesisArchitect._write_if_allowed(target, "linked.txt", "bad", True, created)
    assert not outside.exists()


def test_cli_review_changed_blocks_symlink_and_escape(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    outside_py = tmp_path / "secret_outside.py"
    outside_py.write_text("API_KEY = 'secret'\n", encoding="utf-8")
    escaped_link = repo / "leak.py"
    escaped_link.symlink_to(outside_py)

    fake_proc = subprocess.CompletedProcess(
        args=["git", "status", "--porcelain"],
        returncode=0,
        stdout="?? leak.py\n?? ../secret_outside.py\n",
        stderr="",
    )
    runner = CliRunner()
    with patch("subprocess.run", return_value=fake_proc):
        res = runner.invoke(root_cli_app, ["unireview", str(repo), "--changed", "--json"])
    assert res.exit_code == 0
    assert json.loads(res.stdout.strip()) == []


@pytest.mark.parametrize(
    "bad_package",
    [
        "",
        "singleword",
        "com.bad;rm -rf /",
        "-flag.injection",
        "com.123invalid.app",
    ],
)
def test_android_engine_adb_qa_rejects_invalid_package_name(tmp_path: Path, bad_package: str) -> None:
    apk = tmp_path / "app-debug.apk"
    apk.write_bytes(b"apk")
    report = AndroidEngine().adb_qa(apk, package_name=bad_package)
    assert report.passed is False
    assert "Invalid Android package name" in report.message


def test_skill_runtime_rejects_symlink_and_directory_script_paths(tmp_path: Path) -> None:
    real_script = tmp_path / "real.py"
    real_script.write_text("print('hi')\n", encoding="utf-8")
    link_script = tmp_path / "link.py"
    link_script.symlink_to(real_script)

    executor = LiveUniExecPort(backend=object())
    sym_res = executor.execute_isolated(
        ExecutionRequestContract(
            skill_id="test-skill",
            skill_version="1.0.0",
            script_path=str(link_script),
            task_id="T-1",
            governance_decision_id="gov-1",
            correlation_id="corr-1",
        )
    )
    assert sym_res.executed is False
    assert sym_res.error_code == "INVALID_SCRIPT_PATH"

    dir_res = executor.execute_isolated(
        ExecutionRequestContract(
            skill_id="test-skill",
            skill_version="1.0.0",
            script_path=str(tmp_path),
            task_id="T-2",
            governance_decision_id="gov-2",
            correlation_id="corr-2",
        )
    )
    assert dir_res.executed is False
    assert dir_res.error_code == "SCRIPT_NOT_FOUND"


@pytest.mark.parametrize(
    "subapp",
    [android_app, rag_app, design_app, invent_app, repo_app, spec_app, task_app],
)
def test_cli_subapps_help_smoke(subapp: object) -> None:
    runner = CliRunner()
    res = runner.invoke(subapp, ["--help"])
    assert res.exit_code == 0


def test_cli_subapps_task_status_and_rag_status(tmp_path: Path) -> None:
    runner = CliRunner()
    task_res = runner.invoke(task_app, ["status", "--repo", str(tmp_path), "--json"])
    assert task_res.exit_code == 0
    payload = json.loads(task_res.stdout)
    assert payload["total_tasks"] == 0

    rag_res = runner.invoke(rag_app, ["status", "--json"])
    assert rag_res.exit_code == 0
