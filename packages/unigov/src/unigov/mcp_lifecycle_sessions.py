"""MCP Agent Registration, Session Handshake, and Task Discovery."""

from __future__ import annotations

import hmac
import json
import sqlite3
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from unigov.db import compute_task_revision

from .mcp_lifecycle_schema import (
    MCPErrorCode,
    MCPGovernanceError,
    PERMITTED_AGENT_CAPABILITIES,
    SUPPORTED_MCP_PROTOCOL_VERSION,
    _audit,
    _hash_secret,
    _utc_iso,
    _utc_now,
    ensure_mcp_lifecycle_schema,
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


