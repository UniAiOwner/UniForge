"""UF-MA-01 Approval Requests, Challenges, Nonce Consumption & Verified Human Decisions."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional

from unigov.auth_provider import ApprovalChallenge, new_csprng_nonce
from unigov.credential_issuer import HumanApprovalCredential
from unigov.credential_verifier import CredentialVerificationError, verify_approval_credential

from .governance_approval_schema import (
    GovernanceApprovalError,
    _canonical_json,
    _scope_hash,
    _utc_now,
    _write_audit,
    ensure_governance_approval_schema,
)


def create_approval_request(
    db_path: Path,
    *,
    operation_id: str,
    operation_type: str,
    scope: Dict[str, Any],
    evidence_refs: List[str],
    policy_context: Optional[Dict[str, Any]] = None,
    correlation_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Create or return an existing PENDING_APPROVAL request bound to (operation_id, scope)."""
    if not operation_id.strip():
        raise GovernanceApprovalError("operation_id is required.")
    s_json = _canonical_json(scope)
    s_hash = _scope_hash(operation_id, scope)
    corr_id = correlation_id or f"corr-{uuid.uuid4().hex[:12]}"
    now_iso = _utc_now().isoformat()

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        ensure_governance_approval_schema(conn)
        existing = conn.execute(
            """
            SELECT * FROM governance_human_approvals
            WHERE operation_id = ? AND scope_hash = ? AND human_status = 'PENDING_APPROVAL'
            ORDER BY created_at DESC LIMIT 1
            """,
            (operation_id, s_hash),
        ).fetchone()
        if existing is not None:
            return dict(existing)

        req_id = f"apr-{uuid.uuid4().hex[:14]}"
        with conn:
            conn.execute(
                """
                INSERT INTO governance_human_approvals (
                    approval_request_id, operation_id, operation_type, scope_hash, scope_json,
                    policy_status, human_status, reason, evidence_refs_json, policy_context_json,
                    correlation_id, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    req_id,
                    operation_id,
                    operation_type,
                    s_hash,
                    s_json,
                    "POLICY_REQUIRES_HUMAN_APPROVAL",
                    "PENDING_APPROVAL",
                    "Awaiting genuine human approval.",
                    json.dumps(evidence_refs),
                    json.dumps(policy_context or {}, sort_keys=True),
                    corr_id,
                    now_iso,
                ),
            )
            _write_audit(
                conn,
                operation_id=operation_id,
                check_type="GOV_HUMAN_APPROVAL_REQUESTED",
                passed=True,
                details={"approval_request_id": req_id, "operation_type": operation_type, "scope": scope},
            )
        row = conn.execute(
            "SELECT * FROM governance_human_approvals WHERE approval_request_id = ?",
            (req_id,),
        ).fetchone()
        return dict(row)
    finally:
        conn.close()


def create_approval_challenge(
    db_path: Path,
    *,
    approval_request_id: str,
    operation_bindings: Optional[Dict[str, Any]] = None,
    ttl_seconds: int = 600,
    now: Optional[datetime] = None,
) -> ApprovalChallenge:
    """Create a challenge bound to an existing PENDING_APPROVAL request in .unigov/state.db."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        ensure_governance_approval_schema(conn)
        row = conn.execute(
            "SELECT * FROM governance_human_approvals WHERE approval_request_id = ?",
            (approval_request_id,),
        ).fetchone()
        if row is None:
            raise GovernanceApprovalError(f"Approval request '{approval_request_id}' not found.")
        ref_now = now or _utc_now()
        challenge = ApprovalChallenge(
            challenge_id=f"chg-{uuid.uuid4().hex[:14]}",
            challenge_nonce=new_csprng_nonce(),
            approval_request_id=row["approval_request_id"],
            operation_id=row["operation_id"],
            operation_type=row["operation_type"],
            scope_hash=row["scope_hash"],
            operation_bindings=operation_bindings or {},
            issued_at=ref_now.isoformat(),
            expires_at=(ref_now + timedelta(seconds=ttl_seconds)).isoformat(),
        )
        with conn:
            _write_audit(
                conn,
                operation_id=row["operation_id"],
                check_type="GOV_CHALLENGE_ISSUED",
                passed=True,
                details={
                    "approval_request_id": row["approval_request_id"],
                    "challenge_id": challenge.challenge_id,
                },
            )
        return challenge
    finally:
        conn.close()


def consume_approval_nonce(
    conn: sqlite3.Connection,
    *,
    credential: HumanApprovalCredential,
    consumed_at: Optional[datetime] = None,
) -> None:
    """Atomically consume single-use credential nonce inside caller's SQLite transaction."""
    ts = (consumed_at or _utc_now()).isoformat()
    try:
        conn.execute(
            """
            INSERT INTO governance_consumed_nonces (
                nonce, credential_id, approval_request_id, operation_id, key_id, consumed_at, expires_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                credential.nonce,
                credential.credential_id,
                credential.approval_request_id,
                credential.operation_id,
                credential.key_id,
                ts,
                credential.expires_at,
            ),
        )
    except sqlite3.IntegrityError as exc:
        raise GovernanceApprovalError(
            f"REPLAY_DETECTED: Nonce or credential '{credential.credential_id}' already consumed."
        ) from exc


def revoke_signing_key(
    db_path: Path,
    *,
    key_id: str,
    principal_id: Optional[str] = None,
    revoked_by: str,
    reason: str = "Signing key revoked",
) -> None:
    """Record a revoked signing key in .unigov/state.db."""
    now_iso = _utc_now().isoformat()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        ensure_governance_approval_schema(conn)
        with conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO governance_revoked_keys (key_id, principal_id, reason, revoked_at)
                VALUES (?, ?, ?, ?)
                """,
                (key_id, principal_id, reason, now_iso),
            )
            _write_audit(
                conn,
                operation_id=f"key:{key_id}",
                check_type="GOV_KEY_REVOKED",
                passed=False,
                details={"key_id": key_id, "principal_id": principal_id, "revoked_by": revoked_by, "reason": reason},
            )
    finally:
        conn.close()


def record_verified_human_decision(
    db_path: Path,
    *,
    registry_path: Path,
    credential: HumanApprovalCredential,
    approved: bool = True,
    reason: str = "",
    expected_scope: Optional[Dict[str, Any]] = None,
    expected_bindings: Optional[Dict[str, Any]] = None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Verify cryptographic HumanApprovalCredential, atomically consume nonce, and record decision."""
    ref_now = now or _utc_now()
    conn = sqlite3.connect(db_path, timeout=10.0, isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        ensure_governance_approval_schema(conn)
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("BEGIN IMMEDIATE")
        try:
            row = conn.execute(
                "SELECT * FROM governance_human_approvals WHERE approval_request_id = ?",
                (credential.approval_request_id,),
            ).fetchone()
            if row is None:
                raise GovernanceApprovalError(
                    f"Approval request '{credential.approval_request_id}' not found."
                )
            if expected_scope is not None and row["scope_json"] != _canonical_json(expected_scope):
                raise GovernanceApprovalError("Approval scope mismatch.")
            if row["human_status"] in ("APPROVAL_REVOKED", "APPROVAL_EXPIRED"):
                raise GovernanceApprovalError(
                    f"Cannot decide approval request '{credential.approval_request_id}' in state '{row['human_status']}'."
                )

            try:
                verified = verify_approval_credential(
                    credential=credential,
                    registry_path=registry_path,
                    expected_approval_request_id=row["approval_request_id"],
                    expected_operation_id=row["operation_id"],
                    expected_operation_type=row["operation_type"],
                    expected_scope_hash=row["scope_hash"],
                    expected_bindings=expected_bindings,
                    conn=conn,
                    now=ref_now,
                )
            except CredentialVerificationError as exc:
                _write_audit(
                    conn,
                    operation_id=row["operation_id"],
                    check_type="GOV_AUTH_FAILED",
                    passed=False,
                    details={
                        "approval_request_id": row["approval_request_id"],
                        "error_code": exc.code,
                        "error": str(exc),
                    },
                )
                conn.execute("COMMIT")
                raise GovernanceApprovalError(str(exc)) from exc

            try:
                consume_approval_nonce(conn, credential=credential, consumed_at=ref_now)
            except GovernanceApprovalError as exc:
                _write_audit(
                    conn,
                    operation_id=row["operation_id"],
                    check_type="GOV_REPLAY_REJECTED",
                    passed=False,
                    details={
                        "approval_request_id": row["approval_request_id"],
                        "credential_id": credential.credential_id,
                        "error": str(exc),
                    },
                )
                conn.execute("COMMIT")
                raise

            new_status = "HUMAN_APPROVED" if approved else "HUMAN_REJECTED"
            decided_iso = ref_now.isoformat()
            conn.execute(
                """
                UPDATE governance_human_approvals
                SET human_status = ?, approver_id = ?, approver_role = ?,
                    reason = ?, decided_at = ?, expires_at = ?,
                    credential_id = ?, key_id = ?, authentication_method = ?, credential_sha256 = ?
                WHERE approval_request_id = ?
                """,
                (
                    new_status,
                    verified["principal_id"],
                    verified["principal_role"],
                    reason or new_status,
                    decided_iso,
                    verified["expires_at"],
                    verified["credential_id"],
                    verified["key_id"],
                    verified["authentication_method"],
                    verified["credential_sha256"],
                    row["approval_request_id"],
                ),
            )
            _write_audit(
                conn,
                operation_id=row["operation_id"],
                check_type="GOV_HUMAN_APPROVED_CRYPTO" if approved else "GOV_HUMAN_REJECTED",
                passed=approved,
                details={
                    "approval_request_id": row["approval_request_id"],
                    "approver_id": verified["principal_id"],
                    "approver_role": verified["principal_role"],
                    "credential_id": verified["credential_id"],
                    "key_id": verified["key_id"],
                    "authentication_method": verified["authentication_method"],
                    "credential_sha256": verified["credential_sha256"],
                    "reason": reason,
                },
            )
            conn.execute("COMMIT")
        except Exception:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise

        updated = conn.execute(
            "SELECT * FROM governance_human_approvals WHERE approval_request_id = ?",
            (credential.approval_request_id,),
        ).fetchone()
        return dict(updated)
    finally:
        conn.close()


def record_human_decision(
    db_path: Path,
    *,
    approval_request_id: str,
    operation_id: str,
    approver_id: str,
    approver_role: str,
    approved: bool,
    reason: str = "",
    expected_scope: Optional[Dict[str, Any]] = None,
    expires_at: Optional[datetime] = None,
    credential: Optional[HumanApprovalCredential] = None,
    registry_path: Optional[Path] = None,
    expected_bindings: Optional[Dict[str, Any]] = None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Fail-closed human decision recorder requiring a verified HumanApprovalCredential."""
    if credential is None or registry_path is None:
        conn = sqlite3.connect(db_path)
        try:
            ensure_governance_approval_schema(conn)
            with conn:
                _write_audit(
                    conn,
                    operation_id=operation_id,
                    check_type="GOV_AUTH_FAILED",
                    passed=False,
                    details={
                        "approval_request_id": approval_request_id,
                        "approver_id": approver_id,
                        "reason": "Legacy string-only human approval rejected; cryptographic credential required.",
                    },
                )
        finally:
            conn.close()
        raise GovernanceApprovalError(
            "HUMAN_AUTHENTICATION_REQUIRED: Cryptographic HumanApprovalCredential and registry_path are required."
        )

    if credential.approval_request_id != approval_request_id or credential.operation_id != operation_id:
        raise GovernanceApprovalError(
            "Operation mismatch: credential does not match target approval_request_id/operation_id."
        )
    return record_verified_human_decision(
        db_path,
        registry_path=registry_path,
        credential=credential,
        approved=approved,
        reason=reason,
        expected_scope=expected_scope,
        expected_bindings=expected_bindings,
        now=now,
    )


def revoke_approval(
    db_path: Path,
    *,
    approval_request_id: str,
    revoked_by: str,
    reason: str = "Revoked by governance authority",
) -> Dict[str, Any]:
    """Revoke an existing approval request so it can no longer authorize operations."""
    clean_actor = (revoked_by or "").strip()
    if not clean_actor:
        raise GovernanceApprovalError("revoked_by is required.")
    now_iso = _utc_now().isoformat()

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        ensure_governance_approval_schema(conn)
        row = conn.execute(
            "SELECT * FROM governance_human_approvals WHERE approval_request_id = ?",
            (approval_request_id,),
        ).fetchone()
        if row is None:
            raise GovernanceApprovalError(f"Approval request '{approval_request_id}' not found.")
        with conn:
            conn.execute(
                """
                UPDATE governance_human_approvals
                SET human_status = 'APPROVAL_REVOKED', revoked_at = ?, reason = ?
                WHERE approval_request_id = ?
                """,
                (now_iso, reason, approval_request_id),
            )
            _write_audit(
                conn,
                operation_id=row["operation_id"],
                check_type="GOV_APPROVAL_REVOKED",
                passed=False,
                details={"approval_request_id": approval_request_id, "revoked_by": clean_actor, "reason": reason},
            )
        updated = conn.execute(
            "SELECT * FROM governance_human_approvals WHERE approval_request_id = ?",
            (approval_request_id,),
        ).fetchone()
        return dict(updated)
    finally:
        conn.close()


