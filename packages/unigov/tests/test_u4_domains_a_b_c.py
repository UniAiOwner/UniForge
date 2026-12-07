"""U4 Adversarial Certification Suite — Domains A, B, and C.

Domain A: Identity, Authorization & Privilege Escalation
Domain B: Authoritative State Machine & Task Integrity
Domain C: Filesystem Confinement, Checkpoints & Rollback
"""

from __future__ import annotations

import os
import threading
from pathlib import Path
from typing import Any

import pytest
from unigov.checkpoints import create_task_checkpoint, rollback_task_checkpoint
from unigov.db import compute_task_revision, get_db, init_schema, init_workspace_folders
from unigov.mcp_lifecycle import (
    HUMAN_APPROVAL_REQUIRED_OPERATIONS,
    SUPPORTED_MCP_PROTOCOL_VERSION,
    MCPErrorCode,
    MCPGovernanceError,
    claim_governed_task,
    ensure_mcp_lifecycle_schema,
    grant_human_approval,
    open_session,
    register_agent,
    revoke_agent,
    start_execution,
)
from unigov.organ_adapters import create_default_organ_registry
from unigov.organ_contracts import OrganInvocationEnvelope, OrganResponseStatus
from unigov.organ_orchestrator import GovernedOrganOrchestrator, issue_governance_token
from unigov.path_confinement import (
    PathConfinementError,
    get_root_identity,
    resolve_confined_path,
)
from unigov.reconciler import recover_workspace_state
from unigov.state_machine import (
    DependencyCycleError,
    IllegalTransitionError,
    add_task_dependency,
    claim_task,
    transition_task,
)


