"""MCP Task Claiming, Human Approval, Execution Start, Heartbeat, Progress, Cancel, and Recovery."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import timedelta
from typing import Any

from unigov.db import compute_task_revision
from unigov.state_machine import (
    ClaimError,
    IllegalTransitionError,
    claim_task,
    transition_task,
)

from .mcp_lifecycle_schema import (
    HUMAN_APPROVAL_REQUIRED_OPERATIONS,
    MCPErrorCode,
    MCPGovernanceError,
    _audit,
    _check_idempotency,
    _store_idempotency,
    _utc_iso,
    _utc_now,
    _verify_active_claim,
    ensure_mcp_lifecycle_schema,
)
from .mcp_lifecycle_sessions import get_validated_session


def claim_governed_task(
    conn: sqlite3.Connection,
    *,
    session_id: str,
    agent_id: str,
    task_id: str,
    lease_seconds: int = 300,
    expected_revision: str | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Atomically claim an eligible task via U1 `claim_task`."""
    sess = get_validated_session(conn, session_id=session_id, agent_id=agent_id)
    req_payload = {"task_id": task_id, "lease_seconds": lease_seconds, "expected_revision": expected_revision}
    cached = _check_idempotency(
        conn,
        idempotency_key=idempotency_key,
        operation="claim_task",
        agent_id=agent_id,
        request_payload=req_payload,
    )
    if cached is not None:
        return cached

    try:
        claim_res = claim_task(
            conn,
            task_id,
            agent_id=agent_id,
            lease_seconds=lease_seconds,
            expected_revision=expected_revision,
        )
    except (ClaimError, IllegalTransitionError, ValueError) as exc:
        msg = str(exc)
        code = MCPErrorCode.TASK_NOT_FOUND if "not found" in msg.lower() else (
            MCPErrorCode.STALE_TASK_REVISION if "revision" in msg.lower() else MCPErrorCode.TASK_ALREADY_CLAIMED
        )
        raise MCPGovernanceError(code, msg) from exc

    row = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
    rev = compute_task_revision(row)
    corr_id = str(uuid.uuid4())
    with conn:
        conn.execute(
            """
            INSERT INTO mcp_execution_records (
                record_id, task_id, task_revision, agent_id, session_id,
                stage, progress_pct, progress_message, correlation_id, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'CLAIMED', 0, 'Task claimed', ?, ?)
            """,
            (f"rec_{uuid.uuid4().hex[:12]}", task_id, rev, agent_id, session_id, corr_id, _utc_iso()),
        )
    _audit(
        conn,
        task_id=task_id,
        check_type="MCP_TASK_CLAIM",
        passed=True,
        details={"agent_id": agent_id, "session_id": session_id, "task_revision": rev, "correlation_id": corr_id},
    )
    response = {
        "ok": True,
        "task_id": task_id,
        "agent_id": agent_id,
        "claim_id": f"claim_{task_id}_{agent_id}",
        "task_revision": rev,
        "lease_expiry": claim_res.get("lease_expires_at"),
        "authorized_capabilities": json.loads(sess["negotiated_capabilities_json"]),
        "permitted_workspace": sess["workspace_root"],
        "required_verification": row["verify_cmd"] or "unigov-verify",
        "correlation_id": corr_id,
    }
    _store_idempotency(
        conn,
        idempotency_key=idempotency_key,
        operation="claim_task",
        agent_id=agent_id,
        task_id=task_id,
        request_payload=req_payload,
        response=response,
    )
    return response


