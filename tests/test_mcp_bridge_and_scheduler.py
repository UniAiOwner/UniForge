"""Tests for UniForge <-> AiForge live MCP bridge and AutonomousScheduleRunner."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

from uniforge.mcp_bridge import DEFAULT_AIFORGE_ROOT, UniForgeMcpBridge
from uniforge.scheduler import AutonomousScheduleRunner


def _aiforge_mcp_available() -> bool:
    if (DEFAULT_AIFORGE_ROOT / "src" / "aiforge" / "mcp_server.py").is_file():
        return True
    return (
        importlib.util.find_spec("aiforge") is not None
        and importlib.util.find_spec("aiforge.mcp_server") is not None
    )


@pytest.mark.skipif(
    not _aiforge_mcp_available(),
    reason="External AiForge repo / aiforge.mcp_server not available",
)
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


def test_uniforge_bridge_talks_to_stdio_mcp_server(tmp_path: Path) -> None:
    server_script = tmp_path / "stdio_mcp_server.py"
    server_script.write_text(
        """import json
import sys

for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    msg = json.loads(line)
    req_id = msg.get("id")
    if req_id is None:
        continue
    method = msg.get("method")
    if method == "initialize":
        result = {"protocolVersion": "2024-11-05", "capabilities": {}}
    elif method == "tools/list":
        result = {"tools": [{"name": "ci_echo_tool"}]}
    elif method == "tools/call":
        args = msg.get("params", {}).get("arguments", {})
        payload = {"status": "ok", "echo": args.get("title", "")}
        result = {"content": [{"type": "text", "text": json.dumps(payload)}], "isError": False}
    else:
        result = {}
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": req_id, "result": result}) + "\\n")
    sys.stdout.flush()
""",
        encoding="utf-8",
    )

    bridge = UniForgeMcpBridge(aiforge_root=tmp_path)
    cmd = [sys.executable, str(server_script)]

    tools = bridge.list_tools(command=cmd)
    assert tools == ["ci_echo_tool"]

    res = bridge.call_tool("ci_echo_tool", {"title": "CI Bridge Check"}, command=cmd, server_label="ci-stdio")
    assert res.ok is True
    assert res.payload == {"status": "ok", "echo": "CI Bridge Check"}
    assert '<untrusted-source locator="mcp://ci-stdio/ci_echo_tool">' in res.fenced_text
