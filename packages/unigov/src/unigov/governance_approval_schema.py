"""UF-MA-01 Governance Approval Constants, Schema & Audit Helpers."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from typing import Any, Dict


AUTHORIZED_HUMAN_APPROVER_ROLES: frozenset[str] = frozenset(
    {
        "founder",
        "human-operator",
        "security-reviewer",
        "release-approver",
        "maintainer",
    }
)

FORBIDDEN_MACHINE_APPROVERS: frozenset[str] = frozenset(
    {
        "unigov-policy-engine",
        "policy-engine",
        "system",
        "auto",
        "bot",
        "agent",
        "pending-human-decision",
    }
)


class GovernanceApprovalError(ValueError):
    """Raised when an approval request, actor, scope, or state transition is invalid."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _canonical_json(payload: Dict[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def _scope_hash(operation_id: str, scope: Dict[str, Any]) -> str:
    raw = f"{operation_id}|{_canonical_json(scope)}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def ensure_governance_approval_schema(conn: sqlite3.Connection) -> None:
    """Create the governance_human_approvals table and audit_logs fallback if needed."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS governance_human_approvals (
            approval_request_id TEXT PRIMARY KEY,
            operation_id TEXT NOT NULL,
            operation_type TEXT NOT NULL,
            scope_hash TEXT NOT NULL,
            scope_json TEXT NOT NULL,
            policy_status TEXT NOT NULL,
            human_status TEXT NOT NULL,
            approver_id TEXT,
            approver_role TEXT,
            reason TEXT NOT NULL DEFAULT '',
            evidence_refs_json TEXT NOT NULL DEFAULT '[]',
            policy_context_json TEXT NOT NULL DEFAULT '{}',
            correlation_id TEXT NOT NULL,
            created_at TEXT NOT NULL,
            decided_at TEXT,
            expires_at TEXT,
            revoked_at TEXT
        );

        CREATE INDEX IF NOT EXISTS idx_gov_approvals_op_scope
            ON governance_human_approvals(operation_id, scope_hash);

        CREATE TABLE IF NOT EXISTS governance_policy_decisions (
            decision_id TEXT PRIMARY KEY,
            operation_id TEXT NOT NULL,
            operation_type TEXT NOT NULL,
            scope_hash TEXT NOT NULL,
            scope_json TEXT NOT NULL,
            policy_status TEXT NOT NULL,
            requires_human_approval INTEGER NOT NULL,
            human_approved INTEGER NOT NULL DEFAULT 0,
            producer_id TEXT NOT NULL,
            evidence_refs_json TEXT NOT NULL DEFAULT '[]',
            correlation_id TEXT NOT NULL,
            created_at TEXT NOT NULL,
            revoked_at TEXT
        );

        CREATE TABLE IF NOT EXISTS governance_consumed_nonces (
            nonce TEXT PRIMARY KEY,
            credential_id TEXT NOT NULL UNIQUE,
            approval_request_id TEXT NOT NULL,
            operation_id TEXT NOT NULL,
            key_id TEXT NOT NULL,
            consumed_at TEXT NOT NULL,
            expires_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS governance_revoked_keys (
            key_id TEXT PRIMARY KEY,
            principal_id TEXT,
            reason TEXT NOT NULL,
            revoked_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id TEXT,
            check_type TEXT NOT NULL,
            passed BOOLEAN NOT NULL,
            output_snippet TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    existing_cols = {
        row[1] for row in conn.execute("PRAGMA table_info(governance_human_approvals)").fetchall()
    }
    for col_name, col_type in (
        ("credential_id", "TEXT"),
        ("key_id", "TEXT"),
        ("authentication_method", "TEXT"),
        ("credential_sha256", "TEXT"),
    ):
        if col_name not in existing_cols:
            conn.execute(f"ALTER TABLE governance_human_approvals ADD COLUMN {col_name} {col_type}")


def _write_audit(
    conn: sqlite3.Connection,
    *,
    operation_id: str,
    check_type: str,
    passed: bool,
    details: Dict[str, Any],
) -> None:
    snippet = json.dumps(details, sort_keys=True)[:4000]
    conn.execute(
        "INSERT INTO audit_logs (task_id, check_type, passed, output_snippet) VALUES (?, ?, ?, ?)",
        (operation_id, check_type, 1 if passed else 0, snippet),
    )


