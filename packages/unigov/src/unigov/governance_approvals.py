"""UF-MA-01: Persistent Governance & Genuine Human Approval Store in .unigov/state.db.

Separates machine policy authorization from genuine human approval:
- Policy engine may return POLICY_ALLOWED (with human_approved=False) for machine-authorized ops.
- Human-gated operations fail closed with PENDING_APPROVAL until an authorized human actor
  explicitly records HUMAN_APPROVED bound to (operation_id, scope_json).
- Machine actors (e.g. 'unigov-policy-engine', 'system', 'auto') are strictly forbidden from
  issuing human approvals.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from unigov._pillar_ports import resolve_pillar_symbol as _resolve_pillar_symbol

from .governance_approval_requests import (
    consume_approval_nonce,
    create_approval_challenge,
    create_approval_request,
    record_human_decision,
    record_verified_human_decision,
    revoke_approval,
    revoke_signing_key,
)
from .governance_approval_schema import (
    AUTHORIZED_HUMAN_APPROVER_ROLES,
    FORBIDDEN_MACHINE_APPROVERS,
    GovernanceApprovalError,
    _canonical_json,
    _scope_hash,
    _utc_now,
    _write_audit,
    ensure_governance_approval_schema,
)

__all__ = [
    "AUTHORIZED_HUMAN_APPROVER_ROLES",
    "FORBIDDEN_MACHINE_APPROVERS",
    "GovernanceApprovalError",
    "_canonical_json",
    "_scope_hash",
    "_utc_now",
    "_write_audit",
    "consume_approval_nonce",
    "create_approval_challenge",
    "create_approval_request",
    "ensure_governance_approval_schema",
    "evaluate_governance_approval",
    "record_human_decision",
    "record_verified_human_decision",
    "revoke_approval",
    "revoke_policy_decision",
    "revoke_signing_key",
    "verify_governance_decision_in_db",
]


def evaluate_governance_approval(
    db_path: Path,
    *,
    operation_id: str,
    operation_type: str,
    scope: Dict[str, Any],
    evidence_ids: List[str],
    require_human_approval: bool = True,
    correlation_id: Optional[str] = None,
    policy_context: Optional[Dict[str, Any]] = None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Evaluate policy authorization and, when required, verify genuine human approval in SQLite."""
    corr_id = correlation_id or f"corr-{uuid.uuid4().hex[:12]}"
    if not db_path.exists():
        return {
            "approved": False,
            "decision_id": f"gov-deny-{uuid.uuid4().hex[:8]}",
            "approver_id": "unigov-policy-engine",
            "human_approved": False,
            "policy_status": "POLICY_DENIED",
            "human_approval_status": "PENDING_APPROVAL" if require_human_approval else "NOT_REQUIRED",
            "reason": f"UniGov state.db not initialized at {db_path.parent}",
            "operation_id": operation_id,
            "approval_scope": scope,
            "evidence_refs": list(evidence_ids),
            "correlation_id": corr_id,
            "policy_context": policy_context or {},
        }

    if not evidence_ids:
        return {
            "approved": False,
            "decision_id": f"gov-deny-{uuid.uuid4().hex[:8]}",
            "approver_id": "unigov-policy-engine",
            "human_approved": False,
            "policy_status": "POLICY_DENIED",
            "human_approval_status": "PENDING_APPROVAL" if require_human_approval else "NOT_REQUIRED",
            "reason": "Missing required evidence_ids for governance approval.",
            "operation_id": operation_id,
            "approval_scope": scope,
            "evidence_refs": [],
            "correlation_id": corr_id,
            "policy_context": policy_context or {},
        }

    if not require_human_approval:
        # Legitimate machine-authorized operation: NEVER sets human_approved=True
        dec_id = f"gov-policy-{uuid.uuid4().hex[:10]}"
        now_iso = _utc_now().isoformat()
        s_json = _canonical_json(scope)
        s_hash = _scope_hash(operation_id, scope)
        try:
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            try:
                ensure_governance_approval_schema(conn)
                with conn:
                    conn.execute(
                        """
                        INSERT INTO governance_policy_decisions (
                            decision_id, operation_id, operation_type, scope_hash, scope_json,
                            policy_status, requires_human_approval, human_approved, producer_id,
                            evidence_refs_json, correlation_id, created_at
                        ) VALUES (?, ?, ?, ?, ?, 'POLICY_ALLOWED', 0, 0, 'unigov-policy-engine', ?, ?, ?)
                        """,
                        (dec_id, operation_id, operation_type, s_hash, s_json, json.dumps(list(evidence_ids)), corr_id, now_iso),
                    )
                    _write_audit(
                        conn,
                        operation_id=operation_id,
                        check_type="GOV_POLICY_ALLOWED",
                        passed=True,
                        details={"decision_id": dec_id, "operation_type": operation_type, "scope": scope},
                    )
            finally:
                conn.close()
        except sqlite3.Error as exc:
            return {
                "approved": False,
                "decision_id": f"gov-err-{uuid.uuid4().hex[:8]}",
                "approver_id": "unigov-policy-engine",
                "human_approved": False,
                "policy_status": "POLICY_DENIED",
                "human_approval_status": "NOT_REQUIRED",
                "reason": f"Fail-closed: policy persistence error: {exc}",
                "operation_id": operation_id,
                "approval_scope": scope,
                "evidence_refs": list(evidence_ids),
                "correlation_id": corr_id,
                "policy_context": policy_context or {},
            }
        return {
            "approved": True,
            "decision_id": dec_id,
            "approver_id": "unigov-policy-engine",
            "human_approved": False,
            "policy_status": "POLICY_ALLOWED",
            "human_approval_status": "NOT_REQUIRED",
            "reason": f"Policy authorized {operation_id} (machine-only, human_approved=False).",
            "operation_id": operation_id,
            "approval_scope": scope,
            "evidence_refs": list(evidence_ids),
            "correlation_id": corr_id,
            "policy_context": policy_context or {},
        }

    # Human approval required: fail closed on any DB error or missing/invalid approval
    ref_now = now or _utc_now()
    s_hash = _scope_hash(operation_id, scope)
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        try:
            ensure_governance_approval_schema(conn)
            row = conn.execute(
                """
                SELECT * FROM governance_human_approvals
                WHERE operation_id = ? AND scope_hash = ?
                ORDER BY created_at DESC LIMIT 1
                """,
                (operation_id, s_hash),
            ).fetchone()
            cred_consumed = False
            key_revoked = False
            if row is not None and row["human_status"] == "HUMAN_APPROVED":
                cred_id = row["credential_id"] if "credential_id" in row.keys() else None
                key_id = row["key_id"] if "key_id" in row.keys() else None
                actor_lower = (row["approver_id"] or "").strip().lower()
                if cred_id:
                    cred_consumed = (
                        conn.execute(
                            "SELECT 1 FROM governance_consumed_nonces WHERE credential_id = ? AND approval_request_id = ?",
                            (cred_id, row["approval_request_id"]),
                        ).fetchone()
                        is not None
                    )
                if key_id or actor_lower:
                    key_revoked = (
                        conn.execute(
                            "SELECT 1 FROM governance_revoked_keys WHERE key_id = ? OR (principal_id IS NOT NULL AND LOWER(principal_id) = ?)",
                            (key_id or "", actor_lower),
                        ).fetchone()
                        is not None
                    )
        finally:
            conn.close()
    except sqlite3.Error as exc:
        return {
            "approved": False,
            "decision_id": f"gov-err-{uuid.uuid4().hex[:8]}",
            "approver_id": "unigov-policy-engine",
            "human_approved": False,
            "policy_status": "POLICY_REQUIRES_HUMAN_APPROVAL",
            "human_approval_status": "PENDING_APPROVAL",
            "reason": f"Fail-closed: approval backend error: {exc}",
            "operation_id": operation_id,
            "approval_scope": scope,
            "evidence_refs": list(evidence_ids),
            "correlation_id": corr_id,
            "policy_context": policy_context or {},
        }

    if row is None:
        req = create_approval_request(
            db_path,
            operation_id=operation_id,
            operation_type=operation_type,
            scope=scope,
            evidence_refs=evidence_ids,
            policy_context=policy_context,
            correlation_id=corr_id,
        )
        return {
            "approved": False,
            "decision_id": f"gov-pending-{uuid.uuid4().hex[:8]}",
            "approval_request_id": req["approval_request_id"],
            "approver_id": "pending-human-decision",
            "human_approved": False,
            "policy_status": "POLICY_REQUIRES_HUMAN_APPROVAL",
            "human_approval_status": "PENDING_APPROVAL",
            "reason": f"Human approval required for {operation_id}; request '{req['approval_request_id']}' is PENDING_APPROVAL.",
            "operation_id": operation_id,
            "approval_scope": scope,
            "evidence_refs": list(evidence_ids),
            "correlation_id": req["correlation_id"],
            "policy_context": policy_context or {},
        }

    status = row["human_status"]
    if status == "HUMAN_APPROVED":
        # Re-verify expiry and approver authenticity
        exp_dt: Optional[datetime] = None
        if row["expires_at"]:
            exp_dt = datetime.fromisoformat(row["expires_at"])
            if exp_dt.tzinfo is None:
                exp_dt = exp_dt.replace(tzinfo=timezone.utc)
            if ref_now >= exp_dt:
                status = "APPROVAL_EXPIRED"

        actor = (row["approver_id"] or "").strip()
        role = (row["approver_role"] or "").strip().lower()
        if status == "HUMAN_APPROVED" and (
            not actor
            or actor.lower() in FORBIDDEN_MACHINE_APPROVERS
            or role not in AUTHORIZED_HUMAN_APPROVER_ROLES
        ):
            return {
                "approved": False,
                "decision_id": f"gov-deny-{uuid.uuid4().hex[:8]}",
                "approval_request_id": row["approval_request_id"],
                "approver_id": actor or "unknown",
                "approver_role": role or None,
                "human_approved": False,
                "policy_status": "POLICY_REQUIRES_HUMAN_APPROVAL",
                "human_approval_status": "HUMAN_REJECTED",
                "reason": f"Invalid or unauthorized approver '{actor}' (role='{role}').",
                "operation_id": operation_id,
                "approval_scope": scope,
                "evidence_refs": list(evidence_ids),
                "correlation_id": row["correlation_id"],
                "policy_context": policy_context or {},
            }

        cred_id = row["credential_id"] if "credential_id" in row.keys() else None
        key_id = row["key_id"] if "key_id" in row.keys() else None
        if status == "HUMAN_APPROVED" and (not cred_id or not key_id or not cred_consumed):
            return {
                "approved": False,
                "decision_id": f"gov-deny-{uuid.uuid4().hex[:8]}",
                "approval_request_id": row["approval_request_id"],
                "approver_id": actor or "unknown",
                "approver_role": role or None,
                "human_approved": False,
                "policy_status": "POLICY_REQUIRES_HUMAN_APPROVAL",
                "human_approval_status": "PENDING_APPROVAL",
                "reason": "Human approval lacks verified cryptographic credential or consumed nonce.",
                "operation_id": operation_id,
                "approval_scope": scope,
                "evidence_refs": list(evidence_ids),
                "correlation_id": row["correlation_id"],
                "policy_context": policy_context or {},
            }
        if status == "HUMAN_APPROVED" and key_revoked:
            return {
                "approved": False,
                "decision_id": f"gov-revoked-{uuid.uuid4().hex[:8]}",
                "approval_request_id": row["approval_request_id"],
                "approver_id": actor,
                "approver_role": role,
                "human_approved": False,
                "policy_status": "POLICY_REQUIRES_HUMAN_APPROVAL",
                "human_approval_status": "APPROVAL_REVOKED",
                "reason": f"Signing key '{key_id}' or principal '{actor}' has been revoked.",
                "operation_id": operation_id,
                "approval_scope": scope,
                "evidence_refs": list(evidence_ids),
                "correlation_id": row["correlation_id"],
                "policy_context": policy_context or {},
            }

        if status == "HUMAN_APPROVED":
            dec_ts = datetime.fromisoformat(row["decided_at"]) if row["decided_at"] else None
            return {
                "approved": True,
                "decision_id": row["approval_request_id"],
                "approval_request_id": row["approval_request_id"],
                "approver_id": actor,
                "approver_role": role,
                "human_approved": True,
                "policy_status": "POLICY_REQUIRES_HUMAN_APPROVAL",
                "human_approval_status": "HUMAN_APPROVED",
                "decision_timestamp": dec_ts,
                "expires_at": exp_dt,
                "reason": row["reason"] or f"Human approved {operation_id} by {actor}",
                "operation_id": operation_id,
                "approval_scope": scope,
                "evidence_refs": list(evidence_ids),
                "correlation_id": row["correlation_id"],
                "policy_context": policy_context or {},
            }

    return {
        "approved": False,
        "decision_id": f"gov-{status.lower()}-{uuid.uuid4().hex[:8]}",
        "approval_request_id": row["approval_request_id"],
        "approver_id": row["approver_id"] or "pending-human-decision",
        "approver_role": row["approver_role"],
        "human_approved": False,
        "policy_status": "POLICY_REQUIRES_HUMAN_APPROVAL",
        "human_approval_status": status,
        "reason": f"Operation {operation_id} not approved (status={status}): {row['reason']}",
        "operation_id": operation_id,
        "approval_scope": scope,
        "evidence_refs": list(evidence_ids),
        "correlation_id": row["correlation_id"],
        "policy_context": policy_context or {},
    }