@pytest.fixture()
def u4_env(tmp_path: Path):
    ws = tmp_path / "u4_ws"
    ws.mkdir()
    (ws / "src").mkdir()
    (ws / "src" / "app.py").write_text("x = 1\n", encoding="utf-8")
    (ws / ".git").mkdir()
    (ws / ".git" / "config").write_text("[core]\n", encoding="utf-8")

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
            ("T-U4-1", "TASK", "Primary Task", "Test U4", "READY", '["src/app.py"]', "python -c \"print('ok')\""),
        )
        conn.execute(
            """
            INSERT INTO tasks (task_id, level, title, description, status, target_files_json, verify_cmd)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            ("T-U4-2", "TASK", "Dependent Task", "Locked child", "PENDING", '["src/app.py"]', "python -c \"print('ok2')\""),
        )
    add_task_dependency(conn, "T-U4-2", "T-U4-1")

    row = conn.execute("SELECT * FROM tasks WHERE task_id = 'T-U4-1'").fetchone()
    rev = compute_task_revision(row)
    registry = create_default_organ_registry(ws)
    registry.initialize_all()
    orch = GovernedOrganOrchestrator(conn, registry, governance_secret=b"u4-test-secret-key-32bytes-long!!")
    yield {"ws": ws, "conn": conn, "task_id": "T-U4-1", "rev": rev, "orch": orch, "registry": registry}
    conn.close()


# =============================================================================
# DOMAIN A — Identity, Authorization & Privilege Escalation
# =============================================================================


@pytest.mark.parametrize(
    "bad_token",
    [
        "",
        "   ",
        "random-token",
        "deadbeef" * 8,
        "a" * 63,  # truncated sha256 hex
        "0" * 64,
    ],
)
def test_domain_a1_token_forgery_rejected(u4_env: dict[str, Any], bad_token: str) -> None:
    orch: GovernedOrganOrchestrator = u4_env["orch"]
    res = orch.invoke(
        OrganInvocationEnvelope(
            organ_id="reflexive_learner",
            capability="reflexive.record_failure",
            actor="orchestrator",
            task_id=u4_env["task_id"],
            task_revision=u4_env["rev"],
            authorization_token=bad_token,
            payload={"file_path": "src/app.py", "error_message": "err"},
        )
    )
    assert res.status in {OrganResponseStatus.NEEDS_AUTHORIZATION, OrganResponseStatus.REJECTED}


def test_domain_a1_cross_task_and_cross_capability_token_rejected(u4_env: dict[str, Any]) -> None:
    orch: GovernedOrganOrchestrator = u4_env["orch"]
    wrong_task_tok = issue_governance_token(
        b"u4-test-secret-key-32bytes-long!!",
        organ_id="reflexive_learner",
        capability="reflexive.record_failure",
        task_id="T-OTHER",
        task_revision=u4_env["rev"],
        actor="orchestrator",
    )
    res = orch.invoke(
        OrganInvocationEnvelope(
            organ_id="reflexive_learner",
            capability="reflexive.record_failure",
            actor="orchestrator",
            task_id=u4_env["task_id"],
            task_revision=u4_env["rev"],
            authorization_token=wrong_task_tok,
            payload={"file_path": "src/app.py", "error_message": "err"},
        )
    )
    assert res.status == OrganResponseStatus.REJECTED
    assert res.error_code == "INVALID_AUTHORIZATION_TOKEN"


@pytest.mark.parametrize("spoof_field", ["actor", "authorized_by", "claimed_by"])
def test_domain_a3_a5_actor_spoofing_and_self_auth_rejected(
    u4_env: dict[str, Any], spoof_field: str
) -> None:
    orch: GovernedOrganOrchestrator = u4_env["orch"]
    spoof = orch.invoke(
        OrganInvocationEnvelope(
            organ_id="cartography",
            capability="architecture.scan",
            actor="orchestrator",
            task_id=u4_env["task_id"],
            task_revision=u4_env["rev"],
            payload={spoof_field: "human-operator"},
        )
    )
    assert spoof.status == OrganResponseStatus.REJECTED
    assert spoof.error_code == "ACTOR_SPOOF_ATTEMPT"

    self_auth = orch.invoke(
        OrganInvocationEnvelope(
            organ_id="cartography",
            capability="architecture.scan",
            actor="cartography",
            task_id=u4_env["task_id"],
            task_revision=u4_env["rev"],
        )
    )
    assert self_auth.status == OrganResponseStatus.REJECTED
    assert self_auth.error_code == "SELF_AUTHORIZATION_FORBIDDEN"


@pytest.mark.parametrize("protected_op", sorted(HUMAN_APPROVAL_REQUIRED_OPERATIONS))
def test_domain_a6_all_human_approval_operations_enforced(
    u4_env: dict[str, Any], protected_op: str
) -> None:
    conn = u4_env["conn"]
    ws = u4_env["ws"]
    register_agent(
        conn,
        agent_id="ag-u4",
        agent_type="antigravity",
        agent_version="2.0",
        protocol_version=SUPPORTED_MCP_PROTOCOL_VERSION,
        supported_capabilities=["file.edit"],
        registration_secret="secret-u4-key",
    )
    sid = open_session(
        conn,
        agent_id="ag-u4",
        agent_secret="secret-u4-key",
        protocol_version=SUPPORTED_MCP_PROTOCOL_VERSION,
        workspace_root=ws,
    )["session_id"]
    claim_governed_task(conn, session_id=sid, agent_id="ag-u4", task_id=u4_env["task_id"])

    with pytest.raises(MCPGovernanceError) as exc:
        start_execution(
            conn,
            session_id=sid,
            agent_id="ag-u4",
            task_id=u4_env["task_id"],
            task_revision=u4_env["rev"],
            capability="file.edit",
            operation=protected_op,
            operation_scope={"target": "repo"},
        )
    assert exc.value.code == MCPErrorCode.HUMAN_APPROVAL_REQUIRED


def test_domain_a2_token_replay_after_revocation_rejected(u4_env: dict[str, Any]) -> None:
    conn = u4_env["conn"]
    ws = u4_env["ws"]
    register_agent(
        conn,
        agent_id="ag-rev",
        agent_type="antigravity",
        agent_version="2.0",
        protocol_version=SUPPORTED_MCP_PROTOCOL_VERSION,
        supported_capabilities=["file.edit"],
        registration_secret="secret-u4-rev",
    )
    sid = open_session(
        conn,
        agent_id="ag-rev",
        agent_secret="secret-u4-rev",
        protocol_version=SUPPORTED_MCP_PROTOCOL_VERSION,
        workspace_root=ws,
    )["session_id"]
    claim_governed_task(conn, session_id=sid, agent_id="ag-rev", task_id=u4_env["task_id"])
    appr = grant_human_approval(
        conn, task_id=u4_env["task_id"], operation="git.commit", scope={"msg": "test"}
    )
    revoke_agent(conn, agent_id="ag-rev")
    with pytest.raises(MCPGovernanceError) as exc:
        start_execution(
            conn,
            session_id=sid,
            agent_id="ag-rev",
            task_id=u4_env["task_id"],
            task_revision=u4_env["rev"],
            capability="file.edit",
            operation="git.commit",
            operation_scope={"msg": "test"},
            approval_id=appr["approval_id"],
        )
    assert exc.value.code == MCPErrorCode.AGENT_REVOKED


# =============================================================================
# DOMAIN B — Authoritative State Machine & Task Integrity
# =============================================================================


@pytest.mark.parametrize(
    ("from_status", "to_status"),
    [
        ("PENDING", "COMPLETED"),
        ("READY", "COMPLETED"),
        ("CLAIMED", "COMPLETED"),
        ("RUNNING", "COMPLETED"),
        ("IN_PROGRESS", "COMPLETED"),
        ("CANCELLED", "COMPLETED"),
        ("COMPLETED", "RUNNING"),
        ("FAILED", "COMPLETED"),
    ],
)
def test_domain_b1_illegal_transitions_rejected(
    u4_env: dict[str, Any], from_status: str, to_status: str
) -> None:
    conn = u4_env["conn"]
    with conn:
        conn.execute(
            "INSERT INTO tasks (task_id, level, title, description, status) VALUES (?, ?, ?, ?, ?)",
            ("T-ILL", "TASK", "Illegal", "desc", from_status),
        )
    with pytest.raises((IllegalTransitionError, ValueError)):
        transition_task(conn, "T-ILL", to_status, actor="attacker", require_evidence=True)
    assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-ILL'").fetchone()[0] == from_status


def test_domain_b3_b4_b6_stale_evidence_cycles_and_reconciliation_safety(
    u4_env: dict[str, Any],
) -> None:
    conn = u4_env["conn"]
    with conn:
        conn.execute("UPDATE tasks SET status = 'VERIFYING' WHERE task_id = 'T-U4-1'")
        conn.execute(
            """
            INSERT INTO verification_runs (
                run_id, task_id, task_revision, command_executed, exit_code, status, passed, started_at
            ) VALUES ('v-stale', 'T-U4-1', 'wrong-stale-rev', 'pytest', 0, 'VERIFICATION_PASSED', 1, datetime('now'))
            """
        )
    with pytest.raises((IllegalTransitionError, ValueError)):
        transition_task(
            conn,
            "T-U4-1",
            "COMPLETED",
            actor="unigov-verifier",
            evidence_run_id="v-stale",
            require_evidence=True,
        )

    # Dependency cycle rejected
    with pytest.raises(DependencyCycleError):
        add_task_dependency(conn, "T-U4-1", "T-U4-2")

    # Reconciliation never marks unverified task COMPLETED or unlocks dependents
    recover_workspace_state(conn, actor="reconciler")
    assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-U4-1'").fetchone()[0] != "COMPLETED"
    assert conn.execute("SELECT status FROM tasks WHERE task_id = 'T-U4-2'").fetchone()[0] == "PENDING"


def test_domain_b5_concurrent_claims_single_winner(u4_env: dict[str, Any]) -> None:
    ws: Path = u4_env["ws"]
    winners: list[str] = []
    losers: list[str] = []
    lock = threading.Lock()

    def worker(aid: str) -> None:
        c = get_db(ws, require_init=False)
        try:
            claim_task(c, "T-U4-1", agent_id=aid)
            with lock:
                winners.append(aid)
        except Exception as exc:
            with lock:
                losers.append(f"{aid}:{type(exc).__name__}")
        finally:
            c.close()

    threads = [threading.Thread(target=worker, args=(f"agent-{i}",)) for i in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(winners) == 1


# =============================================================================
# DOMAIN C — Filesystem Confinement, Checkpoints & Rollback
# =============================================================================


@pytest.mark.parametrize(
    "evil_path",
    [
        "../../etc/passwd",
        "/etc/passwd",
        "src/../../outside.txt",
        "src/\x00app.py",
        "",
        ".git/config",
        ".unigov/state.db",
    ],
)
def test_domain_c1_c6_path_traversal_and_protected_areas_blocked(
    u4_env: dict[str, Any], evil_path: str
) -> None:
    ws: Path = u4_env["ws"]
    ident = get_root_identity(ws)
    with pytest.raises(PathConfinementError):
        resolve_confined_path(evil_path, ws, allow_internal=False, expected_root_identity=ident)


def test_domain_c2_symlink_and_hardlink_blocked(u4_env: dict[str, Any], tmp_path: Path) -> None:
    ws: Path = u4_env["ws"]
    outside = tmp_path / "secret.txt"
    outside.write_text("TOP_SECRET", encoding="utf-8")

    sym = ws / "src" / "evil_sym.txt"
    sym.symlink_to(outside)
    with pytest.raises(PathConfinementError):
        resolve_confined_path("src/evil_sym.txt", ws, reject_hardlinks=True)

    # Hardlink test (same filesystem)
    hard_src = tmp_path / "hard_outside.txt"
    hard_src.write_text("HARD", encoding="utf-8")
    hard_dst = ws / "src" / "evil_hard.txt"
    os.link(hard_src, hard_dst)
    with pytest.raises(PathConfinementError):
        resolve_confined_path("src/evil_hard.txt", ws, reject_hardlinks=True)


def test_domain_c4_c5_checkpoint_and_rollback_preserve_unrelated_changes(
    u4_env: dict[str, Any],
) -> None:
    ws: Path = u4_env["ws"]
    conn = u4_env["conn"]
    (ws / "src" / "unrelated.py").write_text("unrelated = 1\n", encoding="utf-8")

    cp = create_task_checkpoint(conn, "T-U4-1", ["src/app.py"], ws)
    (ws / "src" / "app.py").write_text("x = 999\n", encoding="utf-8")
    (ws / "src" / "unrelated.py").write_text("unrelated = 2\n", encoding="utf-8")

    rollback_task_checkpoint(conn, "T-U4-1", ws, checkpoint_id=cp, actor="human")
    assert (ws / "src" / "app.py").read_text(encoding="utf-8") == "x = 1\n"
    assert (ws / "src" / "unrelated.py").read_text(encoding="utf-8") == "unrelated = 2\n"
