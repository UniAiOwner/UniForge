"""UF-MA-01: Persistent Governance & Genuine Human Approval Store in .unigov/state.db.

Separates machine policy authorization from genuine human approval:
- Policy engine may return POLICY_ALLOWED (with human_approved=False) for machine-authorized ops.
- Human-gated operations fail closed with PENDING_APPROVAL until an authorized human actor
  explicitly records HUMAN_APPROVED bound to (operation_id, scope_json).
- Machine actors (e.g. 'unigov-policy-engine', 'system', 'auto') are strictly forbidden from
  issuing human approvals.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from unigov.auth_provider import ApprovalChallenge, new_csprng_nonce
from unigov.credential_issuer import HumanApprovalCredential
from unigov.credential_verifier import CredentialVerificationError, verify_approval_credential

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


from unibus.contracts import register_governance_verifier as _register_governance_verifier  # noqa: E402

_register_governance_verifier(verify_governance_decision_in_db)
