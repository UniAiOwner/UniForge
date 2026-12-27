"""Triple-Environment Bit-Parity Synchronizer.

Enforces 100% SHA-256 bit-parity across:
1. ~/.gemini/config/skills/
2. ~/.gemini/antigravity/skills/
3. ~/.gemini/antigravity-ide/skills/
"""

import logging
import os
import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
from pydantic import BaseModel, Field

from uniskill.registry import compute_file_sha256, DEFAULT_DB_PATH

logger = logging.getLogger(__name__)


ENVIRONMENTS = {
    "config": Path.home() / ".gemini" / "config" / "skills",
    "antigravity": Path.home() / ".gemini" / "antigravity" / "skills",
    "antigravity_ide": Path.home() / ".gemini" / "antigravity-ide" / "skills",
}


def audit_triple_env_parity() -> Dict[str, Any]:
    """Audits SHA-256 hash parity of all skills across the 3 environments.
    Returns audit statistics and mismatch list.
    """
    config_dir = ENVIRONMENTS["config"]
    if not config_dir.exists():
        return {"error": f"Base config directory not found: {config_dir}"}

    total_base_skills = 0
    in_sync_count = 0
    mismatches = []
    missing_in_targets = []

    for item in sorted(config_dir.iterdir()):
        if not item.is_dir():
            continue
        skill_file = item / "SKILL.md"
        if not skill_file.exists():
            continue

        skill_name = item.name
        total_base_skills += 1
        base_hash = compute_file_sha256(skill_file)

        is_parity_ok = True
        for env_name in ["antigravity", "antigravity_ide"]:
            target_env_dir = ENVIRONMENTS[env_name]
            target_skill_file = target_env_dir / skill_name / "SKILL.md"

            if not target_skill_file.exists():
                is_parity_ok = False
                missing_in_targets.append({
                    "skill": skill_name,
                    "target_env": env_name,
                    "issue": "MISSING_TARGET_SKILL",
                })
            else:
                target_hash = compute_file_sha256(target_skill_file)
                if target_hash != base_hash:
                    is_parity_ok = False
                    mismatches.append({
                        "skill": skill_name,
                        "target_env": env_name,
                        "base_hash": base_hash[:8],
                        "target_hash": target_hash[:8],
                        "issue": "HASH_MISMATCH",
                    })

        if is_parity_ok:
            in_sync_count += 1

    parity_percent = (in_sync_count / total_base_skills * 100.0) if total_base_skills else 100.0

    return {
        "total_skills": total_base_skills,
        "in_sync_count": in_sync_count,
        "parity_percentage": round(parity_percent, 2),
        "mismatches": mismatches,
        "missing_in_targets": missing_in_targets,
    }


def _compute_dir_manifest(directory: Path) -> Dict[str, str]:
    """Computes relative-path -> SHA-256 manifest for all files in directory."""
    manifest: Dict[str, str] = {}
    for file_path in sorted(directory.rglob("*")):
        if file_path.is_file():
            rel = file_path.relative_to(directory).as_posix()
            manifest[rel] = compute_file_sha256(file_path)
    return manifest


def _staged_atomic_sync_dir(source_dir: Path, target_dir: Path, source_manifest: Dict[str, str]) -> None:
    """Stages source_dir into a temp dir, verifies SHA-256 manifest, and swaps atomically with rollback."""
    parent = target_dir.parent
    parent.mkdir(parents=True, exist_ok=True)
    pid = os.getpid()
    staging_dir = parent / f".tmp_sync_{target_dir.name}_{pid}"
    backup_dir = parent / f".bak_sync_{target_dir.name}_{pid}"

    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    if backup_dir.exists():
        shutil.rmtree(backup_dir)

    try:
        shutil.copytree(source_dir, staging_dir)
        staged_manifest = _compute_dir_manifest(staging_dir)
        if staged_manifest != source_manifest:
            raise ValueError("Integrity verification failed in staging directory (SHA-256 mismatch).")

        had_existing = target_dir.exists()
        if had_existing:
            os.replace(target_dir, backup_dir)

        try:
            os.replace(staging_dir, target_dir)
            active_manifest = _compute_dir_manifest(target_dir)
            if active_manifest != source_manifest:
                raise ValueError("Post-activation integrity verification failed.")
        except Exception:
            if target_dir.exists():
                shutil.rmtree(target_dir)
            if had_existing and backup_dir.exists():
                os.replace(backup_dir, target_dir)
            raise

        if backup_dir.exists():
            shutil.rmtree(backup_dir)
    finally:
        if staging_dir.exists():
            shutil.rmtree(staging_dir, ignore_errors=True)


