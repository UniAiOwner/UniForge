"""
Independent Evidence & Attestation Verifier (`UVM-R4`).
"""

from __future__ import annotations

import base64
from datetime import datetime, timezone
from typing import Dict, List, Optional, Set, Tuple
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from univerify.evidence.attestation import (
    AttestationEnvelope,
    KeyRecord,
    build_canonical_attestation_payload,
)
from univerify.evidence.canonicalization import canonical_json_bytes
from univerify.evidence.manifest import EvidenceManifest


def verify_evidence_bundle(
    manifest: EvidenceManifest,
    attestation: Optional[AttestationEnvelope],
    *,
    trusted_keys: Optional[Dict[str, KeyRecord]] = None,
    seen_nonces: Optional[Set[str]] = None,
    expected_artifact_digest: Optional[str] = None,
    require_signature: bool = True,
) -> Tuple[bool, List[str]]:
    """
    Independently verify manifest integrity, artifact binding, Ed25519 signature,
    key revocation, expiry, and replay protection.
    """
    errors: List[str] = []

    # 1. Recompute canonical manifest digest
    expected_m_digest = manifest.compute_digest()
    if manifest.manifest_digest != expected_m_digest:
        errors.append("MANIFEST_TAMPERED: manifest_digest does not match canonical contents.")

    # 2. Verify original == tested == final artifact digests
    if not (manifest.original_digest == manifest.tested_digest == manifest.final_digest):
        errors.append("ARTIFACT_MUTATION_DETECTED: original/tested/final digests differ.")

    if expected_artifact_digest and manifest.artifact_identity.artifact_sha256 != expected_artifact_digest:
        errors.append("ARTIFACT_MISMATCH: manifest artifact_sha256 does not match target artifact.")

    # 3. Signature & key lifecycle verification
    if attestation is None or not attestation.signed:
        if require_signature:
            errors.append("UNSIGNED_EVIDENCE: signature required by policy.")
        return (len(errors) == 0), errors

    if attestation.manifest_digest != manifest.manifest_digest:
        errors.append("ATTESTATION_DIGEST_MISMATCH: signature binds a different manifest.")

    if seen_nonces is not None:
        if attestation.nonce in seen_nonces:
            errors.append("REPLAY_DETECTED: attestation nonce already consumed.")
        else:
            seen_nonces.add(attestation.nonce)

    now = datetime.now(timezone.utc)
    if attestation.expires_at:
        try:
            exp_dt = datetime.fromisoformat(attestation.expires_at)
            if now > exp_dt:
                errors.append("ATTESTATION_EXPIRED: evidence signature has expired.")
        except ValueError:
            errors.append("INVALID_EXPIRY_TIMESTAMP")

    keys = trusted_keys or {}
    rec = keys.get(attestation.key_id)
    if rec is None:
        errors.append(f"UNKNOWN_SIGNER_KEY: key_id '{attestation.key_id}' is not trusted.")
        return False, errors

    if rec.revoked:
        errors.append(f"KEY_REVOKED: key_id '{attestation.key_id}' has been revoked.")

    if rec.signer_id != attestation.signer_id:
        errors.append("SIGNER_IDENTITY_MISMATCH")

    try:
        pub = serialization.load_pem_public_key(rec.public_key_pem.encode("utf-8"))
        if attestation.schema_version == "2.0" or attestation.signed_payload is not None:
            reconstructed = build_canonical_attestation_payload(
                manifest,
                attestation_id=attestation.attestation_id,
                signer_id=attestation.signer_id,
                key_id=attestation.key_id,
                algorithm=attestation.algorithm,
                issued_at=attestation.issued_at,
                expires_at=attestation.expires_at,
                nonce=attestation.nonce,
            )
            signed_bytes = canonical_json_bytes(reconstructed)
        else:
            signed_bytes = manifest.manifest_digest.encode("utf-8")

        if not isinstance(pub, Ed25519PublicKey):
            errors.append("UNSUPPORTED_PUBLIC_KEY_TYPE")
        else:
            sig_bytes = base64.b64decode(attestation.signature_b64.encode("ascii"))
            pub.verify(sig_bytes, signed_bytes)
    except (InvalidSignature, ValueError, TypeError) as exc:
        errors.append(f"INVALID_SIGNATURE: {exc}")

    return (len(errors) == 0), errors