def grant_human_approval(
    conn: sqlite3.Connection,
    *,
    task_id: str,
    operation: str,
    scope: dict[str, Any],
    approved_by: str = "human-operator",
) -> dict[str, Any]:
    """Record a single-use, context-scoped human approval bound to task_revision and operation."""
    ensure_mcp_lifecycle_schema(conn)
    row = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
    if row is None:
        raise MCPGovernanceError(MCPErrorCode.TASK_NOT_FOUND, f"Task '{task_id}' not found")
    rev = compute_task_revision(row)
    approval_id = f"appr_{uuid.uuid4().hex[:14]}"
    now_iso = _utc_iso()
    with conn:
        conn.execute(
            """
            INSERT INTO mcp_human_approvals (
                approval_id, task_id, task_revision, operation, scope_json, approved_by, approved_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (approval_id, task_id, rev, operation, json.dumps(scope, sort_keys=True), approved_by, now_iso),
        )
    _audit(
        conn,
        task_id=task_id,
        check_type="MCP_HUMAN_APPROVAL",
        passed=True,
        details={"approval_id": approval_id, "operation": operation, "approved_by": approved_by, "task_revision": rev},
    )
    return {
        "ok": True,
        "approval_id": approval_id,
        "task_id": task_id,
        "task_revision": rev,
        "operation": operation,
        "approved_by": approved_by,
    }


def start_execution(
    conn: sqlite3.Connection,
    *,
    session_id: str,
    agent_id: str,
    task_id: str,
    task_revision: str,
    capability: str,
    operation: str | None = None,
    operation_scope: dict[str, Any] | None = None,
    approval_id: str | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Authorize and start governed execution for a claimed task."""
    get_validated_session(conn, session_id=session_id, agent_id=agent_id, required_capability=capability)
    req_payload = {
        "task_id": task_id,
        "task_revision": task_revision,
        "capability": capability,
        "operation": operation,
        "operation_scope": operation_scope or {},
    }
    cached = _check_idempotency(
        conn,
        idempotency_key=idempotency_key,
        operation="start_execution",
        agent_id=agent_id,
        request_payload=req_payload,
    )
    if cached is not None:
        return cached

    _verify_active_claim(conn, task_id=task_id, agent_id=agent_id, task_revision=task_revision)

    if operation in HUMAN_APPROVAL_REQUIRED_OPERATIONS:
        if not approval_id:
            raise MCPGovernanceError(
                MCPErrorCode.HUMAN_APPROVAL_REQUIRED,
                f"Operation '{operation}' requires explicit human approval",
            )
        appr = conn.execute(
            "SELECT * FROM mcp_human_approvals WHERE approval_id = ? AND task_id = ? AND operation = ?",
            (approval_id, task_id, operation),
        ).fetchone()
        if appr is None or appr["consumed_at"] is not None or appr["task_revision"] != task_revision:
            raise MCPGovernanceError(
                MCPErrorCode.HUMAN_APPROVAL_REQUIRED,
                "Human approval missing, already consumed, or bound to another task/revision",
            )
        if json.loads(appr["scope_json"]) != (operation_scope or {}):
            raise MCPGovernanceError(
                MCPErrorCode.HUMAN_APPROVAL_REQUIRED,
                "Human approval scope mismatch",
            )
        with conn:
            conn.execute(
                "UPDATE mcp_human_approvals SET consumed_at = ? WHERE approval_id = ?",
                (_utc_iso(), approval_id),
            )

    corr_id = str(uuid.uuid4())
    task_row = conn.execute("SELECT status FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
    if task_row and task_row["status"] == "CLAIMED":
        transition_task(
            conn,
            task_id,
            "IN_PROGRESS",
            actor=agent_id,
            reason="Preparing independent verification",
            expected_revision=task_revision,
            require_evidence=False,
        )
    with conn:
        conn.execute(
            """
            INSERT INTO mcp_execution_records (
                record_id, task_id, task_revision, agent_id, session_id,
                stage, progress_pct, progress_message, correlation_id, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'EXECUTING', 10, ?, ?, ?)
            """,
            (
                f"rec_{uuid.uuid4().hex[:12]}",
                task_id,
                task_revision,
                agent_id,
                session_id,
                f"Executing capability {capability}",
                corr_id,
                _utc_iso(),
            ),
        )
    _audit(
        conn,
        task_id=task_id,
        check_type="MCP_EXECUTION_START",
        passed=True,
        details={"agent_id": agent_id, "session_id": session_id, "capability": capability, "correlation_id": corr_id},
    )
    response = {
        "ok": True,
        "task_id": task_id,
        "task_revision": task_revision,
        "stage": "EXECUTING",
        "capability": capability,
        "correlation_id": corr_id,
    }
    _store_idempotency(
        conn,
        idempotency_key=idempotency_key,
        operation="start_execution",
        agent_id=agent_id,
        task_id=task_id,
        request_payload=req_payload,
        response=response,
    )
    return response


def heartbeat(
    conn: sqlite3.Connection,
    *,
    session_id: str,
    agent_id: str,
    task_id: str,
    task_revision: str,
    lease_seconds: int = 300,
) -> dict[str, Any]:
    """Extend active task lease ONLY for the owning agent with an active session."""
    get_validated_session(conn, session_id=session_id, agent_id=agent_id)
    _verify_active_claim(conn, task_id=task_id, agent_id=agent_id, task_revision=task_revision)
    new_exp = (_utc_now() + timedelta(seconds=max(30, int(lease_seconds)))).isoformat()
    with conn:
        conn.execute(
            "UPDATE tasks SET lease_expires_at = ?, updated_at = CURRENT_TIMESTAMP WHERE task_id = ? AND claimed_by = ?",
            (new_exp, task_id, agent_id),
        )
    return {"ok": True, "task_id": task_id, "agent_id": agent_id, "lease_expires_at": new_exp}


def report_progress(
    conn: sqlite3.Connection,
    *,
    session_id: str,
    agent_id: str,
    task_id: str,
    task_revision: str,
    message: str,
    progress_pct: int = 50,
    stage: str = "EXECUTING",
) -> dict[str, Any]:
    """Record structured progress; strictly forbidden from setting COMPLETED."""
    get_validated_session(conn, session_id=session_id, agent_id=agent_id)
    _verify_active_claim(conn, task_id=task_id, agent_id=agent_id, task_revision=task_revision)
    if stage == "COMPLETED":
        raise MCPGovernanceError(
            MCPErrorCode.INVALID_AUTHORIZATION,
            "Progress reports cannot declare COMPLETED; submit evidence for independent verification",
        )
    safe_stage = stage if stage in {"EXECUTING", "FAILED", "INTERRUPTED"} else "EXECUTING"
    corr_id = str(uuid.uuid4())
    task_row = conn.execute("SELECT status FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
    if task_row and task_row["status"] == "CLAIMED":
        transition_task(
            conn,
            task_id,
            "IN_PROGRESS",
            actor=agent_id,
            reason="Preparing independent verification",
            expected_revision=task_revision,
            require_evidence=False,
        )
    with conn:
        conn.execute(
            """
            INSERT INTO mcp_execution_records (
                record_id, task_id, task_revision, agent_id, session_id,
                stage, progress_pct, progress_message, correlation_id, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                f"rec_{uuid.uuid4().hex[:12]}",
                task_id,
                task_revision,
                agent_id,
                session_id,
                safe_stage,
                max(0, min(99, int(progress_pct))),
                message[:500],
                corr_id,
                _utc_iso(),
            ),
        )
    _audit(
        conn,
        task_id=task_id,
        check_type="MCP_PROGRESS",
        passed=True,
        details={"agent_id": agent_id, "stage": safe_stage, "progress_pct": progress_pct},
    )
    return {"ok": True, "task_id": task_id, "stage": safe_stage, "progress_pct": max(0, min(99, int(progress_pct)))}


def cancel_execution(
    conn: sqlite3.Connection,
    *,
    session_id: str,
    agent_id: str,
    task_id: str,
    task_revision: str,
    reason: str = "Cancelled via governed MCP lifecycle",
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Governed cancellation preserving audit trail and preventing false completion."""
    get_validated_session(conn, session_id=session_id, agent_id=agent_id)
    req_payload = {"task_id": task_id, "task_revision": task_revision, "reason": reason}
    cached = _check_idempotency(
        conn,
        idempotency_key=idempotency_key,
        operation="cancel_task",
        agent_id=agent_id,
        request_payload=req_payload,
    )
    if cached is not None:
        return cached

    _verify_active_claim(conn, task_id=task_id, agent_id=agent_id, task_revision=task_revision)
    res = transition_task(
        conn,
        task_id,
        "CANCELLED",
        actor=agent_id,
        reason=reason,
        expected_revision=task_revision,
        require_evidence=False,
    )
    with conn:
        conn.execute(
            """
            INSERT INTO mcp_execution_records (
                record_id, task_id, task_revision, agent_id, session_id,
                stage, progress_pct, progress_message, correlation_id, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'CANCELLED', 0, ?, ?, ?)
            """,
            (f"rec_{uuid.uuid4().hex[:12]}", task_id, task_revision, agent_id, session_id, reason[:500], str(uuid.uuid4()), _utc_iso()),
        )
    _audit(
        conn,
        task_id=task_id,
        check_type="MCP_TASK_CANCEL",
        passed=True,
        details={"agent_id": agent_id, "reason": reason, "task_revision": task_revision},
    )
    response = {"ok": True, "task_id": task_id, "task_status": res["to_status"], "reason": reason}
    _store_idempotency(
        conn,
        idempotency_key=idempotency_key,
        operation="cancel_task",
        agent_id=agent_id,
        task_id=task_id,
        request_payload=req_payload,
        response=response,
    )
    return response


def recover_execution(
    conn: sqlite3.Connection,
    *,
    session_id: str,
    agent_id: str,
    task_id: str,
    expected_revision: str,
) -> dict[str, Any]:
    """Deterministic recovery on reconnection: validates fresh session, task state, revision, and lease."""
    get_validated_session(conn, session_id=session_id, agent_id=agent_id)
    row = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
    if row is None:
        raise MCPGovernanceError(MCPErrorCode.TASK_NOT_FOUND, f"Task '{task_id}' not found")
    current_rev = compute_task_revision(row)
    if current_rev != expected_revision:
        raise MCPGovernanceError(
            MCPErrorCode.STALE_TASK_REVISION,
            f"Cannot resume stale task revision '{expected_revision}'; current is '{current_rev}'",
        )
    if row["status"] in {"COMPLETED", "CANCELLED"}:
        return {
            "ok": True,
            "task_id": task_id,
            "can_resume": False,
            "authoritative_status": row["status"],
            "reason": f"Task already in terminal state {row['status']}",
        }
    _verify_active_claim(conn, task_id=task_id, agent_id=agent_id, task_revision=current_rev)
    last_rec = conn.execute(
        "SELECT stage, progress_pct, progress_message FROM mcp_execution_records WHERE task_id = ? ORDER BY updated_at DESC LIMIT 1",
        (task_id,),
    ).fetchone()
    _audit(
        conn,
        task_id=task_id,
        check_type="MCP_EXECUTION_RECOVER",
        passed=True,
        details={"agent_id": agent_id, "session_id": session_id, "task_revision": current_rev},
    )
    return {
        "ok": True,
        "task_id": task_id,
        "can_resume": True,
        "authoritative_status": row["status"],
        "task_revision": current_rev,
        "last_stage": last_rec["stage"] if last_rec else "CLAIMED",
        "progress_pct": last_rec["progress_pct"] if last_rec else 0,
    }
