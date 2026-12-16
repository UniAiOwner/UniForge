"""Tests for UniForge <-> AiForge live MCP bridge and AutonomousScheduleRunner."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from uniforge.mcp_bridge import UniForgeMcpBridge
from uniforge.scheduler import AutonomousScheduleRunner


def test_uniforge_bridge_talks_live_to_aiforge_mcp(tmp_path: Path) -> None:
    from uniforge.mcp_bridge import DEFAULT_AIFORGE_ROOT

    aiforge_root = DEFAULT_AIFORGE_ROOT
    aiforge_python = aiforge_root / ".venv" / "bin" / "python"
    if not aiforge_python.exists():
        aiforge_python = Path(sys.executable)

    bridge = UniForgeMcpBridge(aiforge_root=aiforge_root)
    cmd = [str(aiforge_python), "-m", "aiforge.mcp_server"]
    env = {
        "AIFORGE_DB_PATH": str(tmp_path / "bridge_aiforge.db"),
        "PYTHONPATH": str(aiforge_root / "src"),
    }

    tools = bridge.list_tools(command=cmd, env_overrides=env)
    assert "aiforge_paradigm_recommend" in tools
    assert "aiforge_causal_evaluate" in tools

    res = bridge.call_tool(
        "aiforge_paradigm_recommend",
        {"title": "UniForge Bridge Test", "objective": "Offline verification"},
        command=cmd,
        env_overrides=env,
    )
    assert res.ok is True
    assert res.payload is not None
    assert res.payload["status"] == "ok"
    assert "<untrusted-source" in res.fenced_text


def test_autonomous_schedule_runner_persists_and_runs_due_jobs(tmp_path: Path) -> None:
    runner = AutonomousScheduleRunner(tmp_path)
    runner.add_job("echo-check", f"{sys.executable} -c \"print('scheduled-ok')\"", interval_minutes=60)
    jobs = runner.list_jobs()
    assert len(jobs) == 1
    assert jobs[0].name == "echo-check"

    report = runner.run_due_jobs(now_epoch=10000.0)
    assert report.checked == 1
    assert report.executed == 1
    assert report.results[0]["ok"] is True
    assert "scheduled-ok" in report.results[0]["summary"]

    # Not due again 10 minutes later
    report2 = runner.run_due_jobs(now_epoch=10600.0)
    assert report2.executed == 0

    # Disallowed executable is blocked by allowlist
    runner.add_job("bad-cmd", "sh -c 'echo blocked'", interval_minutes=60)
    report3 = runner.run_due_jobs(force=True)
    bad = [r for r in report3.results if r["name"] == "bad-cmd"][0]
    assert bad["ok"] is False
    assert "allowlist" in bad["summary"]
