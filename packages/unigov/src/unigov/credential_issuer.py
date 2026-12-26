"""H2: Trusted Human Approval Credential Issuer (RISK-01).

Separates human assertion verification & credential issuance from agents, executors,
and the UniGov policy engine. Neither agents nor policy engines may mint human credentials.
"""

from __future__ import annotations

import sys
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from cryptography.exceptions import InvalidSignature
from pydantic import BaseModel, Field

from unigov.auth_provider import (
    FORBIDDEN_MACHINE_ACTORS,
    ApprovalChallenge,
    AuthProviderError,
    HumanAuthAssertion,
    TrustedKeyRegistry,
    assertion_signing_payload,
    b64u_decode,
    b64u_encode,
    canonical_json_bytes,
    load_encrypted_private_key,
    new_csprng_nonce,
    require_interactive_tty,
)

CREDENTIAL_DOMAIN = b"UNIGOV-HUMAN-APPROVAL-V1\x00"
DEFAULT_CREDENTIAL_TTL_SECONDS = 900


class CredentialIssuanceError(ValueError):
    """Raised when credential issuance fails or is attempted by a forbidden actor."""


class HumanApprovalCredential(BaseModel):
    credential_id: str
    credential_version: str = "1.0"
    issuer: str
    subject: str
    principal_id: str
    principal_role: str
    approval_request_id: str
    operation_id: str
    operation_type: str
    scope_hash: str
    operation_bindings: Dict[str, Any] = Field(default_factory=dict)
    issued_at: str
    expires_at: str
    nonce: str
    key_id: str
    issuer_key_id: str
    authentication_method: str
    user_verification: str
    human_assertion: HumanAuthAssertion
    signature_algorithm: str = "Ed25519"
    signature: str


def credential_signing_payload(cred_fields: Dict[str, Any]) -> bytes:
    clean = {k: v for k, v in cred_fields.items() if k != "signature"}
    return CREDENTIAL_DOMAIN + canonical_json_bytes(clean)


def format_challenge_summary(challenge: ApprovalChallenge) -> str:
    lines = [
        "=== UNIGOV HUMAN APPROVAL CHALLENGE ===",
        f"Approval Request : {challenge.approval_request_id}",
        f"Operation ID     : {challenge.operation_id}",
        f"Operation Type   : {challenge.operation_type}",
        f"Scope Hash       : {challenge.scope_hash}",
        f"Bindings         : {challenge.operation_bindings}",
        f"Challenge Expires: {challenge.expires_at}",
        "=======================================",
    ]
    return "\n".join(lines)


