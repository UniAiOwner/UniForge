"""WS-06: Trust Assessment Models, Policies, and Ports (Blueprint v1.0)."""
from __future__ import annotations

import hashlib
import json
import platform
import sys
from datetime import datetime, timezone
from enum import StrEnum
from typing import Dict, FrozenSet, List, Optional, Protocol, Tuple

from pydantic import BaseModel, Field

from uniskill.contracts.evidence import EvidenceRecord, TrustTier
from uniskill.contracts.lifecycle import SkillLifecycleState

CURRENT_UNISKILL_API_VERSION = "2026.1.0"
TRUST_ENGINE_VERSION = "1.0.0"


def _parse_semver_tuple(ver: str) -> Tuple[int, int, int]:
    core = ver.split("-", 1)[0].split("+", 1)[0]
    parts = core.split(".")
    return int(parts[0]), int(parts[1]), int(parts[2])


def _satisfies_version_constraint(version: str, constraint: str) -> bool:
    c = constraint.strip()
    v_tup = _parse_semver_tuple(version)
    if c.startswith(">="):
        return v_tup >= _parse_semver_tuple(c[2:].strip())
    if c.startswith("<="):
        return v_tup <= _parse_semver_tuple(c[2:].strip())
    if c.startswith("=="):
        return v_tup == _parse_semver_tuple(c[2:].strip())
    if c.startswith("^"):
        req = _parse_semver_tuple(c[1:].strip())
        return v_tup[0] == req[0] and v_tup >= req
    return v_tup == _parse_semver_tuple(c)


