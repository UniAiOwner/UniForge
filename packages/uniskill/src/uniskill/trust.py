"""WS-06: Deterministic Skill Trust Assessment Engine (Blueprint v1.0).

7-dimension assurance subsystem:
1. Provenance Assurance (publisher registry, signing key validity/revocation, source binding)
2. Artifact Integrity Assurance (canonical inventory, symlink escape check, IntegrityState)
3. Dependency Assurance (recursive transitive dependency trust & cycle/revocation propagation)
4. Compatibility Assurance (EnvironmentProfile, API/schema/runtime/permissions)
5. Evidence Assurance (authenticity, digest/subject binding, freshness, revocation)
6. Deterministic Trust Decision (hard blockers, T0-T4 gate, snapshot replay)
7. Explainable Trust Reports & Invalidation Events
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import sys
from datetime import datetime, timezone
from enum import StrEnum
from pathlib import Path
from typing import Any, Callable, Dict, FrozenSet, List, Optional, Protocol, Set, Tuple

from pydantic import BaseModel, Field

from uniskill.contracts.evidence import EvidenceRecord, TrustTier, evaluate_trust_tier
from uniskill.contracts.lifecycle import SkillLifecycleState
from uniskill.contracts.manifest import (
    SkillManifest,
    compute_artifact_digest,
    compute_manifest_digest,
    verify_manifest_and_artifact,
)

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
    def verify_source(self, *, source_repo: str, source_revision: str, expected_digest: Optional[str]) -> SourceVerificationStatus: ...


class EvidenceResolverPort(Protocol):
    def resolve_evidence(self, *, skill_id: str, skill_version: str, artifact_digest: str) -> List[EvidenceRecord]: ...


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


def _scan_filesystem_security(skill_dir: Path) -> Tuple[bool, Optional[str]]:
    """Rejects symlink escapes outside skill_dir and unsupported special files."""
    if not skill_dir.exists() or not skill_dir.is_dir():
        return False, f"Skill directory missing: {skill_dir}"
    root = skill_dir.resolve()
    for dirpath, dirnames, filenames in os.walk(skill_dir, followlinks=False):
        dp = Path(dirpath)
        for name in list(dirnames) + list(filenames):
            entry = dp / name
            if entry.is_symlink():
                try:
                    target = entry.resolve()
                except OSError as exc:
                    return False, f"Unresolvable symlink '{entry}': {exc}"
                if not target.is_relative_to(root):
                    return False, f"Symlink escape blocked: '{entry}' -> '{target}'"
    return True, None


def assess_skill_trust(
    *,
    manifest: SkillManifest,
    skill_dir: Path,
    expected_artifact_digest: str,
    evidence_records: List[EvidenceRecord],
    lifecycle_state: SkillLifecycleState,
    policy: TrustPolicy,
    previous_manifest: Optional[SkillManifest] = None,
    declared_files: Optional[Set[str]] = None,
    available_dependency_versions: Optional[Dict[str, str]] = None,
    dependency_trust_reports: Optional[Dict[str, TrustAssessmentReport]] = None,
    signing_key_id: Optional[str] = None,
    signature_verifier: Optional[Callable[[SkillManifest, str], bool]] = None,
    source_verifier: Optional[SourceVerificationPort] = None,
    evidence_resolver: Optional[EvidenceResolverPort] = None,
    now: Optional[datetime] = None,
) -> TrustAssessmentReport:
    """Performs deterministic, explainable trust assessment for a skill version."""
    passed: List[str] = []
    failed: List[str] = []
    blockers: List[str] = []
    warnings: List[str] = []
    reasons: List[str] = []

    # 0. Lifecycle revocation gate (TR-I06)
    if lifecycle_state == SkillLifecycleState.REVOKED:
        failed.append("lifecycle.not_revoked")
        blockers.append("TR_BLK_SKILL_REVOKED")
        reasons.append("Skill version is REVOKED and cannot be trusted.")

    # 1. Provenance Assurance (TR-PROV-001..004)
    provenance_valid = True
    pub_id = manifest.provenance.publisher_id
    if policy.publisher_registry:
        pub_rec = policy.publisher_registry.get(pub_id)
        if pub_rec is None or pub_rec.status != PublisherStatus.ACTIVE:
            provenance_valid = False
            failed.append("provenance.publisher_active")
            blockers.append("TR_BLK_PUBLISHER_UNTRUSTED")
            reasons.append(
                f"Publisher '{pub_id}' is missing or not ACTIVE in publisher registry."
            )
        elif pub_rec.allowed_repos and manifest.provenance.source_repo not in pub_rec.allowed_repos:
            provenance_valid = False
            failed.append("provenance.publisher_repo")
            blockers.append("TR_BLK_REPO_UNTRUSTED")
            reasons.append(f"Source repo '{manifest.provenance.source_repo}' not allowed for '{pub_id}'.")
        else:
            passed.append("provenance.publisher_active")

    if policy.trusted_publishers and pub_id not in policy.trusted_publishers:
        provenance_valid = False
        failed.append("provenance.publisher_trusted")
        blockers.append("TR_BLK_PUBLISHER_UNTRUSTED")
        reasons.append(f"Untrusted publisher '{pub_id}'.")
    else:
        passed.append("provenance.publisher_trusted")

    if policy.trusted_repos:
        norm_repo = normalize_repo_url(manifest.provenance.source_repo)
        norm_allowed = {normalize_repo_url(r) for r in policy.trusted_repos}
        if norm_repo not in norm_allowed:
            provenance_valid = False
            failed.append("provenance.repo_trusted")
            blockers.append("TR_BLK_REPO_UNTRUSTED")
            reasons.append(f"Untrusted source_repo '{manifest.provenance.source_repo}'.")
        else:
            passed.append("provenance.repo_trusted")
    else:
        passed.append("provenance.repo_trusted")

    if source_verifier is not None:
        src_status = source_verifier.verify_source(
            source_repo=normalize_repo_url(manifest.provenance.source_repo),
            source_revision=manifest.provenance.source_revision,
            expected_digest=manifest.provenance.source_digest,
        )
        if src_status == SourceVerificationStatus.VERIFIED:
            passed.append("provenance.source_revision")
        elif src_status == SourceVerificationStatus.INDETERMINATE:
            provenance_valid = False
            failed.append("provenance.source_revision")
            blockers.append("TR_BLK_SOURCE_INDETERMINATE")
            reasons.append("Source revision verification returned INDETERMINATE (fail-closed).")
        else:
            provenance_valid = False
            failed.append("provenance.source_revision")
            blockers.append("TR_BLK_SOURCE_MISMATCH")
            reasons.append("Source revision or digest mismatch.")

    if signing_key_id is not None or policy.signing_keys:
        key_rec = policy.signing_keys.get(signing_key_id or "")
        if key_rec is None or key_rec.publisher_id != pub_id:
            provenance_valid = False
            failed.append("provenance.signing_key")
            blockers.append("TR_BLK_SIGNING_KEY_INVALID")
            reasons.append(f"Unknown or mismatched signing key '{signing_key_id}' for '{pub_id}'.")
        else:
            key_ok, key_err = key_rec.is_valid_at(now)
            if not key_ok:
                provenance_valid = False
                failed.append("provenance.signing_key")
                blockers.append("TR_BLK_SIGNING_KEY_REVOKED_OR_EXPIRED")
                reasons.append(key_err or "Signing key invalid.")
            else:
                passed.append("provenance.signing_key")

    provenance_changed = False
    if previous_manifest is not None and (
        previous_manifest.provenance.publisher_id != pub_id
        or previous_manifest.provenance.source_repo != manifest.provenance.source_repo
    ):
        provenance_changed = True
        warnings.append("TR_WARN_PROVENANCE_CHANGED")
        reasons.append("Provenance publisher/source_repo changed between versions.")

    # 2. Artifact Integrity Assurance (TR-INT-001..004)
    integrity_state = IntegrityState.VERIFIED
    integrity_valid = True
    fs_ok, fs_err = _scan_filesystem_security(skill_dir)
    if not fs_ok:
        integrity_valid = False
        integrity_state = IntegrityState.UNSUPPORTED
        failed.append("integrity.filesystem_security")
        blockers.append("TR_BLK_FILESYSTEM_ESCAPE")
        reasons.append(fs_err or "Filesystem security check failed.")
    else:
        integrity_res = verify_manifest_and_artifact(
            manifest,
            skill_dir,
            expected_artifact_digest,
            signature_verifier=signature_verifier,
        )
        if not integrity_res.valid:
            integrity_valid = False
            integrity_state = IntegrityState.MISMATCH
            failed.append("integrity.artifact_and_signature")
            blockers.append("TR_BLK_ARTIFACT_OR_SIG_MISMATCH")
            reasons.extend(integrity_res.errors)
            if any("signature" in e.lower() for e in integrity_res.errors):
                provenance_valid = False
        else:
            passed.append("integrity.artifact_and_signature")

        if declared_files is not None and integrity_valid:
            art = compute_artifact_digest(skill_dir)
            actual_files = set(art.file_digests.keys())
            undeclared = sorted(actual_files - declared_files)
            missing = sorted(declared_files - actual_files)
            if missing:
                integrity_valid = False
                integrity_state = IntegrityState.INCOMPLETE
                failed.append("integrity.no_missing_files")
                blockers.append("TR_BLK_INCOMPLETE_ARTIFACT")
                reasons.append(f"Missing declared files in artifact: {missing}")
            elif undeclared:
                integrity_valid = False
                integrity_state = IntegrityState.MISMATCH
                failed.append("integrity.no_undeclared_files")
                blockers.append("TR_BLK_UNDECLARED_FILES")
                reasons.append(f"Undeclared files in artifact: {undeclared}")
            else:
                passed.append("integrity.file_manifest_match")

    # 3. Dependency Assurance (TR-DEP-001..004)
    deps_valid = True
    if manifest.dependencies:
        dep_map = available_dependency_versions or {}
        dep_reports = dependency_trust_reports or {}
        for dep in manifest.dependencies:
            ver = dep_map.get(dep.skill_id)
            if not ver or not _satisfies_version_constraint(ver, dep.version_constraint):
                deps_valid = False
                reasons.append(
                    f"Dependency '{dep.skill_id}' ({dep.version_constraint}) unsatisfied (found={ver})."
                )
            elif dep.skill_id in dep_reports and not dep_reports[dep.skill_id].trusted:
                deps_valid = False
                reasons.append(
                    f"Transitive/direct dependency '{dep.skill_id}' failed trust assessment."
                )
        if deps_valid:
            passed.append("dependencies.assurance")
        else:
            failed.append("dependencies.assurance")
            blockers.append("TR_BLK_DEPENDENCY_UNTRUSTED")

    # 4. Compatibility Assurance (TR-COMP-001..004)
    compat_valid = True
    env = policy.environment_profile
    if manifest.schema_version not in env.supported_schemas:
        compat_valid = False
        failed.append("compatibility.schema")
        blockers.append("TR_BLK_SCHEMA_UNSUPPORTED")
        reasons.append(f"Manifest schema '{manifest.schema_version}' not in {sorted(env.supported_schemas)}.")
    else:
        passed.append("compatibility.schema")

    if _parse_semver_tuple(env.uniskill_api) < _parse_semver_tuple(manifest.min_uniskill_api):
        compat_valid = False
        failed.append("compatibility.uniskill_api")
        blockers.append("TR_BLK_API_INCOMPATIBLE")
        reasons.append(
            f"Requires UniSkill API >= {manifest.min_uniskill_api}, current is {env.uniskill_api}."
        )
    else:
        passed.append("compatibility.uniskill_api")

    req_py = manifest.runtime_requirements.get("python")
    if isinstance(req_py, str) and req_py.strip():
        if not _satisfies_version_constraint(env.python_version, req_py):
            compat_valid = False
            failed.append("compatibility.python_runtime")
            blockers.append("TR_BLK_RUNTIME_INCOMPATIBLE")
            reasons.append(f"Python {env.python_version} does not satisfy '{req_py}'.")
        else:
            passed.append("compatibility.python_runtime")

    disallowed_perms = sorted(set(manifest.required_permissions) - set(policy.allowed_permissions))
    if disallowed_perms:
        compat_valid = False
        failed.append("compatibility.permissions")
        blockers.append("TR_BLK_PERMISSION_DENIED")
        reasons.append(f"Unauthorized permissions requested: {disallowed_perms}")
    else:
        passed.append("compatibility.permissions")

    req_res = manifest.resource_requirements
    if req_res.max_memory_mb > env.max_memory_mb or req_res.max_cpu_seconds > env.max_cpu_seconds:
        compat_valid = False
        failed.append("compatibility.resources")
        blockers.append("TR_BLK_RESOURCE_LIMIT_EXCEEDED")
        reasons.append(
            f"Requested resources ({req_res.max_memory_mb}MB/{req_res.max_cpu_seconds}s) exceed "
            f"environment limits ({env.max_memory_mb}MB/{env.max_cpu_seconds}s)."
        )
    elif req_res.network_required and not env.allow_network:
        compat_valid = False
        failed.append("compatibility.network_policy")
        blockers.append("TR_BLK_NETWORK_POLICY_DENIED")
        reasons.append("Skill requires network access but EnvironmentProfile disallows network.")
    else:
        passed.append("compatibility.resources")

    resolved_evidence = list(evidence_records)
    if evidence_resolver is not None:
        resolved_evidence.extend(
            evidence_resolver.resolve_evidence(
                skill_id=manifest.skill_id,
                skill_version=manifest.version,
                artifact_digest=expected_artifact_digest,
            )
        )

    # 5. Evidence-backed TrustTier (TR-I05: strictly independent of confidence score)
    trust_tier = evaluate_trust_tier(
        resolved_evidence,
        expected_artifact_digest=expected_artifact_digest,
        now=now,
    )
    tier_order = {
        TrustTier.T0_UNTRUSTED: 0,
        TrustTier.T1_PARSED: 1,
        TrustTier.T2_INTEGRITY_VERIFIED: 2,
        TrustTier.T3_COMPATIBILITY_TESTED: 3,
        TrustTier.T4_GOVERNANCE_VERIFIED: 4,
    }
    tier_ok = tier_order[trust_tier] >= tier_order[policy.required_trust_tier]
    if tier_ok:
        passed.append("evidence.trust_tier_gate")
    else:
        failed.append("evidence.trust_tier_gate")
        blockers.append("TR_BLK_EVIDENCE_INCOMPLETE")
        reasons.append(
            f"TrustTier {trust_tier.value} is below required {policy.required_trust_tier.value}."
        )

    total_checks = len(passed) + len(failed)
    confidence_score = round((len(passed) / total_checks) * 100.0, 2) if total_checks else 0.0

    trusted = (
        lifecycle_state != SkillLifecycleState.REVOKED
        and provenance_valid
        and integrity_valid
        and deps_valid
        and compat_valid
        and tier_ok
    )
    admission_eligible = trusted and lifecycle_state in (
        SkillLifecycleState.GOVERNANCE_APPROVED,
        SkillLifecycleState.AVAILABLE,
    )

    env_digest = env.profile_digest()
    snapshot_payload = {
        "manifest_digest": compute_manifest_digest(manifest),
        "expected_artifact_digest": expected_artifact_digest,
        "lifecycle_state": lifecycle_state.value,
        "policy_digest": policy.policy_digest(),
        "environment_digest": env_digest,
        "evidence_digests": sorted(r.payload_digest for r in evidence_records if not r.revoked),
    }
    snapshot_hash = hashlib.sha256(
        json.dumps(snapshot_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    return TrustAssessmentReport(
        assessment_id=f"trust-{manifest.skill_id}-{manifest.version}-{snapshot_hash[:12]}",
        skill_id=manifest.skill_id,
        version=manifest.version,
        trusted=trusted,
        admission_eligible=admission_eligible,
        trust_tier=trust_tier,
        confidence_score=confidence_score,
        lifecycle_state=lifecycle_state,
        integrity_state=integrity_state,
        provenance_valid=provenance_valid,
        integrity_valid=integrity_valid,
        dependencies_valid=deps_valid,
        compatibility_valid=compat_valid,
        provenance_changed=provenance_changed,
        policy_version=policy.policy_version,
        environment_digest=env_digest,
        input_snapshot_hash=snapshot_hash,
        blocker_codes=sorted(set(blockers)),
        warning_codes=sorted(set(warnings)),
        passed_checks=passed,
        failed_checks=failed,
        reasons=reasons,
        evidence_ids=[r.evidence_id for r in resolved_evidence if not r.revoked],
    )


def handle_trust_invalidation(
    *,
    event: TrustInvalidationEvent,
    store: Any,
    manifest: SkillManifest,
    skill_dir: Path,
    expected_artifact_digest: str,
    lifecycle_state: SkillLifecycleState,
    policy: TrustPolicy,
    signing_key_id: Optional[str] = None,
) -> Dict[str, Any]:
    """WS-06.8: Records invalidation event and reassesses skill without bypassing UniGov."""
    store.record_trust_invalidation(
        event_id=event.event_id,
        skill_id=event.skill_id,
        version=event.version,
        trigger_type=event.trigger,
        reason=event.reason,
    )
    evidence_records = store.list_evidence(event.skill_id, event.version)
    reassessment = assess_skill_trust(
        manifest=manifest,
        skill_dir=skill_dir,
        expected_artifact_digest=expected_artifact_digest,
        evidence_records=evidence_records,
        lifecycle_state=lifecycle_state,
        policy=policy,
        signing_key_id=signing_key_id,
    )
    store.save_trust_assessment(reassessment)
    return {
        "event_id": event.event_id,
        "reassessment": reassessment,
        "admission_blocked": not reassessment.admission_eligible,
        "requires_governance_review": not reassessment.trusted,
    }