class TrustedCredentialIssuer:
    """Trusted interactive issuer verifying HumanAuthAssertion and issuing HumanApprovalCredential."""

    def __init__(
        self,
        *,
        issuer_id: str,
        issuer_key_id: str,
        issuer_private_key_path: Path,
        registry_path: Path,
    ):
        clean_issuer = (issuer_id or "").strip()
        if not clean_issuer or clean_issuer.lower() in FORBIDDEN_MACHINE_ACTORS:
            raise CredentialIssuanceError(
                f"Issuer '{issuer_id}' is missing or forbidden machine actor."
            )
        self.issuer_id = clean_issuer
        self.issuer_key_id = issuer_key_id
        self.issuer_private_key_path = Path(issuer_private_key_path)
        self.registry = TrustedKeyRegistry(Path(registry_path))

    def verify_human_assertion(
        self,
        *,
        challenge: ApprovalChallenge,
        assertion: HumanAuthAssertion,
        now: Optional[datetime] = None,
    ) -> None:
        ref_now = now or datetime.now(timezone.utc)
        if assertion.challenge_id != challenge.challenge_id:
            raise CredentialIssuanceError("Assertion challenge_id mismatch.")
        if assertion.challenge_nonce != challenge.challenge_nonce:
            raise CredentialIssuanceError("Assertion challenge_nonce mismatch.")
        if assertion.approval_request_id != challenge.approval_request_id:
            raise CredentialIssuanceError("Assertion approval_request_id mismatch.")
        if assertion.operation_id != challenge.operation_id:
            raise CredentialIssuanceError("Assertion operation_id mismatch.")
        if assertion.operation_type != challenge.operation_type:
            raise CredentialIssuanceError("Assertion operation_type mismatch.")
        if assertion.scope_hash != challenge.scope_hash:
            raise CredentialIssuanceError("Assertion scope_hash mismatch.")

        ch_exp = datetime.fromisoformat(challenge.expires_at)
        if ch_exp.tzinfo is None:
            ch_exp = ch_exp.replace(tzinfo=timezone.utc)
        if ref_now >= ch_exp:
            raise CredentialIssuanceError("Challenge expired before credential issuance.")

        try:
            key_rec = self.registry.get_active_key(
                key_id=assertion.key_id,
                expected_key_type="principal",
                now=ref_now,
            )
        except AuthProviderError as exc:
            raise CredentialIssuanceError(f"Principal key verification failed: {exc}") from exc

        if key_rec.principal_id.lower() != assertion.principal_id.lower():
            raise CredentialIssuanceError("Principal ID does not match registered key owner.")
        if key_rec.principal_role.lower() != assertion.principal_role.lower():
            raise CredentialIssuanceError("Principal role does not match registered key role.")

        pub_key = self.registry.to_public_key(key_rec)
        payload = assertion_signing_payload(assertion.model_dump())
        try:
            pub_key.verify(b64u_decode(assertion.human_assertion_signature), payload)
        except InvalidSignature as exc:
            raise CredentialIssuanceError("Invalid human assertion Ed25519 signature.") from exc

    def issue_credential(
        self,
        *,
        challenge: ApprovalChallenge,
        assertion: HumanAuthAssertion,
        issuer_passphrase: Optional[str] = None,
        passphrase_reader: Optional[Callable[[str], str]] = None,
        enforce_tty: bool = True,
        ttl_seconds: int = DEFAULT_CREDENTIAL_TTL_SECONDS,
        now: Optional[datetime] = None,
        output_stream: Any = None,
    ) -> HumanApprovalCredential:
        if enforce_tty:
            require_interactive_tty()
            stream = output_stream or sys.stderr
            stream.write(format_challenge_summary(challenge) + "\n")
            stream.flush()

        ref_now = now or datetime.now(timezone.utc)
        self.verify_human_assertion(challenge=challenge, assertion=assertion, now=ref_now)

        try:
            issuer_rec = self.registry.get_active_key(
                key_id=self.issuer_key_id,
                expected_key_type="issuer",
                now=ref_now,
            )
        except AuthProviderError as exc:
            raise CredentialIssuanceError(f"Issuer key trust check failed: {exc}") from exc

        if issuer_rec.issuer_id != self.issuer_id:
            raise CredentialIssuanceError("Issuer ID mismatch with registered issuer key.")

        if issuer_passphrase is None:
            if passphrase_reader is not None:
                issuer_passphrase = passphrase_reader(
                    f"Enter passphrase for issuer key {self.issuer_key_id}: "
                )
            else:
                import getpass

                issuer_passphrase = getpass.getpass(
                    f"Enter passphrase for issuer key {self.issuer_key_id}: "
                )

        priv_key = load_encrypted_private_key(self.issuer_private_key_path, issuer_passphrase)
        cred_fields: Dict[str, Any] = {
            "credential_id": f"cred-{uuid.uuid4().hex[:16]}",
            "credential_version": "1.0",
            "issuer": self.issuer_id,
            "subject": assertion.principal_id,
            "principal_id": assertion.principal_id,
            "principal_role": assertion.principal_role,
            "approval_request_id": challenge.approval_request_id,
            "operation_id": challenge.operation_id,
            "operation_type": challenge.operation_type,
            "scope_hash": challenge.scope_hash,
            "operation_bindings": challenge.operation_bindings,
            "issued_at": ref_now.isoformat(),
            "expires_at": (ref_now + timedelta(seconds=ttl_seconds)).isoformat(),
            "nonce": new_csprng_nonce(),
            "key_id": assertion.key_id,
            "issuer_key_id": self.issuer_key_id,
            "authentication_method": assertion.authentication_method,
            "user_verification": assertion.user_verification,
            "human_assertion": assertion.model_dump(),
            "signature_algorithm": "Ed25519",
        }
        sig = priv_key.sign(credential_signing_payload(cred_fields))
        cred_fields["signature"] = b64u_encode(sig)
        return HumanApprovalCredential.model_validate(cred_fields)
