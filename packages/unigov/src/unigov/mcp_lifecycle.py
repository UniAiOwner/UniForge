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

from .mcp_lifecycle_execution import (
    cancel_execution,
    claim_governed_task,
    grant_human_approval,
    heartbeat,
    recover_execution,
    report_progress,
    start_execution,
)
from .mcp_lifecycle_schema import (
    HUMAN_APPROVAL_REQUIRED_OPERATIONS,
    PERMITTED_AGENT_CAPABILITIES,
    SUPPORTED_MCP_PROTOCOL_VERSION,
    MCPErrorCode,
    MCPGovernanceError,
    _audit,
    _check_idempotency,
    _hash_secret,
    _store_idempotency,
    _utc_iso,
    _utc_now,
    _verify_active_claim,
    ensure_mcp_lifecycle_schema,
)
from .mcp_lifecycle_sessions import (
    close_session,
    discover_tasks,
    get_validated_session,
    open_session,
    register_agent,
    revoke_agent,
)
from .mcp_lifecycle_verification import submit_evidence_and_verify

__all__ = [
    "HUMAN_APPROVAL_REQUIRED_OPERATIONS",
    "PERMITTED_AGENT_CAPABILITIES",
    "SUPPORTED_MCP_PROTOCOL_VERSION",
    "MCPErrorCode",
    "MCPGovernanceError",
    "_audit",
    "_check_idempotency",
    "_hash_secret",
    "_store_idempotency",
    "_utc_iso",
    "_utc_now",
    "_verify_active_claim",
    "cancel_execution",
    "claim_governed_task",
    "close_session",
    "discover_tasks",
    "ensure_mcp_lifecycle_schema",
    "get_validated_session",
    "grant_human_approval",
    "heartbeat",
    "open_session",
    "recover_execution",
    "register_agent",
    "report_progress",
    "revoke_agent",
    "start_execution",
    "submit_evidence_and_verify",
]
