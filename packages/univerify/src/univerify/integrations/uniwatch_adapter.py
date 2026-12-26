"""
UniWatch Change-Triggered Re-Verification Adapter (`UVM-R6`).
"""

from __future__ import annotations

from typing import Dict, Set, Tuple

from univerify.evidence.artifact_identity import compute_artifact_identity_from_code
from univerify.evidence.attestation import AttestationEnvelope, KeyRecord
from univerify.evidence.manifest import EvidenceManifest
from univerify.evidence.verification import verify_evidence_bundle


class UniWatchReverificationAdapter:
    """
    Ensures modified artifacts invalidate prior PASS certificates and
    duplicate/replayed correlation IDs are rejected.
    """

    def __init__(self) -> None:
        self._verified_digests: Dict[str, str] = {}
        self._seen_nonces: Set[str] = set()

    def requires_reverification(self, file_path: str, current_code: str) -> Tuple[bool, str]:
        current_digest = compute_artifact_identity_from_code(
            current_code, filename=file_path
        ).artifact_sha256
        prev = self._verified_digests.get(file_path)
        if prev is None or prev != current_digest:
            return True, current_digest
        return False, current_digest

    def record_verified(self, file_path: str, digest: str) -> None:
        self._verified_digests[file_path] = digest

    def validate_cached_evidence(
        self,
        *,
        file_path: str,
        current_code: str,
        manifest: EvidenceManifest,
        attestation: AttestationEnvelope,
        trusted_keys: Dict[str, KeyRecord],
    ) -> Tuple[bool, list[str]]:
        current_digest = compute_artifact_identity_from_code(
            current_code, filename=file_path
        ).artifact_sha256
        return verify_evidence_bundle(
            manifest,
            attestation,
            trusted_keys=trusted_keys,
            seen_nonces=self._seen_nonces,
            expected_artifact_digest=current_digest,
            require_signature=True,
        )
