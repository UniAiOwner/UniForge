"""H3: Independent Cryptographic Credential Verifier (RISK-01).

Verifies both the TrustedCredentialIssuer Ed25519 signature and the embedded
HumanAuthAssertion Ed25519 signature, algorithm allowlist, scope/bindings,
expiry, clock skew, trust registry status, and SQLite revocation state.
"""

from __future__ import annotations

import hashlib
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional, Set

from cryptography.exceptions import InvalidSignature

from unigov.auth_provider import (
    AUTHORIZED_HUMAN_APPROVER_ROLES,
    FORBIDDEN_MACHINE_ACTORS,
    AuthProviderError,
    TrustedKeyRegistry,
    assertion_signing_payload,
    b64u_decode,
    canonical_json_bytes,
)
from unigov.credential_issuer import (
    HumanApprovalCredential,
    credential_signing_payload,
)

ALLOWED_SIGNATURE_ALGORITHMS: frozenset[str] = frozenset({"Ed25519"})
MAX_CLOCK_SKEW_SECONDS = 30


class CredentialVerificationError(ValueError):
    """Raised when a HumanApprovalCredential fails fail-closed verification."""

    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(f"{code}: {message}")


def _parse_utc(ts: str, label: str) -> datetime:
    try:
        dt = datetime.fromisoformat(ts)
    except Exception as exc:
        raise CredentialVerificationError("INVALID_TIMESTAMP", f"Invalid {label}: {exc}") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def credential_sha256(credential: HumanApprovalCredential) -> str:
    return hashlib.sha256(canonical_json_bytes(credential.model_dump())).hexdigest()


def _validate_operation_bindings(credential: HumanApprovalCredential) -> None:
    bindings = credential.operation_bindings or {}
    op_type = credential.operation_type.upper()
    if op_type == "TASK_CLOSURE":
        required = ("task_id", "task_scope_digest")
    elif op_type == "SKILL_PROMOTION":
        required = ("proposal_id", "candidate_digest", "target_version")
    else:
        required = ()

    missing = [field for field in required if not str(bindings.get(field, "")).strip()]
    if missing:
        raise CredentialVerificationError(
            "MISSING_OPERATION_BINDINGS",
            f"Missing required bindings for {op_type}: {missing}",
        )


