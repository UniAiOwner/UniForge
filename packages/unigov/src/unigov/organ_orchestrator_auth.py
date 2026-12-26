"""Authorization, token, and pipeline result helpers for GovernedOrganOrchestrator."""

from __future__ import annotations

import hashlib
import hmac
import json
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from unigov.organ_contracts import (
    OrganEvidenceItem,
    OrganInvocationEnvelope,
    OrganResponseEnvelope,
    OrganResponseStatus,
)

DEFAULT_ALLOWED_ACTORS: frozenset[str] = frozenset(
    {
        "unigov-system",
        "orchestrator",
        "human-operator",
        "antigravity-agent",
    }
)


@dataclass(frozen=True)
class OrchestratedPipelineResult:
    """Aggregated outcome of a multi-organ intelligence pipeline run."""

    task_id: str
    task_revision: str
    correlation_id: str
    pipeline_status: str  # SUCCESS | PARTIAL | FAILED
    responses: dict[str, OrganResponseEnvelope]
    evidence: tuple[OrganEvidenceItem, ...]
    failed_organs: tuple[str, ...]
    bus_events_emitted: int


def issue_governance_token(
    secret: bytes,
    *,
    organ_id: str,
    capability: str,
    task_id: str,
    task_revision: str,
    actor: str,
) -> str:
    """Issue an HMAC-SHA256 authorization token bound to task, revision, capability, and actor."""
    msg = f"{organ_id}|{capability}|{task_id}|{task_revision}|{actor}".encode()
    return hmac.new(secret, msg, hashlib.sha256).hexdigest()


def verify_governance_token(
    secret: bytes,
    token: str,
    *,
    organ_id: str,
    capability: str,
    task_id: str,
    task_revision: str,
    actor: str,
) -> bool:
    """Constant-time verification of a governance authorization token."""
    expected = issue_governance_token(
        secret,
        organ_id=organ_id,
        capability=capability,
        task_id=task_id,
        task_revision=task_revision,
        actor=actor,
    )
    return hmac.compare_digest(token.strip(), expected)


def validate_invocation_actor(
    envelope: OrganInvocationEnvelope,
    *,
    registered_organs: set[str],
    allowed_actors: frozenset[str],
) -> tuple[str, str] | None:
    """Validate actor identity and anti-spoofing invariants.

    Returns `(error_code, error_message)` if invalid, or `None` when valid.
    """
    if envelope.actor in registered_organs or envelope.actor == envelope.organ_id:
        return (
            "SELF_AUTHORIZATION_FORBIDDEN",
            f"Organ '{envelope.actor}' cannot act as an authoritative governance actor",
        )
    for spoof_key in ("actor", "authorized_by", "claimed_by"):
        if spoof_key in envelope.payload and envelope.payload[spoof_key] != envelope.actor:
            return (
                "ACTOR_SPOOF_ATTEMPT",
                f"Payload field '{spoof_key}' does not match envelope actor '{envelope.actor}'",
            )
    if envelope.actor not in allowed_actors:
        return (
            "UNAUTHORIZED_ACTOR",
            f"Actor '{envelope.actor}' is not authorized to invoke organs",
        )
    return None


def verify_capability_authorization(
    envelope: OrganInvocationEnvelope,
    cap_spec: Any,
    row: sqlite3.Row,
    *,
    conn: sqlite3.Connection,
    governance_secret: bytes,
    authorization_verifier: Callable[[OrganInvocationEnvelope, Any, Any], tuple[bool, str]] | None,
) -> tuple[bool, str]:
    """Verify HMAC governance token or active task lease for privileged capabilities."""
    if authorization_verifier is not None:
        return authorization_verifier(envelope, cap_spec, row)

    token_valid = verify_governance_token(
        governance_secret,
        envelope.authorization_token or "",
        organ_id=envelope.organ_id,
        capability=envelope.capability,
        task_id=envelope.task_id,
        task_revision=envelope.task_revision,
        actor=envelope.actor,
    )
    has_active_lease = False
    row_cols = set(row.keys())
    if (
        "claimed_by" in row_cols
        and row["claimed_by"] == envelope.actor
        and row["lease_expires_at"]
    ):
        exp_row = conn.execute(
            "SELECT datetime(?) > datetime('now') AS active",
            (row["lease_expires_at"],),
        ).fetchone()
        has_active_lease = bool(exp_row and exp_row["active"])
    auth_ok = token_valid or has_active_lease
    auth_reason = (
        "ok"
        if auth_ok
        else "Authorization token failed canonical HMAC verification and actor holds no active task lease"
    )
    return auth_ok, auth_reason


def emit_bus_event(
    bus: Any | None,
    require_bus: bool,
    topic: str,
    payload: dict[str, Any],
    *,
    event_id: str | None = None,
) -> tuple[bool, str | None]:
    """Emit a JSON-serializable event to UniBus with transport isolation."""
    if not isinstance(topic, str) or not topic.strip():
        return False, "Malformed UniBus topic"
    try:
        json.dumps(payload, sort_keys=True)
    except (TypeError, ValueError) as exc:
        return False, f"Malformed UniBus payload: {exc}"
    if bus is None:
        return (not require_bus), ("UniBus not configured" if require_bus else None)
    try:
        bus.publish_event(topic=topic, payload=payload, event_id=event_id)
        return True, None
    except Exception as exc:  # UniBus transport isolation boundary; recorded in bus_err/audit
        return False, f"{type(exc).__name__}: {exc}"


def persist_audit_log(
    conn: sqlite3.Connection,
    *,
    task_id: str | None,
    check_type: str,
    passed: bool,
    details: dict[str, Any],
) -> tuple[bool, str | None]:
    """Persist an organ governance audit entry into `audit_logs`."""
    try:
        snippet = json.dumps(details, sort_keys=True)[:4000]
        with conn:
            conn.execute(
                "INSERT INTO audit_logs (task_id, check_type, passed, output_snippet) VALUES (?, ?, ?, ?)",
                (task_id, check_type, 1 if passed else 0, snippet),
            )
        return True, None
    except (sqlite3.Error, TypeError, ValueError) as exc:
        return False, f"{type(exc).__name__}: {exc}"


def build_rejected_response(
    conn: sqlite3.Connection,
    envelope: OrganInvocationEnvelope,
    *,
    status: OrganResponseStatus,
    error_code: str,
    error_message: str,
    audit_task_id: str | None,
) -> OrganResponseEnvelope:
    """Construct a rejected/failed response envelope and record its audit log entry."""
    response = OrganResponseEnvelope(
        organ_id=envelope.organ_id,
        capability=envelope.capability,
        status=status,
        correlation_id=envelope.correlation_id,
        idempotency_key=envelope.idempotency_key,
        task_id=envelope.task_id,
        task_revision=envelope.task_revision,
        data={},
        error_code=error_code,
        error_message=error_message,
    )
    persist_audit_log(
        conn,
        task_id=audit_task_id,
        check_type=f"ORGAN_{envelope.organ_id.upper()}",
        passed=False,
        details={
            "correlation_id": envelope.correlation_id,
            "capability": envelope.capability,
            "actor": envelope.actor,
            "status": status.value,
            "error_code": error_code,
            "error_message": error_message,
        },
    )
    return response

