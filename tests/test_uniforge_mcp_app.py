"""Tests for UniForge native MCP server & SEP-1865 MCP App UI."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from uniforge.mcp_server import APP_MIME_TYPE, APP_RESOURCE_URI, dispatch_rpc


def test_mcp_initialize_tools_and_resources_contract() -> None:
    init_resp = dispatch_rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init_resp is not None
    assert init_resp["result"]["serverInfo"]["name"] == "uniforge-mcp"

    tools_resp = dispatch_rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    assert tools_resp is not None
    tools = {t["name"]: t for t in tools_resp["result"]["tools"]}

    dash = tools["uniforge_dashboard"]
    assert dash["_meta"]["ui"]["resourceUri"] == APP_RESOURCE_URI
    entrypoints = dash["_meta"]["com.google.antigravity/ui"]["entrypoints"]
    assert {ep["type"] for ep in entrypoints} == {"aux_pane", "global"}

    for app_tool in (
        "app_activate_workspace",
        "app_run_doctor",
        "app_run_unireview",
        "app_get_unireview_details",
        "app_start_task",
        "app_verify_task",
        "app_start_next_task",
        "app_ingest_plan",
    ):
        assert tools[app_tool]["_meta"]["ui"]["visibility"] == ["app"]

    res_list = dispatch_rpc({"jsonrpc": "2.0", "id": 3, "method": "resources/list", "params": {}})
    assert res_list is not None
    resources = res_list["result"]["resources"]
    assert resources[0]["uri"] == APP_RESOURCE_URI
    assert resources[0]["mimeType"] == APP_MIME_TYPE
    assert resources[0]["_meta"]["ui"]["prefersBorder"] is False

    res_read = dispatch_rpc(
        {"jsonrpc": "2.0", "id": 4, "method": "resources/read", "params": {"uri": APP_RESOURCE_URI}}
    )
    assert res_read is not None
    html = res_read["result"]["contents"][0]["text"]
    assert len(html.encode("utf-8")) < 10 * 1024 * 1024
    assert "ui/initialize" in html
    assert '<script src="http' not in html


def test_dashboard_empty_args_and_payload_cap(tmp_path: Path) -> None:
    resp = dispatch_rpc(
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {"name": "uniforge_dashboard", "arguments": {"workspace": str(tmp_path)}},
        }
    )
    assert resp is not None
    result = resp["result"]
    assert result["isError"] is False
    assert result["content"][0]["type"] == "text"
    sc = result["structuredContent"]
    assert sc["project_name"] == tmp_path.name
    assert "git_status" in sc
    assert "checkpoint" in sc
    assert len(json.dumps(result).encode("utf-8")) < 1024 * 1024

    # Verify empty {} args contract also succeeds
    empty_resp = dispatch_rpc(
        {
            "jsonrpc": "2.0",
            "id": 6,
            "method": "tools/call",
            "params": {"name": "uniforge_dashboard", "arguments": {}},
        }
    )
    assert empty_resp is not None
    assert empty_resp["result"]["isError"] is False


def test_stdio_cli_mcp_serve_handshake() -> None:
    payload = "\n".join(
        [
            json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}),
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "ping"}),
        ]
    ) + "\n"
    proc = subprocess.run(
        [sys.executable, "-m", "uniforge.mcp_server"],
        input=payload,
        text=True,
        capture_output=True,
        timeout=15,
        check=True,
    )
    lines = [json.loads(line) for line in proc.stdout.strip().splitlines() if line.strip()]
    assert len(lines) == 2
    assert lines[0]["id"] == 1
    assert lines[1] == {"jsonrpc": "2.0", "id": 2, "result": {}}