def verify_approval_credential(
    *,
    credential: HumanApprovalCredential,
    registry_path: Path,
    expected_approval_request_id: str,
    expected_operation_id: str,
    expected_operation_type: str,
    expected_scope_hash: str,
    expected_bindings: Optional[Dict[str, Any]] = None,
    revoked_key_ids: Optional[Set[str]] = None,
    revoked_principals: Optional[Set[str]] = None,
    revoked_issuers: Optional[Set[str]] = None,
    revoked_credentials: Optional[Set[str]] = None,
    conn: Optional[sqlite3.Connection] = None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Perform complete fail-closed cryptographic verification of HumanApprovalCredential."""
    if credential.credential_version != "1.0":
        raise CredentialVerificationError(
            "UNSUPPORTED_CREDENTIAL_VERSION",
            f"Unsupported credential_version '{credential.credential_version}'.",
        )
    if credential.signature_algorithm not in ALLOWED_SIGNATURE_ALGORITHMS:
        raise CredentialVerificationError(
            "DISALLOWED_ALGORITHM",
            f"Signature algorithm '{credential.signature_algorithm}' is not allowlisted.",
        )

    issuer_clean = (credential.issuer or "").strip()
    pid_clean = (credential.principal_id or "").strip()
    role_clean = (credential.principal_role or "").strip().lower()
    if not issuer_clean or issuer_clean.lower() in FORBIDDEN_MACHINE_ACTORS:
        raise CredentialVerificationError(
            "FORBIDDEN_ISSUER",
            f"Issuer '{credential.issuer}' is missing or forbidden machine actor.",
        )
    if not pid_clean or pid_clean.lower() in FORBIDDEN_MACHINE_ACTORS:
        raise CredentialVerificationError(
            "FORBIDDEN_PRINCIPAL",
            f"Principal '{credential.principal_id}' is missing or forbidden machine actor.",
        )
    if role_clean not in AUTHORIZED_HUMAN_APPROVER_ROLES:
        raise CredentialVerificationError(
            "UNAUTHORIZED_ROLE",
            f"Role '{credential.principal_role}' is not authorized.",
        )
    if credential.subject.strip().lower() != pid_clean.lower():
        raise CredentialVerificationError("SUBJECT_MISMATCH", "subject does not match principal_id.")
    if not credential.nonce or len(credential.nonce.strip()) < 32:
        raise CredentialVerificationError("INVALID_NONCE", "Credential nonce missing or too short.")

    # Revocation checks (caller sets + SQLite ledger)
    if revoked_credentials and credential.credential_id in revoked_credentials:
        raise CredentialVerificationError("APPROVAL_REVOKED", "Credential ID is revoked.")
    if revoked_principals and pid_clean.lower() in {p.lower() for p in revoked_principals}:
        raise CredentialVerificationError("PRINCIPAL_REVOKED", "Principal is revoked.")
    if revoked_issuers and issuer_clean.lower() in {i.lower() for i in revoked_issuers}:
        raise CredentialVerificationError("ISSUER_REVOKED", "Issuer is revoked.")
    if revoked_key_ids and (
        credential.key_id in revoked_key_ids or credential.issuer_key_id in revoked_key_ids
    ):
        raise CredentialVerificationError("KEY_REVOKED", "Signing key is revoked.")

    if conn is not None:
        row = conn.execute(
            "SELECT 1 FROM governance_revoked_keys WHERE key_id IN (?, ?) OR (principal_id IS NOT NULL AND LOWER(principal_id) = ?)",
            (credential.key_id, credential.issuer_key_id, pid_clean.lower()),
        ).fetchone()
        if row is not None:
            raise CredentialVerificationError("KEY_OR_PRINCIPAL_REVOKED", "Revoked in governance DB.")

    # Scope & operation binding checks
    if credential.approval_request_id != expected_approval_request_id:
        raise CredentialVerificationError("APPROVAL_REQUEST_MISMATCH", "approval_request_id mismatch.")
    if credential.operation_id != expected_operation_id:
        raise CredentialVerificationError("OPERATION_ID_MISMATCH", "operation_id mismatch.")
    if credential.operation_type != expected_operation_type:
        raise CredentialVerificationError("OPERATION_TYPE_MISMATCH", "operation_type mismatch.")
    if credential.scope_hash != expected_scope_hash:
        raise CredentialVerificationError("SCOPE_HASH_MISMATCH", "scope_hash mismatch.")
    _validate_operation_bindings(credential)

    if expected_bindings:
        for k, expected_val in expected_bindings.items():
            if credential.operation_bindings.get(k) != expected_val:
                raise CredentialVerificationError(
                    "OPERATION_BINDING_MISMATCH",
                    f"Binding '{k}' mismatch.",
                )

    # Time & clock-skew checks
    ref_now = now or datetime.now(timezone.utc)
    issued_dt = _parse_utc(credential.issued_at, "issued_at")
    exp_dt = _parse_utc(credential.expires_at, "expires_at")
    if issued_dt > ref_now + timedelta(seconds=MAX_CLOCK_SKEW_SECONDS):
        raise CredentialVerificationError(
            "NOT_YET_VALID",
            "Credential issued_at exceeds allowed clock skew.",
        )
    if ref_now >= exp_dt:
        raise CredentialVerificationError("APPROVAL_EXPIRED", "Credential has expired.")

    # Trust registry lookups & Ed25519 signature verification (Issuer + Human Assertion)
    registry = TrustedKeyRegistry(Path(registry_path))
    try:
        issuer_rec = registry.get_active_key(
            key_id=credential.issuer_key_id,
            expected_key_type="issuer",
            now=ref_now,
        )
        principal_rec = registry.get_active_key(
            key_id=credential.key_id,
            expected_key_type="principal",
            now=ref_now,
        )
    except AuthProviderError as exc:
        raise CredentialVerificationError("UNTRUSTED_KEY_OR_REGISTRY", str(exc)) from exc

    if issuer_rec.issuer_id != issuer_clean:
        raise CredentialVerificationError("ISSUER_MISMATCH", "Credential issuer != registered issuer_id.")
    if principal_rec.principal_id.lower() != pid_clean.lower():
        raise CredentialVerificationError("PRINCIPAL_KEY_MISMATCH", "Key owner != principal_id.")
    if principal_rec.principal_role.lower() != role_clean:
        raise CredentialVerificationError("ROLE_KEY_MISMATCH", "Key role != principal_role.")

    # 1. Verify Issuer Ed25519 signature over HumanApprovalCredential
    issuer_pub = registry.to_public_key(issuer_rec)
    try:
        issuer_pub.verify(
            b64u_decode(credential.signature),
            credential_signing_payload(credential.model_dump()),
        )
    except InvalidSignature as exc:
        raise CredentialVerificationError("INVALID_ISSUER_SIGNATURE", "Issuer signature invalid.") from exc

    # 2. Verify embedded HumanAuthAssertion bindings & Ed25519 signature
    assertion = credential.human_assertion
    if (
        assertion.approval_request_id != credential.approval_request_id
        or assertion.operation_id != credential.operation_id
        or assertion.operation_type != credential.operation_type
        or assertion.scope_hash != credential.scope_hash
        or assertion.principal_id.lower() != pid_clean.lower()
        or assertion.key_id != credential.key_id
    ):
        raise CredentialVerificationError(
            "ASSERTION_CREDENTIAL_MISMATCH",
            "Embedded human assertion does not match credential claims.",
        )

    principal_pub = registry.to_public_key(principal_rec)
    try:
        principal_pub.verify(
            b64u_decode(assertion.human_assertion_signature),
            assertion_signing_payload(assertion.model_dump()),
        )
    except InvalidSignature as exc:
        raise CredentialVerificationError(
            "INVALID_HUMAN_ASSERTION_SIGNATURE",
            "Human assertion signature invalid.",
        ) from exc

    return {
        "verified": True,
        "credential_id": credential.credential_id,
        "credential_sha256": credential_sha256(credential),
        "principal_id": pid_clean,
        "principal_role": role_clean,
        "key_id": credential.key_id,
        "issuer": issuer_clean,
        "issuer_key_id": credential.issuer_key_id,
        "authentication_method": credential.authentication_method,
        "expires_at": exp_dt.isoformat(),
    }
