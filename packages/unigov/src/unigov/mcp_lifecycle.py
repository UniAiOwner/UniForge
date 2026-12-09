"""Antigravity MCP Lifecycle Contract Engine for UniGov 2.1 U3.

Establishes the governed lifecycle contract between external execution agents
(Antigravity) and UniGov's authoritative control plane (`state_machine.py`,
`db.py`, `path_confinement.py`, `verification_runs`, and `audit_logs`).

Constitutional Invariants:
- Agent registration is NOT authorization.
- MCP tool calls are NOT authorization.
- Agent-reported SUCCESS is NOT task completion; only independent UniGov
  verification recorded in `verification_runs` may transition a task to COMPLETED.
- Human approval is single-use and scoped to (task_id, task_revision, operation, scope).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import shlex
import sqlite3
import sys
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any

from unigov.db import compute_task_revision
from unigov.path_confinement import PathConfinementError, resolve_confined_path
from unigov.state_machine import (
    ClaimError,
    IllegalTransitionError,
    claim_task,
    evaluate_and_unlock_dependents,
    transition_task,
)

SUPPORTED_MCP_PROTOCOL_VERSION: str = "2024-11-05"

PERMITTED_AGENT_CAPABILITIES: frozenset[str] = frozenset(
    {
        "repo.inspect",
        "file.edit",
        "test.run",
        "static.analyze",
        "docs.update",
        "arch.analyze",
    }
)

HUMAN_APPROVAL_REQUIRED_OPERATIONS: frozenset[str] = frozenset(
    {
        "git.commit",
        "git.push",
        "git.merge",
        "release.publish",
        "fs.destructive",
        "governance.policy_change",
        "permission.elevate",
    }
)


class MCPErrorCode(str, Enum):
    """Structured error codes for the Antigravity-UniGov MCP contract."""

    UNAUTHENTICATED_AGENT = "UNAUTHENTICATED_AGENT"
    AGENT_NOT_REGISTERED = "AGENT_NOT_REGISTERED"
    AGENT_REVOKED = "AGENT_REVOKED"
    INVALID_SESSION = "INVALID_SESSION"
    SESSION_EXPIRED = "SESSION_EXPIRED"
    UNSUPPORTED_PROTOCOL_VERSION = "UNSUPPORTED_PROTOCOL_VERSION"
    CAPABILITY_NOT_SUPPORTED = "CAPABILITY_NOT_SUPPORTED"
    CAPABILITY_NOT_AUTHORIZED = "CAPABILITY_NOT_AUTHORIZED"
    TASK_NOT_FOUND = "TASK_NOT_FOUND"
    TASK_NOT_ELIGIBLE = "TASK_NOT_ELIGIBLE"
    TASK_ALREADY_CLAIMED = "TASK_ALREADY_CLAIMED"
    CLAIM_EXPIRED = "CLAIM_EXPIRED"
    STALE_TASK_REVISION = "STALE_TASK_REVISION"
    INVALID_AUTHORIZATION = "INVALID_AUTHORIZATION"
    HUMAN_APPROVAL_REQUIRED = "HUMAN_APPROVAL_REQUIRED"
    WORKSPACE_MISMATCH = "WORKSPACE_MISMATCH"
    INVALID_EVIDENCE = "INVALID_EVIDENCE"
    VERIFICATION_REJECTED = "VERIFICATION_REJECTED"
    OPERATION_ALREADY_PROCESSED = "OPERATION_ALREADY_PROCESSED"
    IDEMPOTENCY_CONFLICT = "IDEMPOTENCY_CONFLICT"
    CANCELLATION_REJECTED = "CANCELLATION_REJECTED"
    RECOVERY_NOT_PERMITTED = "RECOVERY_NOT_PERMITTED"
    AUDIT_PERSISTENCE_FAILED = "AUDIT_PERSISTENCE_FAILED"
    INTERNAL_GOVERNANCE_ERROR = "INTERNAL_GOVERNANCE_ERROR"


class MCPGovernanceError(RuntimeError):
    """Fail-closed governance exception carrying a canonical MCPErrorCode."""

    def __init__(self, code: MCPErrorCode, message: str, *, correlation_id: str | None = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.correlation_id = correlation_id or str(uuid.uuid4())

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": False,
            "error_code": self.code.value,
            "error_message": self.message,
            "correlation_id": self.correlation_id,
        }


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _utc_iso(dt: datetime | None = None) -> str:
    return (dt or _utc_now()).isoformat()


def _hash_secret(secret: str) -> str:
    return hashlib.sha256(secret.encode("utf-8")).hexdigest()


def ensure_mcp_lifecycle_schema(conn: sqlite3.Connection) -> None:
    """Idempotently initialize U3 MCP identity, session, execution, idempotency, and approval tables."""
    with conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS mcp_agents (
                agent_id TEXT PRIMARY KEY,
                agent_type TEXT NOT NULL,
                agent_version TEXT NOT NULL,
                protocol_version TEXT NOT NULL,
                supported_capabilities_json TEXT NOT NULL,
                credential_hash TEXT NOT NULL,
                registration_status TEXT NOT NULL CHECK(registration_status IN ('ACTIVE', 'REVOKED')),
                trust_status TEXT NOT NULL CHECK(trust_status IN ('TRUSTED', 'UNTRUSTED')),
                registered_at DATETIME NOT NULL,
                revoked_at DATETIME,
                metadata_json TEXT NOT NULL DEFAULT '{}'
            );

            CREATE TABLE IF NOT EXISTS mcp_sessions (
                session_id TEXT PRIMARY KEY,
                agent_id TEXT NOT NULL REFERENCES mcp_agents(agent_id),
                connection_id TEXT NOT NULL,
                protocol_version TEXT NOT NULL,
                negotiated_capabilities_json TEXT NOT NULL,
                workspace_root TEXT NOT NULL,
                session_status TEXT NOT NULL CHECK(
                    session_status IN ('INITIALIZING', 'READY', 'ACTIVE', 'CLOSED', 'EXPIRED', 'DISCONNECTED')
                ),
                created_at DATETIME NOT NULL,
                last_activity_at DATETIME NOT NULL,
                expires_at DATETIME NOT NULL
            );

            CREATE TABLE IF NOT EXISTS mcp_execution_records (
                record_id TEXT PRIMARY KEY,
                task_id TEXT NOT NULL REFERENCES tasks(task_id),
                task_revision TEXT NOT NULL,
                agent_id TEXT NOT NULL,
                session_id TEXT NOT NULL,
                stage TEXT NOT NULL CHECK(
                    stage IN (
                        'DISCOVERED', 'CLAIMED', 'AUTHORIZED', 'EXECUTING',
                        'EVIDENCE_SUBMITTED', 'VERIFYING', 'COMPLETED',
                        'FAILED', 'CANCELLED', 'INTERRUPTED'
                    )
                ),
                progress_pct INTEGER NOT NULL DEFAULT 0,
                progress_message TEXT NOT NULL DEFAULT '',
                correlation_id TEXT NOT NULL,
                updated_at DATETIME NOT NULL
            );

            CREATE TABLE IF NOT EXISTS mcp_idempotency (
                idempotency_key TEXT PRIMARY KEY,
                operation TEXT NOT NULL,
                agent_id TEXT NOT NULL,
                task_id TEXT,
                request_hash TEXT NOT NULL,
                response_json TEXT NOT NULL,
                created_at DATETIME NOT NULL
            );

            CREATE TABLE IF NOT EXISTS mcp_human_approvals (
                approval_id TEXT PRIMARY KEY,
                task_id TEXT NOT NULL,
                task_revision TEXT NOT NULL,
                operation TEXT NOT NULL,
                scope_json TEXT NOT NULL,
                approved_by TEXT NOT NULL,
                approved_at DATETIME NOT NULL,
                consumed_at DATETIME
            );
            """
        )


