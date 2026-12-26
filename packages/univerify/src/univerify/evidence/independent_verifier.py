"""
UV-C4 Independent Signature & Trust Verifier (Zero Private-Key Access).
"""

from __future__ import annotations

import base64
from datetime import datetime, timedelta, timezone
from typing import List, Literal, Optional, Tuple

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

from univerify.evidence.attestation import (
    AttestationEnvelope,
    build_canonical_attestation_payload,
)
from univerify.evidence.canonicalization import canonical_json_bytes
from univerify.evidence.key_provider import AttestationAuditLogger
from univerify.evidence.manifest import EvidenceManifest
from univerify.evidence.replay_store import ReplayStoreUnavailableError, SqliteReplayStore
from univerify.evidence.trust_registry import TrustKeyRegistry


class IndependentAttestationVerifier:
    """
    Private-key-free verifier resolving public keys strictly from `TrustKeyRegistry`
    and enforcing persistent replay protection via `SqliteReplayStore`.
    """

    def __init__(
        self,
        *,
        registry: Optional[TrustKeyRegistry] = None,
        replay_store: Optional[SqliteReplayStore] = None,
        audit_logger: Optional[AttestationAuditLogger] = None,
        clock_tolerance_sec: int = 30,
    ) -> None:
        self._registry = registry
        self._replay_store = replay_store
        self._audit = audit_logger or AttestationAuditLogger()
        self._clock_tolerance_sec = clock_tolerance_sec

    def verify(
        self,
        manifest: EvidenceManifest,
        attestation: Optional[AttestationEnvelope],
        *,
        expected_artifact_digest: Optional[str] = None,
        require_signature: bool = True,
        require_persistent_replay: bool = True,
        allow_historical_rotated: bool = True,
        allow_legacy_v1: bool = False,
        now: Optional[datetime] = None,
    ) -> Tuple[Literal["PASS", "INCOMPLETE", "INVALID"], List[str]]:
        errors: List[str] = []

        # 1. Recompute canonical manifest digest & artifact identity
        if manifest.manifest_digest != manifest.compute_digest():
            errors.append("MANIFEST_TAMPERED: manifest_digest does not match canonical contents.")
        if not (manifest.original_digest == manifest.tested_digest == manifest.final_digest):
            errors.append("ARTIFACT_MUTATION_DETECTED: original/tested/final digests differ.")
        if expected_artifact_digest and manifest.artifact_identity.artifact_sha256 != expected_artifact_digest:
            errors.append("ARTIFACT_MISMATCH: manifest artifact_sha256 does not match target artifact.")
        if errors:
            self._audit.record("VERIFICATION_FAILED", outcome="INVALID", details="; ".join(errors))
            return "INVALID", errors

        # 2. Unsigned handling
        if attestation is None or not attestation.signed:
            if require_signature:
                msg = "UNSIGNED_EVIDENCE: signature required by production policy."
                self._audit.record("VERIFICATION_FAILED", outcome="INCOMPLETE", details=msg)
                return "INCOMPLETE", [msg]
            return "PASS", []

        # 3. Registry & Replay store availability (INCOMPLETE if missing)
        if self._registry is None:
            msg = "TRUST_REGISTRY_UNAVAILABLE: independent verifier has no trust registry."
            self._audit.record("VERIFICATION_FAILED", outcome="INCOMPLETE", details=msg)
            return "INCOMPLETE", [msg]

        if require_persistent_replay and self._replay_store is None:
            msg = "REPLAY_STORE_UNAVAILABLE: persistent replay store required by strict policy."
            self._audit.record("VERIFICATION_FAILED", outcome="INCOMPLETE", details=msg)
            return "INCOMPLETE", [msg]

        # 4. Resolve trusted public key from registry
        cur = now or datetime.now(timezone.utc)
        entry, key_errors = self._registry.resolve_key(
            attestation.key_id,
            expected_signer_id=attestation.signer_id,
            algorithm=attestation.algorithm,
            check_expiry=True,
            allow_rotated_historical=allow_historical_rotated,
            clock_tolerance_sec=self._clock_tolerance_sec,
            now=cur,
        )
        if entry is None or key_errors:
            self._audit.record(
                "VERIFICATION_FAILED",
                key_id=attestation.key_id,
                signer_id=attestation.signer_id,
                attestation_id=attestation.attestation_id,
                outcome="INVALID",
                details="; ".join(key_errors),
            )
            return "INVALID", key_errors

        # 5. Attestation expiry & clock rollback check
        if attestation.manifest_digest != manifest.manifest_digest:
            return "INVALID", ["ATTESTATION_DIGEST_MISMATCH"]

        tol = timedelta(seconds=self._clock_tolerance_sec)
        if attestation.issued_at:
            try:
                iss_dt = datetime.fromisoformat(attestation.issued_at)
                if iss_dt - tol > cur:
                    return "INVALID", ["ATTESTATION_FROM_FUTURE: clock rollback or future timestamp."]
            except ValueError:
                return "INVALID", ["INVALID_ISSUED_AT_TIMESTAMP"]

        if attestation.expires_at:
            try:
                exp_dt = datetime.fromisoformat(attestation.expires_at)
                if cur - tol > exp_dt:
                    self._audit.record(
                        "KEY_OR_ATTESTATION_EXPIRED",
                        key_id=attestation.key_id,
                        attestation_id=attestation.attestation_id,
                        outcome="INVALID",
                        details="Attestation expired.",
                    )
                    return "INVALID", ["ATTESTATION_EXPIRED"]
            except ValueError:
                return "INVALID", ["INVALID_EXPIRY_TIMESTAMP"]

        # 6. Reconstruct canonical signed bytes & verify Ed25519 signature
        if attestation.schema_version != "2.0" and not allow_legacy_v1:
            msg = (
                f"LEGACY_SCHEMA_V1_REJECTED: schema_version='{attestation.schema_version}' "
                "is not permitted under strict v2.0 production policy."
            )
            self._audit.record(
                "VERIFICATION_FAILED",
                key_id=attestation.key_id,
                signer_id=attestation.signer_id,
                attestation_id=attestation.attestation_id,
                outcome="INVALID",
                details=msg,
            )
            return "INVALID", [msg]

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
            if attestation.signed_payload is not None and attestation.signed_payload != reconstructed:
                return "INVALID", ["CANONICAL_PAYLOAD_MISMATCH: signed_payload tampered."]
            signed_bytes = canonical_json_bytes(reconstructed)
        else:
            signed_bytes = manifest.manifest_digest.encode("utf-8")

        try:
            pub = serialization.load_pem_public_key(entry.public_key_pem.encode("utf-8"))
            if not isinstance(pub, Ed25519PublicKey):
                return "INVALID", ["UNSUPPORTED_PUBLIC_KEY_TYPE"]
            sig_bytes = base64.b64decode(attestation.signature_b64.encode("ascii"))
            pub.verify(sig_bytes, signed_bytes)
        except (InvalidSignature, ValueError, TypeError) as exc:
            self._audit.record(
                "VERIFICATION_FAILED",
                key_id=attestation.key_id,
                signer_id=attestation.signer_id,
                attestation_id=attestation.attestation_id,
                outcome="INVALID",
                details=f"INVALID_SIGNATURE: {exc}",
            )
            return "INVALID", [f"INVALID_SIGNATURE: {exc}"]

        # 7. Persistent replay protection (after signature & trust checks so unauthenticated garbage cannot pollute replay store)
        if self._replay_store is not None:
            try:
                ok_nonce, replay_err = self._replay_store.consume_nonce(
                    attestation.nonce,
                    attestation_id=attestation.attestation_id,
                    artifact_digest=manifest.artifact_identity.artifact_sha256,
                    expires_at=attestation.expires_at,
                )
            except ReplayStoreUnavailableError as exc:
                return "INCOMPLETE", [f"REPLAY_STORE_UNAVAILABLE: {exc}"]
            if not ok_nonce:
                self._audit.record(
                    "REPLAY_REJECTED",
                    key_id=attestation.key_id,
                    attestation_id=attestation.attestation_id,
                    outcome="INVALID",
                    details=replay_err or "Replay detected",
                )
                return "INVALID", [replay_err or "REPLAY_DETECTED"]

        self._audit.record(
            "VERIFICATION_PASSED",
            key_id=attestation.key_id,
            signer_id=attestation.signer_id,
            attestation_id=attestation.attestation_id,
            outcome="PASS",
            details=f"artifact={manifest.artifact_identity.artifact_sha256[:16]}",
        )
        return "PASS", []
