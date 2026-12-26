"""WS-06: Dimension Verification Checks for Skill Trust Assessment."""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional, Set, Tuple

from uniskill.contracts.manifest import (
    SkillManifest,
    compute_artifact_digest,
    verify_manifest_and_artifact,
)
from uniskill.trust_models import (
    IntegrityState,
    PublisherStatus,
    SourceVerificationPort,
    SourceVerificationStatus,
    TrustAssessmentReport,
    TrustPolicy,
    _parse_semver_tuple,
    _satisfies_version_constraint,
    normalize_repo_url,
)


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


def check_provenance_assurance(
    *,
    manifest: SkillManifest,
    policy: TrustPolicy,
    previous_manifest: Optional[SkillManifest],
    signing_key_id: Optional[str],
    source_verifier: Optional[SourceVerificationPort],
    now: Optional[datetime],
    passed: List[str],
    failed: List[str],
    blockers: List[str],
    warnings: List[str],
    reasons: List[str],
) -> Tuple[bool, bool]:
    """Evaluates Provenance Assurance (TR-PROV-001..004)."""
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

    return provenance_valid, provenance_changed


def check_integrity_assurance(
    *,
    manifest: SkillManifest,
    skill_dir: Path,
    expected_artifact_digest: str,
    declared_files: Optional[Set[str]],
    signature_verifier: Optional[Callable[[SkillManifest, str], bool]],
    passed: List[str],
    failed: List[str],
    blockers: List[str],
    reasons: List[str],
) -> Tuple[bool, IntegrityState, bool]:
    """Evaluates Artifact Integrity Assurance (TR-INT-001..004)."""
    integrity_state = IntegrityState.VERIFIED
    integrity_valid = True
    signature_invalid = False
    fs_ok, fs_err = _scan_filesystem_security(skill_dir)
    if not fs_ok:
        integrity_valid = False
        integrity_state = IntegrityState.UNSUPPORTED
        failed.append("integrity.filesystem_security")
        blockers.append("TR_BLK_FILESYSTEM_ESCAPE")
        reasons.append(fs_err or "Filesystem security check failed.")
        return integrity_valid, integrity_state, signature_invalid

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
            signature_invalid = True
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

    return integrity_valid, integrity_state, signature_invalid


def check_dependency_assurance(
    *,
    manifest: SkillManifest,
    available_dependency_versions: Optional[Dict[str, str]],
    dependency_trust_reports: Optional[Dict[str, TrustAssessmentReport]],
    passed: List[str],
    failed: List[str],
    blockers: List[str],
    reasons: List[str],
) -> bool:
    """Evaluates Dependency Assurance (TR-DEP-001..004)."""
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
    return deps_valid


def check_compatibility_assurance(
    *,
    manifest: SkillManifest,
    policy: TrustPolicy,
    passed: List[str],
    failed: List[str],
    blockers: List[str],
    reasons: List[str],
) -> bool:
    """Evaluates Compatibility Assurance (TR-COMP-001..004)."""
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

    return compat_valid