def _audit(
    conn: sqlite3.Connection,
    *,
    task_id: str | None,
    check_type: str,
    passed: bool,
    details: dict[str, Any],
) -> None:
    """Persist a mandatory audit_logs entry; raises AUDIT_PERSISTENCE_FAILED on failure."""
    try:
        snippet = json.dumps(details, sort_keys=True)[:4000]
        with conn:
            conn.execute(
                "INSERT INTO audit_logs (task_id, check_type, passed, output_snippet) VALUES (?, ?, ?, ?)",
                (task_id, check_type, 1 if passed else 0, snippet),
            )
    except Exception as exc:
        raise MCPGovernanceError(
            MCPErrorCode.AUDIT_PERSISTENCE_FAILED,
            f"Mandatory audit persistence failed: {type(exc).__name__}",
        ) from exc


def _check_idempotency(
    conn: sqlite3.Connection,
    *,
    idempotency_key: str | None,
    operation: str,
    agent_id: str,
    request_payload: dict[str, Any],
) -> dict[str, Any] | None:
    if not idempotency_key:
        return None
    req_hash = hashlib.sha256(
        json.dumps(request_payload, sort_keys=True).encode("utf-8")
    ).hexdigest()
    row = conn.execute(
        "SELECT operation, agent_id, request_hash, response_json FROM mcp_idempotency WHERE idempotency_key = ?",
        (idempotency_key,),
    ).fetchone()
    if row is None:
        return None
    if row["operation"] != operation or row["agent_id"] != agent_id or row["request_hash"] != req_hash:
        raise MCPGovernanceError(
            MCPErrorCode.IDEMPOTENCY_CONFLICT,
            f"Idempotency key '{idempotency_key}' reused with conflicting operation or payload",
        )
    return json.loads(row["response_json"])