class EnvironmentSyncRequest(BaseModel):
    skill_id: str
    canonical_version: str = "1.0.0"
    canonical_digest: Optional[str] = None
    source_env: str = "config"
    target_envs: Optional[List[str]] = None
    authorization_decision_id: str
    state_db_path: Path
    require_human_approval: bool = False
    governance_verifier: Optional[Any] = None
    request_id: str = Field(default_factory=lambda: f"sync-req-{uuid.uuid4().hex[:12]}")
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


def request_environment_sync(
    req: EnvironmentSyncRequest,
    *,
    verifier: Optional[Any] = None,
) -> Dict[str, Any]:
    """WP-3 P3-C: Governed environment sync wrapper requiring canonical digest & UniGov DB authorization."""
    from uniskill.governance_port import verify_governance_decision as verify_governance_decision_in_db
    from uniskill.promotion_engine import DurablePromotionEngine, SyncStatus

    if not req.skill_id or "/" in req.skill_id or "\\" in req.skill_id or ".." in req.skill_id or "\x00" in req.skill_id:
        return {"success": False, "status": "REJECTED", "error": "PATH_CONFINEMENT_VIOLATION: Invalid skill_id."}

    if req.source_env not in ENVIRONMENTS:
        return {"success": False, "status": "REJECTED", "error": f"UNAUTHORIZED_SOURCE_ENV: '{req.source_env}'."}

    source_root = ENVIRONMENTS[req.source_env]
    source_dir = source_root / req.skill_id
    source_skill_md = source_dir / "SKILL.md"
    if not source_skill_md.is_file():
        return {"success": False, "status": "REJECTED", "error": f"Source SKILL.md missing in {req.source_env}: {req.skill_id}"}

    actual_digest = compute_file_sha256(source_skill_md)
    if req.canonical_digest is not None and req.canonical_digest != actual_digest:
        return {
            "success": False,
            "status": "REJECTED",
            "error": f"CANONICAL_DIGEST_MISMATCH: expected={req.canonical_digest}, actual={actual_digest}",
        }

    targets = req.target_envs if req.target_envs is not None else [k for k in ENVIRONMENTS if k != req.source_env]
    invalid_targets = [t for t in targets if t not in ENVIRONMENTS or t == req.source_env]
    if invalid_targets or not targets:
        return {"success": False, "status": "REJECTED", "error": f"INVALID_TARGET_ENVS: {invalid_targets or 'empty'}"}

    if req.require_human_approval:
        return {
            "success": False,
            "status": "AUTHORIZATION_PENDING",
            "error": "AUTHORIZATION_PENDING: Human-gated sync requires authenticated human principal.",
        }

    op_id = f"skill.sync:{req.skill_id}"
    expected_scope = {
        "skill_id": req.skill_id,
        "canonical_version": req.canonical_version,
        "canonical_digest": actual_digest,
        "target_envs": sorted(targets),
    }
    gov_ok, gov_reason, _ = verify_governance_decision_in_db(
        Path(req.state_db_path),
        decision_id=req.authorization_decision_id,
        verifier=verifier or req.governance_verifier,
        operation_id=op_id,
        expected_scope=expected_scope,
        require_human_approval=False,
    )
    if not gov_ok:
        return {"success": False, "status": "REJECTED", "error": gov_reason}

    if compute_file_sha256(source_skill_md) != actual_digest:
        return {"success": False, "status": "REJECTED", "error": "TOCTOU_CANONICAL_MUTATION_DETECTED"}

    promo_engine = DurablePromotionEngine(Path(req.state_db_path), source_root)
    source_manifest = _compute_dir_manifest(source_dir)
    per_env: Dict[str, str] = {}
    errors: List[str] = []

    for env_name in targets:
        target_dir = ENVIRONMENTS[env_name] / req.skill_id
        try:
            _staged_atomic_sync_dir(source_dir, target_dir, source_manifest)
            promo_engine.record_env_sync_status(
                skill_id=req.skill_id,
                canonical_version=req.canonical_version,
                environment_name=env_name,
                target_digest=actual_digest,
                sync_status=SyncStatus.SYNCED,
            )
            per_env[env_name] = SyncStatus.SYNCED.value
        except Exception as exc:
            err_msg = f"{env_name}: {exc}"
            errors.append(err_msg)
            promo_engine.record_env_sync_status(
                skill_id=req.skill_id,
                canonical_version=req.canonical_version,
                environment_name=env_name,
                target_digest=actual_digest,
                sync_status=SyncStatus.SYNC_FAILED,
                error_summary=str(exc),
            )
            per_env[env_name] = SyncStatus.SYNC_FAILED.value

    if not errors:
        overall = SyncStatus.SYNCED.value
    elif any(v == SyncStatus.SYNCED.value for v in per_env.values()):
        overall = SyncStatus.SYNC_PARTIAL.value
    else:
        overall = SyncStatus.SYNC_FAILED.value

    return {
        "success": len(errors) == 0,
        "status": overall,
        "skill_id": req.skill_id,
        "canonical_digest": actual_digest,
        "results": per_env,
        "errors": errors,
    }


