"""WS-06: Deterministic Skill Trust Assessment Engine.

Evaluates provenance, artifact integrity, compatibility, and evidence gates
separately from raw confidence scores. Never grants blind trust.
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Dict, FrozenSet, List, Optional, Set, Tuple

from pydantic import BaseModel, Field

from uniskill.contracts.evidence import EvidenceRecord, TrustTier, evaluate_trust_tier
from uniskill.contracts.lifecycle import SkillLifecycleState
from uniskill.contracts.manifest import (
    SkillManifest,
    compute_artifact_digest,
    verify_manifest_and_artifact,
)

CURRENT_UNISKILL_API_VERSION = "2026.1.0"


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


class TrustPolicy(BaseModel):
    """Explicit deterministic trust policy for WS-06."""

    trusted_publishers: FrozenSet[str] = Field(default_factory=frozenset)
    trusted_repos: FrozenSet[str] = Field(default_factory=frozenset)
    allowed_permissions: FrozenSet[str] = Field(default_factory=frozenset)
    required_trust_tier: TrustTier = TrustTier.T4_GOVERNANCE_VERIFIED
    current_api_version: str = CURRENT_UNISKILL_API_VERSION


class TrustAssessmentReport(BaseModel):
    """Explainable, reproducible trust assessment output."""

    skill_id: str
    version: str
    trusted: bool
    trust_tier: TrustTier
    confidence_score: float
    lifecycle_state: SkillLifecycleState
    provenance_valid: bool
    integrity_valid: bool
    compatibility_valid: bool
    provenance_changed: bool = False
    passed_checks: List[str] = Field(default_factory=list)
    failed_checks: List[str] = Field(default_factory=list)
    reasons: List[str] = Field(default_factory=list)
    assessed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def to_trace_dict(self) -> Dict[str, object]:
        return self.model_dump(mode="json")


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
    signature_verifier: Optional[Callable[[SkillManifest, str], bool]] = None,
    now: Optional[datetime] = None,
) -> TrustAssessmentReport:
    """Performs deterministic, explainable trust assessment for a skill version."""
    passed: List[str] = []
    failed: List[str] = []
    reasons: List[str] = []

    # 0. Lifecycle revocation gate
    if lifecycle_state == SkillLifecycleState.REVOKED:
        failed.append("lifecycle.not_revoked")
        reasons.append("Skill version is REVOKED and cannot be trusted.")

    # 1. Provenance verification
    provenance_valid = True
    if policy.trusted_publishers and manifest.provenance.publisher_id not in policy.trusted_publishers:
        provenance_valid = False
        failed.append("provenance.publisher_trusted")
        reasons.append(f"Untrusted publisher '{manifest.provenance.publisher_id}'.")
    else:
        passed.append("provenance.publisher_trusted")

    if policy.trusted_repos and manifest.provenance.source_repo not in policy.trusted_repos:
        provenance_valid = False
        failed.append("provenance.repo_trusted")
        reasons.append(f"Untrusted source_repo '{manifest.provenance.source_repo}'.")
    else:
        passed.append("provenance.repo_trusted")

    provenance_changed = False
    if previous_manifest is not None:
        if (
            previous_manifest.provenance.publisher_id != manifest.provenance.publisher_id
            or previous_manifest.provenance.source_repo != manifest.provenance.source_repo
        ):
            provenance_changed = True
            reasons.append("Provenance publisher/source_repo changed between versions.")

    # 2. Integrity verification (artifact digest + undeclared files + signature)
    integrity_res = verify_manifest_and_artifact(
        manifest,
        skill_dir,
        expected_artifact_digest,
        signature_verifier=signature_verifier,
    )
    integrity_valid = integrity_res.valid
    if integrity_res.valid:
        passed.append("integrity.artifact_and_signature")
    else:
        failed.append("integrity.artifact_and_signature")
        reasons.extend(integrity_res.errors)
        if any("signature" in e.lower() for e in integrity_res.errors):
            provenance_valid = False

    if declared_files is not None:
        try:
            art = compute_artifact_digest(skill_dir)
            actual_files = set(art.file_digests.keys())
            undeclared = sorted(actual_files - declared_files)
            missing = sorted(declared_files - actual_files)
            if undeclared:
                integrity_valid = False
                failed.append("integrity.no_undeclared_files")
                reasons.append(f"Undeclared files in artifact: {undeclared}")
            elif missing:
                integrity_valid = False
                failed.append("integrity.no_missing_files")
                reasons.append(f"Missing declared files in artifact: {missing}")
            else:
                passed.append("integrity.file_manifest_match")
        except Exception as exc:
            integrity_valid = False
            failed.append("integrity.file_manifest_match")
            reasons.append(f"Artifact inspection failed: {exc}")

    # 3. Compatibility assurance (API, Python runtime, dependencies, permissions)
    compat_valid = True
    try:
        if _parse_semver_tuple(policy.current_api_version) < _parse_semver_tuple(manifest.min_uniskill_api):
            compat_valid = False
            failed.append("compatibility.uniskill_api")
            reasons.append(
                f"Requires UniSkill API >= {manifest.min_uniskill_api}, current is {policy.current_api_version}."
            )
        else:
            passed.append("compatibility.uniskill_api")
    except Exception as exc:
        compat_valid = False
        failed.append("compatibility.uniskill_api")
        reasons.append(f"API compatibility check error: {exc}")

    req_py = manifest.runtime_requirements.get("python")
    if isinstance(req_py, str) and req_py.strip():
        cur_py = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        if not _satisfies_version_constraint(cur_py, req_py):
            compat_valid = False
            failed.append("compatibility.python_runtime")
            reasons.append(f"Python {cur_py} does not satisfy '{req_py}'.")
        else:
            passed.append("compatibility.python_runtime")

    if manifest.dependencies:
        dep_map = available_dependency_versions or {}
        dep_ok = True
        for dep in manifest.dependencies:
            ver = dep_map.get(dep.skill_id)
            if not ver or not _satisfies_version_constraint(ver, dep.version_constraint):
                dep_ok = False
                reasons.append(
                    f"Dependency '{dep.skill_id}' ({dep.version_constraint}) unsatisfied (found={ver})."
                )
        if dep_ok:
            passed.append("compatibility.dependencies")
        else:
            compat_valid = False
            failed.append("compatibility.dependencies")

    disallowed_perms = sorted(set(manifest.required_permissions) - set(policy.allowed_permissions))
    if disallowed_perms:
        compat_valid = False
        failed.append("compatibility.permissions")
        reasons.append(f"Unauthorized permissions requested: {disallowed_perms}")
    else:
        passed.append("compatibility.permissions")

    # 4. Evidence-backed TrustTier (strictly independent of raw confidence percentage)
    trust_tier = evaluate_trust_tier(
        evidence_records,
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
        reasons.append(
            f"TrustTier {trust_tier.value} is below required {policy.required_trust_tier.value}."
        )

    total_checks = len(passed) + len(failed)
    confidence_score = round((len(passed) / total_checks) * 100.0, 2) if total_checks else 0.0

    trusted = (
        lifecycle_state != SkillLifecycleState.REVOKED
        and provenance_valid
        and integrity_valid
        and compat_valid
        and tier_ok
    )

    return TrustAssessmentReport(
        skill_id=manifest.skill_id,
        version=manifest.version,
        trusted=trusted,
        trust_tier=trust_tier,
        confidence_score=confidence_score,
        lifecycle_state=lifecycle_state,
        provenance_valid=provenance_valid,
        integrity_valid=integrity_valid,
        compatibility_valid=compat_valid,
        provenance_changed=provenance_changed,
        passed_checks=passed,
        failed_checks=failed,
        reasons=reasons,
    )
