"""
Asymmetric Ed25519 Attestation & Key Lifecycle (`UVM-R4`).

- Zero hardcoded private keys.
- Signing authority and verification authority are strictly separated.
- Missing signing key produces an explicit unsigned envelope (`signed=False`).
"""

from __future__ import annotations

import base64
import os
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pydantic import BaseModel, Field

from univerify.evidence.canonicalization import canonical_json_bytes
from univerify.evidence.manifest import EvidenceManifest


class KeyRecord(BaseModel):
    key_id: str
    signer_id: str
    public_key_pem: str
    not_before: str
    expires_at: str
    revoked: bool = False


class AttestationEnvelope(BaseModel):
    schema_version: str = "2.0"
    attestation_id: str = Field(default_factory=lambda: f"att-{uuid.uuid4().hex[:12]}")
    signer_id: str = ""
    key_id: str = ""
    algorithm: str = "Ed25519"
    signature_b64: str = ""
    manifest_digest: str
    nonce: str = Field(default_factory=lambda: uuid.uuid4().hex)
    issued_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    expires_at: str = ""
    signed: bool = False
    signed_payload: Optional[Dict[str, Any]] = None


def load_private_key_from_env(env_var: str = "UNIVERIFY_SIGNING_KEY_PEM") -> Optional[Ed25519PrivateKey]:
    """Load an Ed25519 private key from an external environment variable if configured."""
    pem_raw = os.environ.get(env_var)
    if not pem_raw:
        return None
    key = serialization.load_pem_private_key(pem_raw.encode("utf-8"), password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise ValueError("Configured signing key is not an Ed25519 private key.")
    return key


def build_canonical_attestation_payload(
    manifest: EvidenceManifest,
    *,
    attestation_id: str,
    signer_id: str,
    key_id: str,
    algorithm: str,
    issued_at: str,
    expires_at: str,
    nonce: str,
    decision: str = "PASS",
) -> Dict[str, Any]:
    return {
        "schema_version": "2.0",
        "attestation_id": attestation_id,
        "artifact": {
            "artifact_id": manifest.artifact_identity.artifact_id,
            "digest_algorithm": "sha256",
            "digest": manifest.artifact_identity.artifact_sha256,
        },
        "evidence": {
            "manifest_digest": manifest.manifest_digest,
        },
        "verification": {
            "verification_id": manifest.verification_id,
            "decision": decision,
            "policy_id": manifest.policy_version,
        },
        "signer": {
            "signer_id": signer_id,
            "key_id": key_id,
            "algorithm": algorithm,
        },
        "validity": {
            "issued_at": issued_at,
            "expires_at": expires_at,
        },
        "replay": {
            "nonce": nonce,
        },
    }


def sign_manifest(
    manifest: EvidenceManifest,
    *,
    signer_id: str = "univerify-authority",
    key_id: str = "",
    private_key: Optional[Ed25519PrivateKey] = None,
    ttl_seconds: int = 3600,
    decision: str = "PASS",
) -> AttestationEnvelope:
    """
    Sign canonical attestation payload (`schema_version="2.0"`) using Ed25519 if `private_key` is provided.
    If no signing key is available, returns an explicit unsigned envelope (`signed=False`).
    """
    now = datetime.now(timezone.utc)
    exp = now + timedelta(seconds=ttl_seconds)
    att_id = f"att-{uuid.uuid4().hex[:12]}"
    nonce = uuid.uuid4().hex
    issued_iso = now.isoformat()
    exp_iso = exp.isoformat()

    if private_key is None:
        return AttestationEnvelope(
            schema_version="2.0",
            attestation_id=att_id,
            signer_id=signer_id,
            key_id=key_id or "none",
            algorithm="none",
            signature_b64="",
            manifest_digest=manifest.manifest_digest,
            nonce=nonce,
            issued_at=issued_iso,
            expires_at=exp_iso,
            signed=False,
        )

    payload = build_canonical_attestation_payload(
        manifest,
        attestation_id=att_id,
        signer_id=signer_id,
        key_id=key_id,
        algorithm="Ed25519",
        issued_at=issued_iso,
        expires_at=exp_iso,
        nonce=nonce,
        decision=decision,
    )
    sig = private_key.sign(canonical_json_bytes(payload))
    return AttestationEnvelope(
        schema_version="2.0",
        attestation_id=att_id,
        signer_id=signer_id,
        key_id=key_id,
        algorithm="Ed25519",
        signature_b64=base64.b64encode(sig).decode("ascii"),
        manifest_digest=manifest.manifest_digest,
        nonce=nonce,
        issued_at=issued_iso,
        expires_at=exp_iso,
        signed=True,
        signed_payload=payload,
    )