class PublisherStatus(StrEnum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"
    REVOKED = "REVOKED"


class PublisherRecord(BaseModel):
    publisher_id: str
    status: PublisherStatus = PublisherStatus.ACTIVE
    allowed_repos: FrozenSet[str] = Field(default_factory=frozenset)


class SigningKeyRecord(BaseModel):
    key_id: str
    publisher_id: str
    valid_from: datetime
    expires_at: Optional[datetime] = None
    revoked: bool = False

    def is_valid_at(self, ref: Optional[datetime] = None) -> Tuple[bool, Optional[str]]:
        if self.revoked:
            return False, f"Signing key '{self.key_id}' is REVOKED."
        now = ref or datetime.now(timezone.utc)
        vf = self.valid_from if self.valid_from.tzinfo else self.valid_from.replace(tzinfo=timezone.utc)
        if now < vf:
            return False, f"Signing key '{self.key_id}' is not valid yet."
        if self.expires_at is not None:
            exp = self.expires_at if self.expires_at.tzinfo else self.expires_at.replace(tzinfo=timezone.utc)
            if now >= exp:
                return False, f"Signing key '{self.key_id}' is EXPIRED."
        return True, None


class IntegrityState(StrEnum):
    VERIFIED = "VERIFIED"
    MISMATCH = "MISMATCH"
    INCOMPLETE = "INCOMPLETE"
    UNSUPPORTED = "UNSUPPORTED"
    INDETERMINATE = "INDETERMINATE"


class SourceVerificationStatus(StrEnum):
    VERIFIED = "VERIFIED"
    MISMATCH = "MISMATCH"
    INDETERMINATE = "INDETERMINATE"


class SourceVerificationPort(Protocol):
    def verify_source(
        self, *, source_repo: str, source_revision: str, expected_digest: Optional[str]
    ) -> SourceVerificationStatus: ...


class EvidenceResolverPort(Protocol):
    def resolve_evidence(
        self, *, skill_id: str, skill_version: str, artifact_digest: str
    ) -> List[EvidenceRecord]: ...


def normalize_repo_url(url: str) -> str:
    """Normalizes repository URLs to resist trailing-slash, .git, and casing manipulation."""
    cleaned = url.strip().rstrip("/")
    if cleaned.endswith(".git"):
        cleaned = cleaned[:-4]
    return cleaned.lower()


class EnvironmentProfile(BaseModel):
    """Canonical environment compatibility profile (TR-COMP-001)."""

    os_name: str = Field(default_factory=lambda: platform.system().lower())
    arch: str = Field(default_factory=lambda: platform.machine().lower())
    python_version: str = Field(
        default_factory=lambda: f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    )
    uniskill_api: str = CURRENT_UNISKILL_API_VERSION
    supported_schemas: FrozenSet[str] = Field(default_factory=lambda: frozenset({"1.0.0"}))
    uniexec_profile: str = "bwrap-default"
    max_memory_mb: int = 1024
    max_cpu_seconds: int = 60
    allow_network: bool = False

    def profile_digest(self) -> str:
        canonical = json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class TrustPolicy(BaseModel):
    """Explicit deterministic, versioned trust policy for WS-06."""

    policy_version: str = "1.0.0"
    trusted_publishers: FrozenSet[str] = Field(default_factory=frozenset)
    trusted_repos: FrozenSet[str] = Field(default_factory=frozenset)
    allowed_permissions: FrozenSet[str] = Field(default_factory=frozenset)
    required_trust_tier: TrustTier = TrustTier.T4_GOVERNANCE_VERIFIED
    current_api_version: str = CURRENT_UNISKILL_API_VERSION
    publisher_registry: Dict[str, PublisherRecord] = Field(default_factory=dict)
    signing_keys: Dict[str, SigningKeyRecord] = Field(default_factory=dict)
    environment_profile: EnvironmentProfile = Field(default_factory=EnvironmentProfile)

    def policy_digest(self) -> str:
        canonical = json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class TrustInvalidationEvent(BaseModel):
    event_id: str
    skill_id: str
    version: str
    trigger: str
    reason: str
    triggered_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class TrustAssessmentReport(BaseModel):
    """Explainable, reproducible trust assessment output (WS-06.7)."""

    assessment_id: str
    skill_id: str
    version: str
    trusted: bool
    admission_eligible: bool
    trust_tier: TrustTier
    confidence_score: float
    lifecycle_state: SkillLifecycleState
    integrity_state: IntegrityState
    provenance_valid: bool
    integrity_valid: bool
    dependencies_valid: bool
    compatibility_valid: bool
    provenance_changed: bool = False
    policy_version: str
    engine_version: str = TRUST_ENGINE_VERSION
    environment_digest: str
    input_snapshot_hash: str
    blocker_codes: List[str] = Field(default_factory=list)
    warning_codes: List[str] = Field(default_factory=list)
    passed_checks: List[str] = Field(default_factory=list)
    failed_checks: List[str] = Field(default_factory=list)
    reasons: List[str] = Field(default_factory=list)
    evidence_ids: List[str] = Field(default_factory=list)
    assessed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def to_trace_dict(self) -> Dict[str, object]:
        return self.model_dump(mode="json")

    def explain(self) -> str:
        status = "ELIGIBLE" if self.admission_eligible else "NOT ELIGIBLE"
        lines = [
            f"Skill: {self.skill_id}@{self.version} | Admission: {status} | Tier: {self.trust_tier.value}",
            f"Integrity: {self.integrity_state.value} | Provenance: {self.provenance_valid} | Deps: {self.dependencies_valid} | Compat: {self.compatibility_valid}",
            f"Policy: v{self.policy_version} | Snapshot: {self.input_snapshot_hash[:12]}",
        ]
        if self.blocker_codes:
            lines.append(f"Blockers: {', '.join(self.blocker_codes)}")
        if self.reasons:
            lines.append("Reasons: " + "; ".join(self.reasons))
        return "\n".join(lines)

    def diff(self, previous: "TrustAssessmentReport") -> Dict[str, object]:
        return {
            "trusted_changed": self.trusted != previous.trusted,
            "tier_before": previous.trust_tier.value,
            "tier_after": self.trust_tier.value,
            "new_blockers": sorted(set(self.blocker_codes) - set(previous.blocker_codes)),
            "resolved_blockers": sorted(set(previous.blocker_codes) - set(self.blocker_codes)),
            "snapshot_changed": self.input_snapshot_hash != previous.input_snapshot_hash,
        }
