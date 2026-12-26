"""
UniVerify 2.0 Evidence, Provenance & Attestation Package (`evidence/`).
"""

from univerify.evidence.artifact_identity import (
    ArtifactIdentity,
    compute_artifact_identity_from_code,
    compute_artifact_identity_from_dir,
)
from univerify.evidence.attestation import (
    AttestationEnvelope,
    KeyRecord,
    load_private_key_from_env,
    sign_manifest,
)
from univerify.evidence.canonicalization import canonical_json_bytes, canonical_sha256
from univerify.evidence.manifest import EvidenceManifest
from univerify.evidence.verification import verify_evidence_bundle

__all__ = [
    "ArtifactIdentity",
    "compute_artifact_identity_from_code",
    "compute_artifact_identity_from_dir",
    "AttestationEnvelope",
    "KeyRecord",
    "load_private_key_from_env",
    "sign_manifest",
    "canonical_json_bytes",
    "canonical_sha256",
    "EvidenceManifest",
    "verify_evidence_bundle",
]