def _store_idempotency(
    conn: sqlite3.Connection,
    *,
    idempotency_key: str | None,
    operation: str,
    agent_id: str,
    task_id: str | None,
    request_payload: dict[str, Any],
    response: dict[str, Any],
) -> None:
    if not idempotency_key:
        return
    req_hash = hashlib.sha256(
        json.dumps(request_payload, sort_keys=True).encode("utf-8")
    ).hexdigest()
    with conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO mcp_idempotency
            (idempotency_key, operation, agent_id, task_id, request_hash, response_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                idempotency_key,
                operation,
                agent_id,
                task_id,
                req_hash,
                json.dumps(response, sort_keys=True),
                _utc_iso(),
            ),
        )


def register_agent(
    conn: sqlite3.Connection,
    *,
    agent_id: str,
    agent_type: str,
    agent_version: str,
    protocol_version: str,
    supported_capabilities: list[str],
    registration_secret: str,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Register an external agent (e.g. Antigravity) after validating protocol and capabilities."""
    ensure_mcp_lifecycle_schema(conn)
    if not agent_id or not agent_id.strip():
        raise MCPGovernanceError(MCPErrorCode.UNAUTHENTICATED_AGENT, "agent_id must be non-empty")
    if not registration_secret or len(registration_secret) < 8:
        raise MCPGovernanceError(
            MCPErrorCode.UNAUTHENTICATED_AGENT,
            "registration_secret must be at least 8 characters",
        )
    if protocol_version != SUPPORTED_MCP_PROTOCOL_VERSION:
        raise MCPGovernanceError(
            MCPErrorCode.UNSUPPORTED_PROTOCOL_VERSION,
            f"Unsupported protocol version '{protocol_version}'",
        )
    disallowed = [c for c in supported_capabilities if c not in PERMITTED_AGENT_CAPABILITIES]
    if disallowed:
        raise MCPGovernanceError(
            MCPErrorCode.CAPABILITY_NOT_AUTHORIZED,
            f"Declared capabilities not permitted by UniGov policy: {disallowed}",
        )
    existing = conn.execute(
        "SELECT registration_status FROM mcp_agents WHERE agent_id = ?",
        (agent_id,),
    ).fetchone()
    if existing is not None:
        raise MCPGovernanceError(
            MCPErrorCode.INVALID_AUTHORIZATION,
            f"Agent '{agent_id}' is already registered (status={existing['registration_status']})",
        )

    now_iso = _utc_iso()
    with conn:
        conn.execute(
            """
            INSERT INTO mcp_agents (
                agent_id, agent_type, agent_version, protocol_version,
                supported_capabilities_json, credential_hash,
                registration_status, trust_status, registered_at, metadata_json
            ) VALUES (?, ?, ?, ?, ?, ?, 'ACTIVE', 'TRUSTED', ?, ?)
            """,
            (
                agent_id.strip(),
                agent_type.strip(),
                agent_version.strip(),
                protocol_version,
                json.dumps(sorted(set(supported_capabilities))),
                _hash_secret(registration_secret),
                now_iso,
                json.dumps(metadata or {}, sort_keys=True),
            ),
        )
    _audit(
        conn,
        task_id=None,
        check_type="MCP_AGENT_REGISTER",
        passed=True,
        details={"agent_id": agent_id, "agent_type": agent_type, "capabilities": supported_capabilities},
    )
    return {
        "ok": True,
        "agent_id": agent_id,
        "registration_status": "ACTIVE",
        "trust_status": "TRUSTED",
        "supported_capabilities": sorted(set(supported_capabilities)),
        "registered_at": now_iso,
    }


def revoke_agent(
    conn: sqlite3.Connection,
    *,
    agent_id: str,
    reason: str = "revoked by governance",
) -> dict[str, Any]:
    """Revoke an agent's registration and terminate all its active MCP sessions."""
    ensure_mcp_lifecycle_schema(conn)
    row = conn.execute("SELECT agent_id FROM mcp_agents WHERE agent_id = ?", (agent_id,)).fetchone()
    if row is None:
        raise MCPGovernanceError(MCPErrorCode.AGENT_NOT_REGISTERED, f"Agent '{agent_id}' is not registered")
    now_iso = _utc_iso()
    with conn:
        conn.execute(
            "UPDATE mcp_agents SET registration_status = 'REVOKED', trust_status = 'UNTRUSTED', revoked_at = ? WHERE agent_id = ?",
            (now_iso, agent_id),
        )
        conn.execute(
            "UPDATE mcp_sessions SET session_status = 'CLOSED' WHERE agent_id = ? AND session_status IN ('INITIALIZING', 'READY', 'ACTIVE')",
            (agent_id,),
        )
    _audit(
        conn,
        task_id=None,
        check_type="MCP_AGENT_REVOKE",
        passed=True,
        details={"agent_id": agent_id, "reason": reason},
    )
    return {"ok": True, "agent_id": agent_id, "registration_status": "REVOKED", "revoked_at": now_iso}


def open_session(
    conn: sqlite3.Connection,
    *,
    agent_id: str,
    agent_secret: str,
    protocol_version: str,
    workspace_root: str | Path,
    requested_capabilities: list[str] | None = None,
    ttl_seconds: int = 1800,
) -> dict[str, Any]:
    """Authenticate an agent and establish a bound MCP session."""
    ensure_mcp_lifecycle_schema(conn)
    if protocol_version != SUPPORTED_MCP_PROTOCOL_VERSION:
        raise MCPGovernanceError(
            MCPErrorCode.UNSUPPORTED_PROTOCOL_VERSION,
            f"Unsupported protocol version '{protocol_version}'",
        )
    agent = conn.execute("SELECT * FROM mcp_agents WHERE agent_id = ?", (agent_id,)).fetchone()
    if agent is None:
        raise MCPGovernanceError(MCPErrorCode.AGENT_NOT_REGISTERED, f"Agent '{agent_id}' is not registered")
    if agent["registration_status"] == "REVOKED":
        raise MCPGovernanceError(MCPErrorCode.AGENT_REVOKED, f"Agent '{agent_id}' has been revoked")
    if not hmac.compare_digest(agent["credential_hash"], _hash_secret(agent_secret or "")):
        raise MCPGovernanceError(MCPErrorCode.UNAUTHENTICATED_AGENT, "Agent authentication failed")

    declared = set(json.loads(agent["supported_capabilities_json"]))
    requested = set(requested_capabilities) if requested_capabilities is not None else declared
    unauthorized = sorted(requested - declared)
    if unauthorized:
        raise MCPGovernanceError(
            MCPErrorCode.CAPABILITY_NOT_AUTHORIZED,
            f"Requested capabilities not registered for '{agent_id}': {unauthorized}",
        )

    ws_resolved = str(Path(workspace_root).resolve())
    now = _utc_now()
    expires = now + timedelta(seconds=max(1, int(ttl_seconds)))
    session_id = f"sess_{uuid.uuid4().hex[:16]}"
    conn_id = f"conn_{uuid.uuid4().hex[:12]}"
    negotiated = sorted(requested & PERMITTED_AGENT_CAPABILITIES)

    with conn:
        conn.execute(
            """
            INSERT INTO mcp_sessions (
                session_id, agent_id, connection_id, protocol_version,
                negotiated_capabilities_json, workspace_root, session_status,
                created_at, last_activity_at, expires_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'ACTIVE', ?, ?, ?)
            """,
            (
                session_id,
                agent_id,
                conn_id,
                protocol_version,
                json.dumps(negotiated),
                ws_resolved,
                now.isoformat(),
                now.isoformat(),
                expires.isoformat(),
            ),
        )
    _audit(
        conn,
        task_id=None,
        check_type="MCP_SESSION_OPEN",
        passed=True,
        details={"session_id": session_id, "agent_id": agent_id, "workspace_root": ws_resolved},
    )
    return {
        "ok": True,
        "session_id": session_id,
        "agent_id": agent_id,
        "connection_id": conn_id,
        "session_status": "ACTIVE",
        "negotiated_capabilities": negotiated,
        "workspace_root": ws_resolved,
        "expires_at": expires.isoformat(),
    }


def close_session(
    conn: sqlite3.Connection,
    *,
    session_id: str,
    agent_id: str,
    disconnect: bool = False,
) -> dict[str, Any]:
    """Close or mark an MCP session disconnected without altering authoritative task completion."""
    ensure_mcp_lifecycle_schema(conn)
    sess = conn.execute("SELECT * FROM mcp_sessions WHERE session_id = ?", (session_id,)).fetchone()
    if sess is None or sess["agent_id"] != agent_id:
        raise MCPGovernanceError(MCPErrorCode.INVALID_SESSION, "Session not found or agent mismatch")
    new_status = "DISCONNECTED" if disconnect else "CLOSED"
    with conn:
        conn.execute(
            "UPDATE mcp_sessions SET session_status = ?, last_activity_at = ? WHERE session_id = ?",
            (new_status, _utc_iso(), session_id),
        )
    _audit(
        conn,
        task_id=None,
        check_type="MCP_SESSION_CLOSE",
        passed=True,
        details={"session_id": session_id, "agent_id": agent_id, "new_status": new_status},
    )
    return {"ok": True, "session_id": session_id, "session_status": new_status}


def get_validated_session(
    conn: sqlite3.Connection,
    *,
    session_id: str,
    agent_id: str,
    required_capability: str | None = None,
    workspace_root: str | Path | None = None,
) -> sqlite3.Row:
    """Validate session existence, agent binding, revocation, expiry, workspace, and capability."""
    ensure_mcp_lifecycle_schema(conn)
    sess = conn.execute("SELECT * FROM mcp_sessions WHERE session_id = ?", (session_id,)).fetchone()
    if sess is None or sess["agent_id"] != agent_id:
        raise MCPGovernanceError(MCPErrorCode.INVALID_SESSION, "Invalid or mismatched MCP session")
    agent = conn.execute("SELECT registration_status FROM mcp_agents WHERE agent_id = ?", (agent_id,)).fetchone()
    if agent is None:
        raise MCPGovernanceError(MCPErrorCode.AGENT_NOT_REGISTERED, f"Agent '{agent_id}' not registered")
    if agent["registration_status"] == "REVOKED":
        raise MCPGovernanceError(MCPErrorCode.AGENT_REVOKED, f"Agent '{agent_id}' is revoked")
    if sess["session_status"] not in {"READY", "ACTIVE"}:
        raise MCPGovernanceError(
            MCPErrorCode.INVALID_SESSION,
            f"Session '{session_id}' is not active (status={sess['session_status']})",
        )
    if datetime.fromisoformat(sess["expires_at"]) <= _utc_now():
        with conn:
            conn.execute("UPDATE mcp_sessions SET session_status = 'EXPIRED' WHERE session_id = ?", (session_id,))
        raise MCPGovernanceError(MCPErrorCode.SESSION_EXPIRED, f"Session '{session_id}' has expired")
    if workspace_root is not None and str(Path(workspace_root).resolve()) != sess["workspace_root"]:
        raise MCPGovernanceError(
            MCPErrorCode.WORKSPACE_MISMATCH,
            "Requested workspace does not match bound session workspace",
        )
    if required_capability is not None:
        caps = set(json.loads(sess["negotiated_capabilities_json"]))
        if required_capability not in caps:
            raise MCPGovernanceError(
                MCPErrorCode.CAPABILITY_NOT_AUTHORIZED,
                f"Session lacks capability '{required_capability}'",
            )
    with conn:
        conn.execute(
            "UPDATE mcp_sessions SET last_activity_at = ? WHERE session_id = ?",
            (_utc_iso(), session_id),
        )
    return sess


def discover_tasks(
    conn: sqlite3.Connection,
    *,
    session_id: str,
    agent_id: str,
    workspace_root: str | Path | None = None,
) -> dict[str, Any]:
    """Read-only governed task discovery for READY tasks."""
    sess = get_validated_session(conn, session_id=session_id, agent_id=agent_id, workspace_root=workspace_root)
    rows = conn.execute(
        "SELECT task_id, level, title, description, status, target_files_json, verify_cmd FROM tasks WHERE status IN ('READY', 'PENDING') ORDER BY created_at ASC"
    ).fetchall()
    tasks = []
    for row in rows:
        tasks.append(
            {
                "task_id": row["task_id"],
                "level": row["level"],
                "title": row["title"],
                "status": row["status"],
                "task_revision": compute_task_revision(row),
                "target_files": json.loads(row["target_files_json"] or "[]"),
                "verify_cmd": row["verify_cmd"],
            }
        )
    return {
        "ok": True,
        "agent_id": agent_id,
        "session_id": session_id,
        "workspace_root": sess["workspace_root"],
        "tasks": tasks,
    }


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


def _verify_active_claim(conn: sqlite3.Connection, *, task_id: str, agent_id: str, task_revision: str) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
    if row is None:
        raise MCPGovernanceError(MCPErrorCode.TASK_NOT_FOUND, f"Task '{task_id}' not found")
    current_rev = compute_task_revision(row)
    if current_rev != task_revision:
        raise MCPGovernanceError(
            MCPErrorCode.STALE_TASK_REVISION,
            f"Stale task revision: got '{task_revision}', expected '{current_rev}'",
        )
    if row["claimed_by"] != agent_id:
        raise MCPGovernanceError(
            MCPErrorCode.INVALID_AUTHORIZATION,
            f"Task '{task_id}' is not claimed by '{agent_id}'",
        )
    if not row["lease_expires_at"]:
        raise MCPGovernanceError(MCPErrorCode.CLAIM_EXPIRED, "Task has no active lease")
    active = conn.execute(
        "SELECT datetime(?) > datetime('now') AS ok",
        (row["lease_expires_at"],),
    ).fetchone()
    if not active or not active["ok"]:
        raise MCPGovernanceError(MCPErrorCode.CLAIM_EXPIRED, f"Lease for task '{task_id}' has expired")
    return row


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


def submit_evidence_and_verify(
    conn: sqlite3.Connection,
    *,
    session_id: str,
    agent_id: str,
    task_id: str,
    task_revision: str,
    changed_files: list[str],
    test_command: str,
    workspace_root: str | Path,
    verify_fn: Callable[[Path, str], tuple[int, str]] | None = None,
    idempotency_key: str | None = None,
    use_legacy_sandbox: bool = False,
) -> dict[str, Any]:
    """Submit Antigravity completion candidate and run independent UniGov verification."""
    sess = get_validated_session(conn, session_id=session_id, agent_id=agent_id, workspace_root=workspace_root)
    req_payload = {
        "task_id": task_id,
        "task_revision": task_revision,
        "changed_files": changed_files,
        "test_command": test_command,
    }
    cached = _check_idempotency(
        conn,
        idempotency_key=idempotency_key,
        operation="submit_evidence",
        agent_id=agent_id,
        request_payload=req_payload,
    )
    if cached is not None:
        return cached

    _verify_active_claim(conn, task_id=task_id, agent_id=agent_id, task_revision=task_revision)
    ws_path = Path(sess["workspace_root"])
    confined_files: list[str] = []
    for rel in changed_files:
        try:
            resolved = resolve_confined_path(rel, ws_path, allow_internal=False, require_exists=True)
            confined_files.append(str(resolved.relative_to(ws_path)))
        except PathConfinementError as exc:
            raise MCPGovernanceError(
                MCPErrorCode.INVALID_EVIDENCE,
                f"Evidence file rejected by path confinement: {exc}",
            ) from exc

    if not test_command or not test_command.strip():
        raise MCPGovernanceError(MCPErrorCode.INVALID_EVIDENCE, "test_command is required for verification")

    # Reject shell metacharacters (DEFECT-U4-01: prevent shell injection)
    for forbidden_op in (";", "&&", "||", "|", "`", "$(", ">", "<"):
        if forbidden_op in test_command:
            raise MCPGovernanceError(
                MCPErrorCode.INVALID_EVIDENCE,
                f"test_command contains disallowed shell operator '{forbidden_op}'",
            )

    try:
        argv = shlex.split(test_command.strip())
    except ValueError as exc:
        raise MCPGovernanceError(
            MCPErrorCode.INVALID_EVIDENCE,
            f"Malformed test_command: {exc}",
        ) from exc
    if not argv:
        raise MCPGovernanceError(MCPErrorCode.INVALID_EVIDENCE, "test_command resolved to empty argv")

    # Enforce authoritative verify_cmd binding (DEFECT-U4-02: prevent verify_cmd tampering)
    task_row = conn.execute("SELECT status, verify_cmd FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
    auth_verify_cmd = (task_row["verify_cmd"] or "").strip() if task_row else ""
    if auth_verify_cmd and verify_fn is None:
        auth_argv = shlex.split(auth_verify_cmd)
        norm_submitted = [Path(argv[0]).name if argv[0] == sys.executable else argv[0], *argv[1:]]
        norm_auth = [Path(auth_argv[0]).name if auth_argv[0] == sys.executable else auth_argv[0], *auth_argv[1:]]
        if norm_submitted != norm_auth:
            raise MCPGovernanceError(
                MCPErrorCode.INVALID_EVIDENCE,
                "Submitted test_command does not match authoritative task verify_cmd",
            )

    if task_row and task_row["status"] in {"CLAIMED", "RUNNING", "IN_PROGRESS"}:
        if task_row["status"] == "CLAIMED":
            transition_task(
                conn,
                task_id,
                "IN_PROGRESS",
                actor=agent_id,
                reason="Preparing independent verification",
                expected_revision=task_revision,
                require_evidence=False,
            )
        transition_task(
            conn,
            task_id,
            "VERIFYING",
            actor="unigov-verifier",
            reason="Independent UniGov verification started",
            expected_revision=task_revision,
            require_evidence=False,
        )

    # Authoritative UniVerify default verification path (zero silent legacy fallback)
    if verify_fn is not None:
        exit_code, output_text = verify_fn(ws_path, test_command)
        sandbox_status = "VERIFICATION_PASSED" if exit_code == 0 else "VERIFICATION_FAILED"
    elif not use_legacy_sandbox:
        from unigov.executor import SandboxUnavailableError, _run_verify_with_univerify

        try:
            sb_res = _run_verify_with_univerify(
                task_id=task_id,
                work_root=ws_path,
                exec_cmd=test_command,
                classification="UNIVERIFY",
            )
        except SandboxUnavailableError as exc:
            run_id = f"vrun_{uuid.uuid4().hex[:14]}"
            now_iso = _utc_iso()
            with conn:
                conn.execute(
                    """
                    INSERT INTO verification_runs (
                        run_id, task_id, task_revision, command_executed, exit_code, status,
                        passed, output_snippet, started_at, finished_at
                    ) VALUES (?, ?, ?, ?, ?, 'SANDBOX_UNAVAILABLE', 0, ?, ?, ?)
                    """,
                    (run_id, task_id, task_revision, test_command, -1, str(exc)[:4000], now_iso, now_iso),
                )
            raise MCPGovernanceError(
                MCPErrorCode.VERIFICATION_REJECTED,
                f"UniVerify/UniExec sandbox unavailable (fail-closed, no host fallback, no legacy fallback): {exc}",
            ) from exc
        exit_code = int(sb_res["exit_code"])
        output_text = (sb_res["stderr"] + "\n" + sb_res["stdout"]).strip()
        if sb_res.get("failure_category") == "UNIVERIFY_INCOMPLETE" and "unavailable" in output_text.lower():
            raise MCPGovernanceError(
                MCPErrorCode.VERIFICATION_REJECTED,
                f"UniVerify/UniExec sandbox unavailable (no host fallback): {output_text}",
            )
        sandbox_status = "VERIFICATION_PASSED" if exit_code == 0 else "VERIFICATION_FAILED"
    else:
        from unigov.executor import SandboxUnavailableError, _run_verify_in_sandbox

        try:
            sb_res = _run_verify_in_sandbox(
                argv=argv,
                work_root=ws_path,
                task_id=task_id,
                timeout_seconds=30.0,
            )
            exit_code = int(sb_res["exit_code"])
            output_text = (sb_res.get("stdout") or "") + (sb_res.get("stderr") or "")
            sandbox_status = "VERIFICATION_PASSED" if exit_code == 0 else "VERIFICATION_FAILED"
        except SandboxUnavailableError as exc:
            run_id = f"vrun_{uuid.uuid4().hex[:14]}"
            now_iso = _utc_iso()
            with conn:
                conn.execute(
                    """
                    INSERT INTO verification_runs (
                        run_id, task_id, task_revision, command_executed, exit_code, status,
                        passed, output_snippet, started_at, finished_at
                    ) VALUES (?, ?, ?, ?, ?, 'SANDBOX_UNAVAILABLE', 0, ?, ?, ?)
                    """,
                    (run_id, task_id, task_revision, test_command, -1, str(exc)[:1000], now_iso, now_iso),
                )
            _audit(
                conn,
                task_id=task_id,
                check_type="MCP_INDEPENDENT_VERIFICATION",
                passed=False,
                details={"run_id": run_id, "agent_id": agent_id, "error": "SANDBOX_UNAVAILABLE"},
            )
            raise MCPGovernanceError(
                MCPErrorCode.VERIFICATION_REJECTED,
                f"UniExec sandbox unavailable (fail-closed, no host fallback): {exc}",
            ) from exc

    passed = exit_code == 0
    run_id = f"vrun_{uuid.uuid4().hex[:14]}"
    digest = hashlib.sha256(output_text.encode("utf-8", errors="replace")).hexdigest()
    now_iso = _utc_iso()
    with conn:
        conn.execute(
            """
            INSERT INTO verification_runs (
                run_id, task_id, task_revision, command_executed, exit_code, status,
                passed, output_sha256, output_snippet, started_at, finished_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                task_id,
                task_revision,
                test_command,
                exit_code,
                sandbox_status,
                1 if passed else 0,
                digest,
                output_text[:1000],
                now_iso,
                now_iso,
            ),
        )

    _audit(
        conn,
        task_id=task_id,
        check_type="MCP_INDEPENDENT_VERIFICATION",
        passed=passed,
        details={
            "run_id": run_id,
            "agent_id": agent_id,
            "task_revision": task_revision,
            "changed_files": confined_files,
            "exit_code": exit_code,
        },
    )

    if not passed:
        with conn:
            conn.execute(
                """
                INSERT INTO mcp_execution_records (
                    record_id, task_id, task_revision, agent_id, session_id,
                    stage, progress_pct, progress_message, correlation_id, updated_at
                ) VALUES (?, ?, ?, ?, ?, 'FAILED', 90, 'Independent verification failed', ?, ?)
                """,
                (f"rec_{uuid.uuid4().hex[:12]}", task_id, task_revision, agent_id, session_id, str(uuid.uuid4()), _utc_iso()),
            )
        raise MCPGovernanceError(
            MCPErrorCode.VERIFICATION_REJECTED,
            f"Independent UniGov verification failed (exit_code={exit_code}, run_id={run_id})",
        )

    transition_res = transition_task(
        conn,
        task_id,
        "COMPLETED",
        actor="unigov-verifier",
        reason=f"Verified by UniGov run {run_id}",
        expected_revision=task_revision,
        evidence_run_id=run_id,
        require_evidence=True,
    )
    unlocked = evaluate_and_unlock_dependents(conn, task_id)
    with conn:
        conn.execute(
            """
            INSERT INTO mcp_execution_records (
                record_id, task_id, task_revision, agent_id, session_id,
                stage, progress_pct, progress_message, correlation_id, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'COMPLETED', 100, 'Verified and completed', ?, ?)
            """,
            (f"rec_{uuid.uuid4().hex[:12]}", task_id, task_revision, agent_id, session_id, str(uuid.uuid4()), _utc_iso()),
        )
    response = {
        "ok": True,
        "task_id": task_id,
        "task_status": transition_res["to_status"],
        "verification_run_id": run_id,
        "passed": True,
        "changed_files": confined_files,
        "unlocked_dependents": unlocked,
    }
    _store_idempotency(
        conn,
        idempotency_key=idempotency_key,
        operation="submit_evidence",
        agent_id=agent_id,
        task_id=task_id,
        request_payload=req_payload,
        response=response,
    )
    return response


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
