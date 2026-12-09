"""
Canonical Evidence Manifest (`UVM-R4`).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field, model_validator

from univerify.evidence.artifact_identity import ArtifactIdentity
from univerify.evidence.canonicalization import canonical_sha256


class EvidenceManifest(BaseModel):
    schema_version: str = "2.0"
    verification_id: str
    correlation_id: str = ""
    artifact_identity: ArtifactIdentity
    original_digest: str
    tested_digest: str
    final_digest: str
    static_evidence: Dict[str, Any] = Field(default_factory=dict)
    formal_evidence: Dict[str, Any] = Field(default_factory=dict)
    execution_evidence: Dict[str, Any] = Field(default_factory=dict)
    security_evidence: Dict[str, Any] = Field(default_factory=dict)
    decision_evidence: Dict[str, Any] = Field(default_factory=dict)
    policy_id: str = "default-fail-closed"
    policy_version: str = "2026.1"
    verifier_version: str = "2026.1.0"
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    manifest_digest: str = ""

    def compute_digest(self) -> str:
        payload = self.model_dump(exclude={"manifest_digest"})
        return canonical_sha256(payload)

    @model_validator(mode="after")
    def _bind_digest(self) -> "EvidenceManifest":
        if not self.manifest_digest:
            self.manifest_digest = self.compute_digest()
        return self
