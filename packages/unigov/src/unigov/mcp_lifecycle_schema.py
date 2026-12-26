"""MCP Lifecycle schema, error codes, audit logging, and idempotency primitives."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from datetime import UTC, datetime
from typing import Any
from enum import Enum

from unigov.db import compute_task_revision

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


