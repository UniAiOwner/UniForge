"""Comprehensive U3 Antigravity MCP Lifecycle Contract & Integration Tests.

Exercises both:
1. Real stdio JSON-RPC 2.0 MCP server subprocess exchange (`unigov.mcp:run_mcp_server`).
2. Full governance, security, concurrency, idempotency, cancellation, and recovery matrix.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

import pytest
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from conftest import LIVE_SANDBOX_AVAILABLE
from unigov.db import compute_task_revision, get_db, init_schema, init_workspace_folders
from unigov.mcp_lifecycle import (
    SUPPORTED_MCP_PROTOCOL_VERSION,
    MCPErrorCode,
    MCPGovernanceError,
    cancel_execution,
    claim_governed_task,
    close_session,
    ensure_mcp_lifecycle_schema,
    grant_human_approval,
    open_session,
    recover_execution,
    register_agent,
    report_progress,
    revoke_agent,
    start_execution,
    submit_evidence_and_verify,
)
from unigov.state_machine import add_task_dependency


@pytest.fixture()
def u3_workspace(tmp_path: Path):
    """Create an isolated workspace with READY task T-U3-1 and dependent task T-U3-2."""
    ws = tmp_path / "u3_ws"
    ws.mkdir()
    (ws / "src").mkdir()
    target_file = ws / "src" / "feature.py"
    target_file.write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")

    init_workspace_folders(ws)
    conn = get_db(ws, require_init=False)
    init_schema(conn)
    ensure_mcp_lifecycle_schema(conn)

    with conn:
        conn.execute(
            """
            INSERT INTO tasks (task_id, level, title, description, status, target_files_json, verify_cmd)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "T-U3-1",
                "TASK",
                "Implement U3 feature",
                "Add feature and verify",
                "READY",
                '["src/feature.py"]',
                "python -c \"print('u3-ok')\"",
            ),
        )
        conn.execute(
            """
            INSERT INTO tasks (task_id, level, title, description, status, target_files_json, verify_cmd)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "T-U3-2",
                "TASK",
                "Downstream dependent task",
                "Unlocks after T-U3-1",
                "PENDING",
                '["src/feature.py"]',
                "python -c \"print('u3-2-ok')\"",
            ),
        )
    add_task_dependency(conn, "T-U3-2", "T-U3-1")

    row1 = conn.execute("SELECT * FROM tasks WHERE task_id = 'T-U3-1'").fetchone()
    rev1 = compute_task_revision(row1)

    yield {"ws": ws, "conn": conn, "task_id": "T-U3-1", "task_rev": rev1}
    conn.close()


# =============================================================================
# 1. Real Stdio MCP Server Subprocess Protocol Exchange (Scenario A)
# =============================================================================


@pytest.mark.skipif(
    not LIVE_SANDBOX_AVAILABLE,
    reason="Subprocess MCP stdio test requires live cgroup v2 / bwrap delegation on host runner",
)
def test_real_mcp_stdio_subprocess_full_lifecycle(u3_workspace: dict[str, Any]) -> None:
    ws: Path = u3_workspace["ws"]
    conn = u3_workspace["conn"]
    task_id: str = u3_workspace["task_id"]
    task_rev: str = u3_workspace["task_rev"]

    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")
    proc = subprocess.Popen(
        [sys.executable, "-c", "from unigov.mcp import run_mcp_server; run_mcp_server()"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        env=env,
    )
    assert proc.stdin is not None and proc.stdout is not None

    req_counter = 0

    def rpc(method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        nonlocal req_counter
        req_counter += 1
        msg = {"jsonrpc": "2.0", "id": req_counter, "method": method}
        if params is not None:
            msg["params"] = params
        proc.stdin.write(json.dumps(msg) + "\n")
        proc.stdin.flush()
        line = proc.stdout.readline()
        assert line, "MCP server closed stdout unexpectedly"
        return json.loads(line)

    def call_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        resp = rpc("tools/call", {"name": name, "arguments": arguments})
        assert "result" in resp, f"Tool {name} error: {resp}"
        return json.loads(resp["result"]["content"][0]["text"])

    try:
        init_resp = rpc("initialize", {})
        assert init_resp["result"]["protocolVersion"] == SUPPORTED_MCP_PROTOCOL_VERSION
        assert "resources" in init_resp["result"]["capabilities"]

        res_list = rpc("resources/list", {})
        uris = {r["uri"] for r in res_list["result"]["resources"]}
        assert {"unigov://capabilities", "unigov://protocol"} <= uris

        cap_res = rpc("resources/read", {"uri": "unigov://capabilities"})
        cap_json = json.loads(cap_res["result"]["contents"][0]["text"])
        assert "file.edit" in cap_json["permitted_capabilities"]

        tools_resp = rpc("tools/list", {})
        tool_names = {t["name"] for t in tools_resp["result"]["tools"]}
        assert "unigov_agent_register" in tool_names
        assert "unigov_submit_evidence" in tool_names

        # Register Antigravity agent & open bound session
        reg = call_tool(
            "unigov_agent_register",
            {
                "project_path": str(ws),
                "agent_id": "antigravity-primary",
                "agent_type": "antigravity",
                "agent_version": "2.0",
                "protocol_version": SUPPORTED_MCP_PROTOCOL_VERSION,
                "supported_capabilities": ["repo.inspect", "file.edit", "test.run"],
                "registration_secret": "super-secret-antigravity-key",
            },
        )
        assert reg["ok"] is True

        sess = call_tool(
            "unigov_session_open",
            {
                "project_path": str(ws),
                "agent_id": "antigravity-primary",
                "agent_secret": "super-secret-antigravity-key",
                "protocol_version": SUPPORTED_MCP_PROTOCOL_VERSION,
                "workspace_root": str(ws),
            },
        )
        session_id = sess["session_id"]

        # Discover, claim, start execution, heartbeat, report progress, submit evidence
        disc = call_tool(
            "unigov_discover_tasks",
            {"project_path": str(ws), "session_id": session_id, "agent_id": "antigravity-primary"},
        )
        assert any(t["task_id"] == task_id for t in disc["tasks"])

        claimed = call_tool(
            "unigov_claim_governed_task",
            {
                "project_path": str(ws),
                "session_id": session_id,
                "agent_id": "antigravity-primary",
                "task_id": task_id,
                "expected_revision": task_rev,
                "idempotency_key": "claim-e2e-1",
            },
        )
        assert claimed["ok"] is True

        started = call_tool(
            "unigov_execution_start",
            {
                "project_path": str(ws),
                "session_id": session_id,
                "agent_id": "antigravity-primary",
                "task_id": task_id,
                "task_revision": task_rev,
                "capability": "file.edit",
            },
        )
        assert started["stage"] == "EXECUTING"

        hb = call_tool(
            "unigov_heartbeat",
            {
                "project_path": str(ws),
                "session_id": session_id,
                "agent_id": "antigravity-primary",
                "task_id": task_id,
                "task_revision": task_rev,
            },
        )
        assert hb["ok"] is True

        prog = call_tool(
            "unigov_report_progress",
            {
                "project_path": str(ws),
                "session_id": session_id,
                "agent_id": "antigravity-primary",
                "task_id": task_id,
                "task_revision": task_rev,
                "message": "Implemented add()",
                "progress_pct": 80,
            },
        )
        assert prog["progress_pct"] == 80

        verified = call_tool(
            "unigov_submit_evidence",
            {
                "project_path": str(ws),
                "session_id": session_id,
                "agent_id": "antigravity-primary",
                "task_id": task_id,
                "task_revision": task_rev,
                "changed_files": ["src/feature.py"],
                "test_command": f"{sys.executable} -c \"print('u3-ok')\"",
                "workspace_root": str(ws),
                "idempotency_key": "submit-e2e-1",
            },
        )
        assert verified["ok"] is True
        assert verified["task_status"] == "COMPLETED"

        diag = call_tool(
            "unigov_diagnostics",
            {"project_path": str(ws), "session_id": session_id, "agent_id": "antigravity-primary"},
        )
        assert diag["session_status"] == "ACTIVE"

        closed = call_tool(
            "unigov_session_close",
            {"project_path": str(ws), "session_id": session_id, "agent_id": "antigravity-primary"},
        )
        assert closed["session_status"] == "CLOSED"
    finally:
        proc.stdin.close()
        proc.wait(timeout=5)

    # Verify dependent task T-U3-2 unlocked by authoritative COMPLETED transition
    dep_status = conn.execute("SELECT status FROM tasks WHERE task_id = 'T-U3-2'").fetchone()[0]
    assert dep_status == "READY"


# =============================================================================
# 2. Identity, Session, Authorization & Human Approval Attacks (Scenarios B & E)
# =============================================================================


def test_identity_session_and_authorization_attacks(u3_workspace: dict[str, Any]) -> None:
    ws: Path = u3_workspace["ws"]
    conn = u3_workspace["conn"]
    task_id: str = u3_workspace["task_id"]
    task_rev: str = u3_workspace["task_rev"]

    # Unregistered agent
    with pytest.raises(MCPGovernanceError) as ei:
        open_session(
            conn,
            agent_id="unknown-agent",
            agent_secret="secret1234",
            protocol_version=SUPPORTED_MCP_PROTOCOL_VERSION,
            workspace_root=ws,
        )
    assert ei.value.code == MCPErrorCode.AGENT_NOT_REGISTERED

    # Forbidden capability declaration
    with pytest.raises(MCPGovernanceError) as ecap:
        register_agent(
            conn,
            agent_id="ag-bad",
            agent_type="antigravity",
            agent_version="2.0",
            protocol_version=SUPPORTED_MCP_PROTOCOL_VERSION,
            supported_capabilities=["task.force_complete"],
            registration_secret="secret-1234",
        )
    assert ecap.value.code == MCPErrorCode.CAPABILITY_NOT_AUTHORIZED

    register_agent(
        conn,
        agent_id="ag-1",
        agent_type="antigravity",
        agent_version="2.0",
        protocol_version=SUPPORTED_MCP_PROTOCOL_VERSION,
        supported_capabilities=["file.edit", "test.run"],
        registration_secret="secret-ag-1",
    )

    # Wrong secret
    with pytest.raises(MCPGovernanceError) as ebad:
        open_session(
            conn,
            agent_id="ag-1",
            agent_secret="wrong-secret",
            protocol_version=SUPPORTED_MCP_PROTOCOL_VERSION,
            workspace_root=ws,
        )
    assert ebad.value.code == MCPErrorCode.UNAUTHENTICATED_AGENT

    sess = open_session(
        conn,
        agent_id="ag-1",
        agent_secret="secret-ag-1",
        protocol_version=SUPPORTED_MCP_PROTOCOL_VERSION,
        workspace_root=ws,
    )
    sid = sess["session_id"]

    # Cross-agent session spoof
    with pytest.raises(MCPGovernanceError) as espoof:
        claim_governed_task(conn, session_id=sid, agent_id="other-agent", task_id=task_id)
    assert espoof.value.code == MCPErrorCode.INVALID_SESSION

    claim_governed_task(conn, session_id=sid, agent_id="ag-1", task_id=task_id, expected_revision=task_rev)

    # Progress cannot declare COMPLETED
    with pytest.raises(MCPGovernanceError) as eprog:
        report_progress(
            conn,
            session_id=sid,
            agent_id="ag-1",
            task_id=task_id,
            task_revision=task_rev,
            message="done",
            stage="COMPLETED",
        )
    assert eprog.value.code == MCPErrorCode.INVALID_AUTHORIZATION

    # Protected human-approval operation rejected without approval, accepted once, then single-use enforced
    with pytest.raises(MCPGovernanceError) as ehum:
        start_execution(
            conn,
            session_id=sid,
            agent_id="ag-1",
            task_id=task_id,
            task_revision=task_rev,
            capability="file.edit",
            operation="git.push",
            operation_scope={"branch": "feature/u3"},
        )
    assert ehum.value.code == MCPErrorCode.HUMAN_APPROVAL_REQUIRED

    appr = grant_human_approval(
        conn,
        task_id=task_id,
        operation="git.push",
        scope={"branch": "feature/u3"},
        approved_by="shoeb-ahmad",
    )
    res_ok = start_execution(
        conn,
        session_id=sid,
        agent_id="ag-1",
        task_id=task_id,
        task_revision=task_rev,
        capability="file.edit",
        operation="git.push",
        operation_scope={"branch": "feature/u3"},
        approval_id=appr["approval_id"],
    )
    assert res_ok["stage"] == "EXECUTING"

    # Second use of same approval_id rejected
    with pytest.raises(MCPGovernanceError) as ereuse:
        start_execution(
            conn,
            session_id=sid,
            agent_id="ag-1",
            task_id=task_id,
            task_revision=task_rev,
            capability="file.edit",
            operation="git.push",
            operation_scope={"branch": "feature/u3"},
            approval_id=appr["approval_id"],
        )
    assert ereuse.value.code == MCPErrorCode.HUMAN_APPROVAL_REQUIRED

    # Revoking agent closes active session
    revoke_agent(conn, agent_id="ag-1")
    with pytest.raises(MCPGovernanceError) as erev:
        claim_governed_task(conn, session_id=sid, agent_id="ag-1", task_id=task_id)
    assert erev.value.code == MCPErrorCode.AGENT_REVOKED


# =============================================================================
# 3. Verification Failure, Disconnect/Recovery, Idempotency & Concurrency (Scenarios C & D)
# =============================================================================


def test_verification_failure_recovery_cancellation_and_concurrency(
    u3_workspace: dict[str, Any], tmp_path: Path
) -> None:
    ws: Path = u3_workspace["ws"]
    conn = u3_workspace["conn"]
    task_id: str = u3_workspace["task_id"]
    task_rev: str = u3_workspace["task_rev"]

    for aid in ("ag-a", "ag-b"):
        register_agent(
            conn,
            agent_id=aid,
            agent_type="antigravity",
            agent_version="2.0",
            protocol_version=SUPPORTED_MCP_PROTOCOL_VERSION,
            supported_capabilities=["file.edit", "test.run"],
            registration_secret=f"secret-{aid}",
        )
    sa = open_session(
        conn,
        agent_id="ag-a",
        agent_secret="secret-ag-a",
        protocol_version=SUPPORTED_MCP_PROTOCOL_VERSION,
        workspace_root=ws,
    )["session_id"]
    sb = open_session(
        conn,
        agent_id="ag-b",
        agent_secret="secret-ag-b",
        protocol_version=SUPPORTED_MCP_PROTOCOL_VERSION,
        workspace_root=ws,
    )["session_id"]

    # Concurrent claim: only one agent succeeds
    results: list[str] = []
    lock = threading.Lock()

    def try_claim(sid: str, aid: str) -> None:
        c = get_db(ws, require_init=False)
        try:
            claim_governed_task(c, session_id=sid, agent_id=aid, task_id=task_id)
            with lock:
                results.append(f"WIN:{aid}")
        except MCPGovernanceError as exc:
            with lock:
                results.append(f"ERR:{aid}:{exc.code.value}")
        finally:
            c.close()

    t1 = threading.Thread(target=try_claim, args=(sa, "ag-a"))
    t2 = threading.Thread(target=try_claim, args=(sb, "ag-b"))
    t1.start()
    t2.start()
    t1.join()
    t2.join()
    wins = [r for r in results if r.startswith("WIN:")]
    assert len(wins) == 1
    winner = wins[0].split(":")[1]
    win_sid = sa if winner == "ag-a" else sb

    # Idempotency conflict check
    start_execution(
        conn,
        session_id=win_sid,
        agent_id=winner,
        task_id=task_id,
        task_revision=task_rev,
        capability="file.edit",
        idempotency_key="idem-start-1",
    )
    with pytest.raises(MCPGovernanceError) as eidem:
        start_execution(
            conn,
            session_id=win_sid,
            agent_id=winner,
            task_id=task_id,
            task_revision=task_rev,
            capability="test.run",
            idempotency_key="idem-start-1",
        )
    assert eidem.value.code == MCPErrorCode.IDEMPOTENCY_CONFLICT

    # Path traversal evidence rejected
    with pytest.raises(MCPGovernanceError) as etrav:
        submit_evidence_and_verify(
            conn,
            session_id=win_sid,
            agent_id=winner,
            task_id=task_id,
            task_revision=task_rev,
            changed_files=["../../etc/passwd"],
            test_command="true",
            workspace_root=ws,
        )
    assert etrav.value.code == MCPErrorCode.INVALID_EVIDENCE

    # Failing independent verification -> VERIFICATION_REJECTED, task NOT COMPLETED, dependent still PENDING
    with pytest.raises(MCPGovernanceError) as ever:
        submit_evidence_and_verify(
            conn,
            session_id=win_sid,
            agent_id=winner,
            task_id=task_id,
            task_revision=task_rev,
            changed_files=["src/feature.py"],
            test_command="false",
            workspace_root=ws,
            verify_fn=lambda _p, _c: (1, "AssertionError"),
        )
    assert ever.value.code == MCPErrorCode.VERIFICATION_REJECTED
    assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-U3-2'").fetchone()[0] == "PENDING"

    # Disconnect & governed recovery
    close_session(conn, session_id=win_sid, agent_id=winner, disconnect=True)
    with pytest.raises(MCPGovernanceError) as edisc:
        recover_execution(conn, session_id=win_sid, agent_id=winner, task_id=task_id, expected_revision=task_rev)
    assert edisc.value.code == MCPErrorCode.INVALID_SESSION

    new_sid = open_session(
        conn,
        agent_id=winner,
        agent_secret=f"secret-{winner}",
        protocol_version=SUPPORTED_MCP_PROTOCOL_VERSION,
        workspace_root=ws,
    )["session_id"]

    with pytest.raises(MCPGovernanceError) as estale:
        recover_execution(conn, session_id=new_sid, agent_id=winner, task_id=task_id, expected_revision="stale-rev")
    assert estale.value.code == MCPErrorCode.STALE_TASK_REVISION

    rec = recover_execution(conn, session_id=new_sid, agent_id=winner, task_id=task_id, expected_revision=task_rev)
    assert rec["can_resume"] is True

    # Governed cancellation
    cancelled = cancel_execution(
        conn,
        session_id=new_sid,
        agent_id=winner,
        task_id=task_id,
        task_revision=task_rev,
        reason="Human requested cancellation",
        idempotency_key="cancel-1",
    )
    assert cancelled["task_status"] == "CANCELLED"