def sync_skill_to_all_environments(
    skill_name: str,
    source_env: str = "config",
    db_path: Path = DEFAULT_DB_PATH,
    *,
    state_db_path: Optional[Path] = None,
    authorization_decision_id: Optional[str] = None,
    canonical_version: str = "1.0.0",
    canonical_digest: Optional[str] = None,
    require_human_approval: bool = False,
    governance_verifier: Optional[Any] = None,
) -> Tuple[bool, str]:
    """Governed sync entrypoint; fails closed if authoritative authorization is absent."""
    if not isinstance(skill_name, str) or not skill_name.strip():
        return False, "INVALID_SKILL_NAME: skill_name must be a non-empty string."
    if state_db_path is None or not (authorization_decision_id or "").strip():
        return False, "SYNC_AUTHORIZATION_REQUIRED: Explicit state_db_path and authorization_decision_id required."

    res = request_environment_sync(
        EnvironmentSyncRequest(
            skill_id=skill_name,
            canonical_version=canonical_version,
            canonical_digest=canonical_digest,
            source_env=source_env,
            authorization_decision_id=authorization_decision_id,
            state_db_path=state_db_path,
            require_human_approval=require_human_approval,
            governance_verifier=governance_verifier,
        )
    )
    if res["success"]:
        return True, f"Successfully synced '{skill_name}' ({res['status']})."
    return False, str(res.get("error") or res.get("errors") or res["status"])


def sync_all_skills_across_environments(
    source_env: str = "config",
    db_path: Path = DEFAULT_DB_PATH,
    *,
    state_db_path: Optional[Path] = None,
    authorization_decisions: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Governed bulk sync; fails closed if authoritative per-skill authorization is absent."""
    source_root = ENVIRONMENTS.get(source_env)
    if not source_root or not source_root.exists():
        return {"success": False, "error": f"Invalid source environment: {source_env}"}
    if state_db_path is None or not authorization_decisions:
        return {
            "success": False,
            "synced_count": 0,
            "errors": ["SYNC_AUTHORIZATION_REQUIRED: Bulk sync requires state_db_path and per-skill authorization_decisions."],
        }

    synced_count = 0
    errors = []

    for item in sorted(source_root.iterdir()):
        if not item.is_dir() or not (item / "SKILL.md").exists():
            continue
        ok, msg = sync_skill_to_all_environments(
            item.name,
            source_env=source_env,
            db_path=db_path,
            state_db_path=state_db_path,
            authorization_decision_id=authorization_decisions.get(item.name),
        )
        if ok:
            synced_count += 1
        else:
            errors.append(msg)

    return {
        "success": len(errors) == 0,
        "synced_count": synced_count,
        "errors": errors,
    }
