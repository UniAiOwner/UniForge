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
from typing import Optional
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pydantic import BaseModel, Field

from univerify.evidence.manifest import EvidenceManifest


class KeyRecord(BaseModel):
    key_id: str
    signer_id: str
    public_key_pem: str
    not_before: str
    expires_at: str
    revoked: bool = False


class AttestationEnvelope(BaseModel):
    signer_id: str = ""
    key_id: str = ""
    algorithm: str = "Ed25519"
    signature_b64: str = ""
    manifest_digest: str
    nonce: str = Field(default_factory=lambda: uuid.uuid4().hex)
    issued_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    expires_at: str = ""
    signed: bool = False


def load_private_key_from_env(env_var: str = "UNIVERIFY_SIGNING_KEY_PEM") -> Optional[Ed25519PrivateKey]:
    """Load an Ed25519 private key from an external environment variable if configured."""
    pem_raw = os.environ.get(env_var)
    if not pem_raw:
        return None
    key = serialization.load_pem_private_key(pem_raw.encode("utf-8"), password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise ValueError("Configured signing key is not an Ed25519 private key.")
    return key


def sign_manifest(
    manifest: EvidenceManifest,
    *,
    signer_id: str = "univerify-authority",
    key_id: str = "",
    private_key: Optional[Ed25519PrivateKey] = None,
    ttl_seconds: int = 3600,
) -> AttestationEnvelope:
    """
    Sign `manifest.manifest_digest` using Ed25519 if `private_key` is provided.
    If no signing key is available, returns an explicit unsigned envelope (`signed=False`).
    """
    now = datetime.now(timezone.utc)
    exp = now + timedelta(seconds=ttl_seconds)
    if private_key is None:
        return AttestationEnvelope(
            signer_id=signer_id,
            key_id=key_id or "none",
            algorithm="none",
            signature_b64="",
            manifest_digest=manifest.manifest_digest,
            issued_at=now.isoformat(),
            expires_at=exp.isoformat(),
            signed=False,
        )

    sig = private_key.sign(manifest.manifest_digest.encode("utf-8"))
    return AttestationEnvelope(
        signer_id=signer_id,
        key_id=key_id,
        algorithm="Ed25519",
        signature_b64=base64.b64encode(sig).decode("ascii"),
        manifest_digest=manifest.manifest_digest,
        issued_at=now.isoformat(),
        expires_at=exp.isoformat(),
        signed=True,
    )
