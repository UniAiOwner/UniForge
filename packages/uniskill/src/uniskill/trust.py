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
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set

from uniskill.contracts.evidence import EvidenceRecord, TrustTier, evaluate_trust_tier
from uniskill.contracts.lifecycle import SkillLifecycleState
from uniskill.contracts.manifest import SkillManifest, compute_manifest_digest
from uniskill.trust_checks import (
    _scan_filesystem_security,
    check_compatibility_assurance,
    check_dependency_assurance,
    check_integrity_assurance,
    check_provenance_assurance,
)
from uniskill.trust_models import (
    CURRENT_UNISKILL_API_VERSION,
    TRUST_ENGINE_VERSION,
    EnvironmentProfile,
    EvidenceResolverPort,
    IntegrityState,
    PublisherRecord,
    PublisherStatus,
    SigningKeyRecord,
    SourceVerificationPort,
    SourceVerificationStatus,
    TrustAssessmentReport,
    TrustInvalidationEvent,
    TrustPolicy,
    _parse_semver_tuple,
    _satisfies_version_constraint,
    normalize_repo_url,
)

__all__ = [
    "CURRENT_UNISKILL_API_VERSION",
    "TRUST_ENGINE_VERSION",
    "EnvironmentProfile",
    "EvidenceResolverPort",
    "IntegrityState",
    "PublisherRecord",
    "PublisherStatus",
    "SigningKeyRecord",
    "SourceVerificationPort",
    "SourceVerificationStatus",
    "TrustAssessmentReport",
    "TrustInvalidationEvent",
    "TrustPolicy",
    "_parse_semver_tuple",
    "_satisfies_version_constraint",
    "_scan_filesystem_security",
    "assess_skill_trust",
    "handle_trust_invalidation",
    "normalize_repo_url",
]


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
    provenance_valid, provenance_changed = check_provenance_assurance(
        manifest=manifest,
        policy=policy,
        previous_manifest=previous_manifest,
        signing_key_id=signing_key_id,
        source_verifier=source_verifier,
        now=now,
        passed=passed,
        failed=failed,
        blockers=blockers,
        warnings=warnings,
        reasons=reasons,
    )

    # 2. Artifact Integrity Assurance (TR-INT-001..004)
    integrity_valid, integrity_state, signature_invalid = check_integrity_assurance(
        manifest=manifest,
        skill_dir=skill_dir,
        expected_artifact_digest=expected_artifact_digest,
        declared_files=declared_files,
        signature_verifier=signature_verifier,
        passed=passed,
        failed=failed,
        blockers=blockers,
        reasons=reasons,
    )
    if signature_invalid:
        provenance_valid = False

    # 3. Dependency Assurance (TR-DEP-001..004)
    deps_valid = check_dependency_assurance(
        manifest=manifest,
        available_dependency_versions=available_dependency_versions,
        dependency_trust_reports=dependency_trust_reports,
        passed=passed,
        failed=failed,
        blockers=blockers,
        reasons=reasons,
    )

    # 4. Compatibility Assurance (TR-COMP-001..004)
    compat_valid = check_compatibility_assurance(
        manifest=manifest,
        policy=policy,
        passed=passed,
        failed=failed,
        blockers=blockers,
        reasons=reasons,
    )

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

    env_digest = policy.environment_profile.profile_digest()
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
