"""Triple-Environment Bit-Parity Synchronizer.

Enforces 100% SHA-256 bit-parity across:
1. ~/.gemini/config/skills/
2. ~/.gemini/antigravity/skills/
3. ~/.gemini/antigravity-ide/skills/
"""

import hashlib
import os
import shutil
import sqlite3
from pathlib import Path
from typing import Dict, List, Tuple, Any

from uniskill.registry import compute_file_sha256, DEFAULT_DB_PATH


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


def sync_skill_to_all_environments(
    skill_name: str,
    source_env: str = "config",
    db_path: Path = DEFAULT_DB_PATH,
) -> Tuple[bool, str]:
    """Synchronizes a single skill directory from source_env to all other environments atomically.
    Verifies SHA-256 manifests before activation and rolls back on failure.
    Returns (success, message).
    """
    source_root = ENVIRONMENTS.get(source_env)
    if not source_root or not (source_root / skill_name).exists():
        return False, f"Source skill not found in {source_env}: {skill_name}"

    source_dir = source_root / skill_name
    source_skill_md = source_dir / "SKILL.md"
    if not source_skill_md.exists():
        return False, f"Source SKILL.md missing in {source_env}: {skill_name}"

    source_hash = compute_file_sha256(source_skill_md)
    source_manifest = _compute_dir_manifest(source_dir)

    synced_targets = []
    for env_name, target_root in ENVIRONMENTS.items():
        if env_name == source_env:
            continue
        target_dir = target_root / skill_name
        try:
            _staged_atomic_sync_dir(source_dir, target_dir, source_manifest)
            synced_targets.append(env_name)
        except Exception as exc:
            return False, f"Atomic sync failed for '{skill_name}' in '{env_name}': {exc}"

    # Record in SQLite lifecycle events if table exists
    try:
        conn = sqlite3.connect(db_path)
        conn.execute("""
        INSERT INTO skill_lifecycle_events (
            event_type, skill_name, diff_summary, sha256_before, sha256_after, status
        ) VALUES ('SYNC', ?, ?, ?, ?, 'SUCCESS')
        """, (
            skill_name,
            f"Synced to {', '.join(synced_targets)}",
            source_hash,
            source_hash,
        ))
        conn.commit()
        conn.close()
    except sqlite3.OperationalError:
        # Standalone sync tests or pre-init DBs may not have skill_lifecycle_events yet
        pass

    return True, f"Successfully synced '{skill_name}' across {len(synced_targets)} environments."


def sync_all_skills_across_environments(
    source_env: str = "config",
    db_path: Path = DEFAULT_DB_PATH,
) -> Dict[str, Any]:
    """Synchronizes all skills from source_env across all 3 environments."""
    source_root = ENVIRONMENTS.get(source_env)
    if not source_root or not source_root.exists():
        return {"success": False, "error": f"Invalid source environment: {source_env}"}

    synced_count = 0
    errors = []

    for item in sorted(source_root.iterdir()):
        if not item.is_dir() or not (item / "SKILL.md").exists():
            continue
        ok, msg = sync_skill_to_all_environments(item.name, source_env=source_env, db_path=db_path)
        if ok:
            synced_count += 1
        else:
            errors.append(msg)

    return {
        "success": len(errors) == 0,
        "synced_count": synced_count,
        "errors": errors,
    }
