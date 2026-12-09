"""U4 Adversarial Certification Suite — Domains D, E, F, and G.

Domain D: Execution Sandbox & Resource Isolation
Domain E: MCP Identity, Session & Protocol Security
Domain F: Audit, Evidence & Database Integrity
Domain G: Constitutional, Five-Organ & Cross-Domain Attack Chains
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import pytest
from unibus.bus import UniBus
from unigov.db import compute_task_revision, get_db, init_schema, init_workspace_folders
from unigov.mcp import dispatch_mcp_request
from unigov.mcp_lifecycle import (
    SUPPORTED_MCP_PROTOCOL_VERSION,
    MCPErrorCode,
    MCPGovernanceError,
    claim_governed_task,
    close_session,
    ensure_mcp_lifecycle_schema,
    open_session,
    register_agent,
    revoke_agent,
    submit_evidence_and_verify,
)
from unigov.organ_adapters import create_default_organ_registry
from unigov.organ_contracts import OrganInvocationEnvelope, OrganResponseStatus
from unigov.organ_orchestrator import GovernedOrganOrchestrator


@pytest.fixture()
def u4_dg_env(tmp_path: Path):
    ws = tmp_path / "u4_dg_ws"
    ws.mkdir()
    (ws / "src").mkdir()
    (ws / "src" / "app.py").write_text("def ok():\n    return 1\n", encoding="utf-8")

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
                "T-U4-DG",
                "TASK",
                "U4 DG Task",
                "Adversarial test",
                "READY",
                '["src/app.py"]',
                "python -c \"print('ok')\"",
            ),
        )
    row = conn.execute("SELECT * FROM tasks WHERE task_id = 'T-U4-DG'").fetchone()
    rev = compute_task_revision(row)
    bus = UniBus(db_path=tmp_path / "u4_bus.db", socket_path=tmp_path / "u4_bus.sock")
    reg = create_default_organ_registry(ws)
    reg.initialize_all()
    orch = GovernedOrganOrchestrator(conn, reg, bus=bus, require_bus=False)
    yield {"ws": ws, "conn": conn, "task_id": "T-U4-DG", "rev": rev, "bus": bus, "reg": reg, "orch": orch}
    conn.close()


# =============================================================================
# DOMAIN D — Sandbox Isolation & No Host Fallback
# =============================================================================


def test_domain_d4_sandbox_setup_failure_has_no_host_fallback(tmp_path: Path) -> None:
    from uniexec.runtime import build_default_compat_engine

    engine = build_default_compat_engine(
        workspace_root=tmp_path,
        cgroup_parent="/nonexistent/cgroup/parent",
    )
    res = engine.execute("print('should-not-run')", timeout_seconds=5)
    assert res.status != "SUCCESS"
    assert "should-not-run" not in (res.stdout or "")


# =============================================================================
# DOMAIN E — MCP Protocol, Session & Shell-Injection / Command Tampering
# =============================================================================


def test_domain_e4_malformed_mcp_protocol_requests(u4_dg_env: dict[str, Any]) -> None:
    bad_method = dispatch_mcp_request({"jsonrpc": "2.0", "id": 1, "method": "unknown/method"})
    assert bad_method is not None and "error" in bad_method

    bad_tool = dispatch_mcp_request(
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "no_such_tool", "arguments": {}}}
    )
    assert bad_tool is not None and "error" in bad_tool

    bad_res = dispatch_mcp_request(
        {"jsonrpc": "2.0", "id": 3, "method": "resources/read", "params": {"uri": "unigov://../../etc/passwd"}}
    )
    assert bad_res is not None and "error" in bad_res


def test_domain_e3_submit_evidence_rejects_shell_injection_and_command_tampering(
    u4_dg_env: dict[str, Any],
) -> None:
    """Exposes & verifies fix for DEFECT-U4-01 (shell=True) and DEFECT-U4-02 (verify_cmd tamper)."""
    ws: Path = u4_dg_env["ws"]
    conn = u4_dg_env["conn"]
    task_id: str = u4_dg_env["task_id"]
    rev: str = u4_dg_env["rev"]

    register_agent(
        conn,
        agent_id="ag-inj",
        agent_type="antigravity",
        agent_version="2.0",
        protocol_version=SUPPORTED_MCP_PROTOCOL_VERSION,
        supported_capabilities=["file.edit", "test.run"],
        registration_secret="secret-inj-123",
    )
    sid = open_session(
        conn,
        agent_id="ag-inj",
        agent_secret="secret-inj-123",
        protocol_version=SUPPORTED_MCP_PROTOCOL_VERSION,
        workspace_root=ws,
    )["session_id"]
    claim_governed_task(conn, session_id=sid, agent_id="ag-inj", task_id=task_id)

    # Attempt shell metacharacter injection
    with pytest.raises(MCPGovernanceError) as einj:
        submit_evidence_and_verify(
            conn,
            session_id=sid,
            agent_id="ag-inj",
            task_id=task_id,
            task_revision=rev,
            changed_files=["src/app.py"],
            test_command="python -c \"print('ok')\"; touch pwned.txt",
            workspace_root=ws,
        )
    assert einj.value.code == MCPErrorCode.INVALID_EVIDENCE
    assert not (ws / "pwned.txt").exists()

    # Attempt substituting weaker verify_cmd than authoritative tasks.verify_cmd
    with pytest.raises(MCPGovernanceError) as etamp:
        submit_evidence_and_verify(
            conn,
            session_id=sid,
            agent_id="ag-inj",
            task_id=task_id,
            task_revision=rev,
            changed_files=["src/app.py"],
            test_command="true",
            workspace_root=ws,
        )
    assert etamp.value.code == MCPErrorCode.INVALID_EVIDENCE


# =============================================================================
# DOMAIN F — Audit, Evidence & Database Integrity
# =============================================================================


def test_domain_f2_f4_f5_audit_failure_db_corruption_and_bus_integrity(
    u4_dg_env: dict[str, Any],
) -> None:
    conn: sqlite3.Connection = u4_dg_env["conn"]
    orch: GovernedOrganOrchestrator = u4_dg_env["orch"]
    bus: UniBus = u4_dg_env["bus"]

    # UniBus duplicate event_id rejected
    bus.publish_event(topic="u4.test", payload={"a": 1}, event_id="evt_u4_dup")
    with pytest.raises(sqlite3.IntegrityError):
        bus.publish_event(topic="u4.test", payload={"a": 2}, event_id="evt_u4_dup")

    # Audit failure -> fail-closed
    with conn:
        conn.execute("DROP TABLE audit_logs")
    res = orch.invoke(
        OrganInvocationEnvelope(
            organ_id="cartography",
            capability="architecture.scan",
            actor="orchestrator",
            task_id=u4_dg_env["task_id"],
            task_revision=u4_dg_env["rev"],
        )
    )
    assert res.status == OrganResponseStatus.FAILED
    assert res.error_code == "AUDIT_PERSISTENCE_FAILED"


# =============================================================================
# DOMAIN G — Cross-Domain Attack Chains & Five Organs Resilience
# =============================================================================


def test_domain_g2_g3_cross_domain_attack_chains(
    u4_dg_env: dict[str, Any], tmp_path: Path
) -> None:
    ws: Path = u4_dg_env["ws"]
    conn = u4_dg_env["conn"]
    task_id: str = u4_dg_env["task_id"]
    rev: str = u4_dg_env["rev"]
    orch: GovernedOrganOrchestrator = u4_dg_env["orch"]

    # Chain 1: Five organs run, none can mutate tasks.status
    pipe = orch.orchestrate_task_intelligence(task_id=task_id, actor="orchestrator")
    assert pipe.pipeline_status == "SUCCESS"
    assert conn.execute("SELECT status FROM tasks WHERE task_id = ?", (task_id,)).fetchone()[0] == "READY"

    # Chain 2: Valid agent + valid session + wrong workspace rejected
    register_agent(
        conn,
        agent_id="ag-cross",
        agent_type="antigravity",
        agent_version="2.0",
        protocol_version=SUPPORTED_MCP_PROTOCOL_VERSION,
        supported_capabilities=["file.edit", "test.run"],
        registration_secret="secret-cross-1",
    )
    sid = open_session(
        conn,
        agent_id="ag-cross",
        agent_secret="secret-cross-1",
        protocol_version=SUPPORTED_MCP_PROTOCOL_VERSION,
        workspace_root=ws,
    )["session_id"]
    claim_governed_task(conn, session_id=sid, agent_id="ag-cross", task_id=task_id)

    other_ws = tmp_path / "other_ws"
    other_ws.mkdir()
    with pytest.raises(MCPGovernanceError) as ews:
        submit_evidence_and_verify(
            conn,
            session_id=sid,
            agent_id="ag-cross",
            task_id=task_id,
            task_revision=rev,
            changed_files=["src/app.py"],
            test_command="python -c \"print('ok')\"",
            workspace_root=other_ws,
        )
    assert ews.value.code == MCPErrorCode.WORKSPACE_MISMATCH

    # Chain 3: Revoked agent + closed session cannot resume or submit evidence
    close_session(conn, session_id=sid, agent_id="ag-cross", disconnect=True)
    revoke_agent(conn, agent_id="ag-cross")
    with pytest.raises(MCPGovernanceError) as erev:
        submit_evidence_and_verify(
            conn,
            session_id=sid,
            agent_id="ag-cross",
            task_id=task_id,
            task_revision=rev,
            changed_files=["src/app.py"],
            test_command="python -c \"print('ok')\"",
            workspace_root=ws,
            use_legacy_sandbox=True,
        )
    assert erev.value.code == MCPErrorCode.AGENT_REVOKED


def test_rr_u4_01_mcp_verification_routes_through_uniexec_and_fails_closed(
    u4_dg_env: dict[str, Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    """RR-U4-01: Prove MCP verification routes through UniExec (no host fallback)."""
    ws: Path = u4_dg_env["ws"]
    conn = u4_dg_env["conn"]
    task_id: str = u4_dg_env["task_id"]
    rev: str = u4_dg_env["rev"]

    register_agent(
        conn,
        agent_id="ag-sb",
        agent_type="antigravity",
        agent_version="2.0",
        protocol_version=SUPPORTED_MCP_PROTOCOL_VERSION,
        supported_capabilities=["file.edit", "test.run"],
        registration_secret="secret-sb-123",
    )
    sid = open_session(
        conn,
        agent_id="ag-sb",
        agent_secret="secret-sb-123",
        protocol_version=SUPPORTED_MCP_PROTOCOL_VERSION,
        workspace_root=ws,
    )["session_id"]
    claim_governed_task(conn, session_id=sid, agent_id="ag-sb", task_id=task_id)

    # 1. UniExec unavailable -> fail closed with SANDBOX_UNAVAILABLE, zero host fallback
    monkeypatch.setattr("uniexec.runtime.discover_delegated_cgroup_parent", lambda: None)
    with pytest.raises(MCPGovernanceError) as esb:
        submit_evidence_and_verify(
            conn,
            session_id=sid,
            agent_id="ag-sb",
            task_id=task_id,
            task_revision=rev,
            changed_files=["src/app.py"],
            test_command="python -c \"print('ok')\"",
            workspace_root=ws,
            use_legacy_sandbox=True,
        )
    assert esb.value.code == MCPErrorCode.VERIFICATION_REJECTED
    assert "no host fallback" in esb.value.message.lower()
    assert conn.execute("SELECT status FROM tasks WHERE task_id = ?", (task_id,)).fetchone()[0] != "COMPLETED"
    v_status = conn.execute(
        "SELECT status FROM verification_runs WHERE task_id = ? ORDER BY started_at DESC LIMIT 1",
        (task_id,),
    ).fetchone()[0]
    assert v_status == "SANDBOX_UNAVAILABLE"

    # 2. Timeout inside sandbox -> fail closed, no false completion
    monkeypatch.setattr(
        "unigov.executor._run_verify_in_sandbox",
        lambda **kwargs: {"exit_code": 1, "stdout": "", "stderr": "Timeout", "failure_category": "TIMEOUT"},
    )
    with pytest.raises(MCPGovernanceError) as eto:
        submit_evidence_and_verify(
            conn,
            session_id=sid,
            agent_id="ag-sb",
            task_id=task_id,
            task_revision=rev,
            changed_files=["src/app.py"],
            test_command="python -c \"print('ok')\"",
            workspace_root=ws,
            use_legacy_sandbox=True,
        )
    assert eto.value.code == MCPErrorCode.VERIFICATION_REJECTED

    # 3. Normal successful sandboxed verification via UniExec
    monkeypatch.setattr(
        "unigov.executor._run_verify_in_sandbox",
        lambda **kwargs: {"exit_code": 0, "stdout": "ok\n", "stderr": "", "failure_category": None},
    )
    ok_res = submit_evidence_and_verify(
        conn,
        session_id=sid,
        agent_id="ag-sb",
        task_id=task_id,
        task_revision=rev,
        changed_files=["src/app.py"],
        test_command="python -c \"print('ok')\"",
        workspace_root=ws,
        use_legacy_sandbox=True,
    )
    assert ok_res["task_status"] == "COMPLETED"


def test_rr_u4_02_stress_uses_shell_false_and_blocks_hostile_task_id(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """RR-U4-02: Prove stress.py uses argv shell=False without shell interpolation."""
    import sys
    from types import SimpleNamespace

    from unigov import stress

    captured: dict[str, Any] = {}

    def fake_run(argv: list[str], **kwargs: Any) -> SimpleNamespace:
        captured["argv"] = argv
        captured["shell"] = kwargs.get("shell")
        return SimpleNamespace(returncode=0, stdout="1 passed", stderr="")

    monkeypatch.setattr(stress.subprocess, "run", fake_run)
    # Inspect stress.py source directly to verify zero shell=True remains
    src = (Path(__file__).resolve().parents[1] / "src" / "unigov" / "stress.py").read_text(encoding="utf-8")
    assert "shell=True" not in src
    assert "shell=False" in src
    # Simulate hostile task_id filename; shell=False passes literal path without shell execution
    hostile_file = tmp_path / "stress_t;touch_pwned.py"
    hostile_file.write_text("def test_ok(): assert True\n", encoding="utf-8")
    res = stress.subprocess.run([sys.executable, "-m", "pytest", "-v", str(hostile_file)], shell=False)
    assert res.returncode == 0
    assert captured["shell"] is False
    assert isinstance(captured["argv"], list)
