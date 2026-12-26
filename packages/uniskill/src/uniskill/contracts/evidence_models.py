"""WS-05: Evidence Contract models and T0-T4 Trust Classification."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from enum import StrEnum
from typing import Any, Dict, FrozenSet, List, Optional, Set

from pydantic import BaseModel, Field


class TrustTier(StrEnum):
    T0_UNTRUSTED = "T0"
    T1_PARSED = "T1"
    T2_INTEGRITY_VERIFIED = "T2"
    T3_COMPATIBILITY_TESTED = "T3"
    T4_GOVERNANCE_VERIFIED = "T4"


class EvidenceType(StrEnum):
    PARSE_VALIDATION = "PARSE_VALIDATION"
    INTEGRITY_DIGEST = "INTEGRITY_DIGEST"
    PROVENANCE_SIGNATURE = "PROVENANCE_SIGNATURE"
    DEPENDENCY_RESOLUTION = "DEPENDENCY_RESOLUTION"
    COMPATIBILITY_TEST = "COMPATIBILITY_TEST"
    GOVERNANCE_APPROVAL = "GOVERNANCE_APPROVAL"
    INDEPENDENT_VERIFICATION = "INDEPENDENT_VERIFICATION"


TIER_MINIMUM_EVIDENCE: Dict[TrustTier, FrozenSet[EvidenceType]] = {
    TrustTier.T0_UNTRUSTED: frozenset(),
    TrustTier.T1_PARSED: frozenset({EvidenceType.PARSE_VALIDATION}),
    TrustTier.T2_INTEGRITY_VERIFIED: frozenset({
        EvidenceType.PARSE_VALIDATION,
        EvidenceType.INTEGRITY_DIGEST,
        EvidenceType.PROVENANCE_SIGNATURE,
    }),
    TrustTier.T3_COMPATIBILITY_TESTED: frozenset({
        EvidenceType.PARSE_VALIDATION,
        EvidenceType.INTEGRITY_DIGEST,
        EvidenceType.PROVENANCE_SIGNATURE,
        EvidenceType.DEPENDENCY_RESOLUTION,
        EvidenceType.COMPATIBILITY_TEST,
    }),
    TrustTier.T4_GOVERNANCE_VERIFIED: frozenset({
        EvidenceType.PARSE_VALIDATION,
        EvidenceType.INTEGRITY_DIGEST,
        EvidenceType.PROVENANCE_SIGNATURE,
        EvidenceType.DEPENDENCY_RESOLUTION,
        EvidenceType.COMPATIBILITY_TEST,
        EvidenceType.GOVERNANCE_APPROVAL,
        EvidenceType.INDEPENDENT_VERIFICATION,
    }),
}


class EvidenceRecord(BaseModel):
    """Immutable verifiable evidence artifact bound to a specific skill version."""

    evidence_id: str = Field(..., min_length=1)
    skill_id: str = Field(..., min_length=1)
    skill_version: str = Field(..., min_length=1)
    evidence_type: EvidenceType
    issuer_id: str = Field(..., min_length=1)
    verifier_id: str = Field(..., min_length=1)
    purpose: str = Field(..., min_length=1)
    issued_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: Optional[datetime] = None
    artifact_digest: str = Field(..., min_length=8)
    details: Dict[str, Any] = Field(default_factory=dict)
    payload_digest: str = ""
    revoked: bool = False
    revocation_reason: Optional[str] = None

    def model_post_init(self, __context: Any) -> None:
        if not self.payload_digest:
            object.__setattr__(self, "payload_digest", self.compute_payload_digest())

    def compute_payload_digest(self) -> str:
        body = {
            "evidence_id": self.evidence_id,
            "skill_id": self.skill_id,
            "skill_version": self.skill_version,
            "evidence_type": self.evidence_type.value,
            "issuer_id": self.issuer_id,
            "verifier_id": self.verifier_id,
            "purpose": self.purpose,
            "issued_at": self.issued_at.isoformat(),
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "artifact_digest": self.artifact_digest,
            "details": self.details,
        }
        canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def verify_integrity(self) -> bool:
        return self.payload_digest == self.compute_payload_digest()

    def is_fresh(self, now: Optional[datetime] = None) -> bool:
        if self.revoked:
            return False
        if self.expires_at is None:
            return True
        ref = now or datetime.now(timezone.utc)
        exp = self.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        return ref < exp


def evaluate_trust_tier(
    records: List[EvidenceRecord],
    *,
    expected_artifact_digest: str,
    now: Optional[datetime] = None,
) -> TrustTier:
    """Deterministically derives highest satisfied TrustTier (T0-T4) from valid evidence."""
    valid_types: Set[EvidenceType] = set()
    for rec in records:
        if rec.revoked:
            continue
        if not rec.verify_integrity():
            continue
        if not rec.is_fresh(now=now):
            continue
        if rec.artifact_digest != expected_artifact_digest:
            continue
        valid_types.add(rec.evidence_type)

    for tier in (
        TrustTier.T4_GOVERNANCE_VERIFIED,
        TrustTier.T3_COMPATIBILITY_TESTED,
        TrustTier.T2_INTEGRITY_VERIFIED,
        TrustTier.T1_PARSED,
    ):
        if TIER_MINIMUM_EVIDENCE[tier].issubset(valid_types):
            return tier
    return TrustTier.T0_UNTRUSTED


class DuplicateSkillVersionError(ValueError):
    """Raised when attempting to overwrite an immutable published (skill_id, version)."""