def revoke_policy_decision(
    db_path: Path,
    *,
    decision_id: str,
    revoked_by: str,
    reason: str = "Policy decision revoked",
) -> None:
    """Revoke a previously recorded machine policy decision in .unigov/state.db."""
    now_iso = _utc_now().isoformat()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        ensure_governance_approval_schema(conn)
        with conn:
            cur = conn.execute(
                "UPDATE governance_policy_decisions SET revoked_at = ? WHERE decision_id = ?",
                (now_iso, decision_id),
            )
            if cur.rowcount == 0:
                raise GovernanceApprovalError(f"Policy decision '{decision_id}' not found.")
            _write_audit(
                conn,
                operation_id=decision_id,
                check_type="GOV_POLICY_REVOKED",
                passed=False,
                details={"decision_id": decision_id, "revoked_by": revoked_by, "reason": reason},
            )
    finally:
        conn.close()


def verify_governance_decision_in_db(
    db_path: Path,
    *,
    decision_id: str,
    operation_id: str,
    expected_scope: Dict[str, Any],
    require_human_approval: bool,
    now: Optional[datetime] = None,
) -> tuple[bool, str, Dict[str, Any]]:
    """Authoritatively cross-check governance_decision_id against .unigov/state.db.

    Returns (valid, reason, metadata). Never trusts caller-supplied Pydantic flags.
    """
    if not db_path.exists() or not decision_id.strip():
        return False, "MISSING_GOVERNANCE_DB_OR_DECISION_ID", {}

    s_hash = _scope_hash(operation_id, expected_scope)
    ref_now = now or _utc_now()
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        try:
            ensure_governance_approval_schema(conn)
            if require_human_approval:
                row = conn.execute(
                    "SELECT * FROM governance_human_approvals WHERE approval_request_id = ?",
                    (decision_id,),
                ).fetchone()
                if row is None:
                    return False, "AUTHORIZATION_PENDING: Human approval record not found in UniGov DB.", {}
                if row["operation_id"] != operation_id or row["scope_hash"] != s_hash:
                    return False, "GOVERNANCE_BINDING_MISMATCH: Approval bound to different operation or scope.", {}
                if row["human_status"] != "HUMAN_APPROVED":
                    return False, f"AUTHORIZATION_PENDING: Human approval status is {row['human_status']}.", {}
                if row["revoked_at"] is not None:
                    return False, "GOVERNANCE_DECISION_REVOKED", {}
                if row["expires_at"]:
                    exp = datetime.fromisoformat(row["expires_at"])
                    if exp.tzinfo is None:
                        exp = exp.replace(tzinfo=timezone.utc)
                    if ref_now >= exp:
                        return False, "GOVERNANCE_DECISION_EXPIRED", {}
                actor = (row["approver_id"] or "").strip().lower()
                role = (row["approver_role"] or "").strip().lower()
                if not actor or actor in FORBIDDEN_MACHINE_APPROVERS or role not in AUTHORIZED_HUMAN_APPROVER_ROLES:
                    return False, "UNAUTHORIZED_APPROVER", {}
                cred_id = row["credential_id"] if "credential_id" in row.keys() else None
                key_id = row["key_id"] if "key_id" in row.keys() else None
                if not cred_id or not key_id:
                    return False, "HUMAN_CREDENTIAL_PROVENANCE_MISSING", {}
                consumed = conn.execute(
                    "SELECT 1 FROM governance_consumed_nonces WHERE credential_id = ? AND approval_request_id = ?",
                    (cred_id, row["approval_request_id"]),
                ).fetchone()
                if consumed is None:
                    return False, "HUMAN_CREDENTIAL_NONCE_UNRECORDED", {}
                rev_key = conn.execute(
                    "SELECT 1 FROM governance_revoked_keys WHERE key_id = ? OR (principal_id IS NOT NULL AND LOWER(principal_id) = ?)",
                    (key_id, actor),
                ).fetchone()
                if rev_key is not None:
                    return False, "GOVERNANCE_SIGNING_KEY_REVOKED", {}
                return True, "HUMAN_RECORD_VALID", dict(row)

            # Machine-permitted non-human-gated operation
            prow = conn.execute(
                "SELECT * FROM governance_policy_decisions WHERE decision_id = ?",
                (decision_id,),
            ).fetchone()
            if prow is None:
                return False, "GOVERNANCE_DECISION_NOT_FOUND: Policy decision missing in UniGov DB.", {}
            if prow["operation_id"] != operation_id or prow["scope_hash"] != s_hash:
                return False, "GOVERNANCE_BINDING_MISMATCH: Policy decision bound to different operation or scope.", {}
            if prow["revoked_at"] is not None:
                return False, "GOVERNANCE_DECISION_REVOKED", {}
            if prow["policy_status"] != "POLICY_ALLOWED" or prow["producer_id"] != "unigov-policy-engine":
                return False, "UNTRUSTED_OR_DENIED_POLICY_DECISION", {}
            return True, "POLICY_RECORD_VALID", dict(prow)
        finally:
            conn.close()
    except sqlite3.Error as exc:
        return False, f"GOVERNANCE_DB_ERROR: {exc}", {}


_resolve_pillar_symbol("unibus.contracts", "register_governance_verifier")(verify_governance_decision_in_db)
