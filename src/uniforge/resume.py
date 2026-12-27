"""
UniForge Durable Task Checkpoint & Auto-Resume Engine.

Persists exact active task & step cursors to `.uniforge/checkpoints/active_session.json`
without touching `.unigov/state.db` or global `~/.unicortex/brain_memory.db`.
When a session stops or restarts, `analyze_and_resume()` inspects the saved cursor
alongside live filesystem digests and `git status` state, failing closed on
corrupted, malformed, or inconsistent checkpoints.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

SUPPORTED_CHECKPOINT_VERSIONS = frozenset({"1.0"})
VALID_CHECKPOINT_STATUSES = frozenset({"IN_PROGRESS", "COMPLETED", "PAUSED", "FAILED"})


def _checkpoint_path(project_root: Path | str) -> Path:
    return Path(project_root).resolve() / ".uniforge" / "checkpoints" / "active_session.json"


def _atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    raw = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(raw)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def _hash_touched_files(root: Path, touched_files: list[str]) -> dict[str, str | None]:
    digests: dict[str, str | None] = {}
    for rel in touched_files:
        target = (root / rel).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            digests[rel] = None
            continue
        if target.is_file() and not target.is_symlink():
            digests[rel] = hashlib.sha256(target.read_bytes()).hexdigest()
        else:
            digests[rel] = None
    return digests


def save_checkpoint(
    project_root: Path | str,
    *,
    task_id: str,
    goal: str,
    current_step: str,
    completed_steps: list[str] | None = None,
    pending_steps: list[str] | None = None,
    touched_files: list[str] | None = None,
    phase: str = "",
    last_verification: dict[str, Any] | None = None,
    interruption_reason: str = "",
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Persist or update the active task checkpoint atomically."""
    if not task_id or not task_id.strip():
        raise ValueError("task_id must be a non-empty string.")
    if not current_step or not current_step.strip():
        raise ValueError("current_step must be a non-empty string.")
    comp = list(completed_steps or [])
    pend = list(pending_steps or [])
    if current_step in comp:
        raise ValueError(f"Inconsistent cursor: current_step '{current_step}' already in completed_steps.")
    overlap = set(comp) & set(pend)
    if overlap:
        raise ValueError(f"Inconsistent cursor: steps appear in both completed and pending: {sorted(overlap)}")

    root = Path(project_root).resolve()
    now = datetime.now(UTC).isoformat()
    cp_file = _checkpoint_path(root)
    existing_created = now
    if cp_file.is_file():
        try:
            old = json.loads(cp_file.read_text(encoding="utf-8"))
            if isinstance(old, dict) and old.get("task_id") == task_id and old.get("created_at"):
                existing_created = str(old["created_at"])
        except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
            logger.warning("Ignoring unreadable existing checkpoint timestamp at %s: %s", cp_file, exc)

    touched = list(touched_files or [])
    record: dict[str, Any] = {
        "schema_version": "1.0",
        "task_id": task_id,
        "goal": goal,
        "phase": phase,
        "project_root": str(root),
        "status": "IN_PROGRESS",
        "current_step": current_step,
        "completed_steps": comp,
        "pending_steps": pend,
        "touched_files": touched,
        "file_hashes": _hash_touched_files(root, touched),
        "last_verification": last_verification or {},
        "interruption_reason": interruption_reason,
        "metadata": metadata or {},
        "created_at": existing_created,
        "updated_at": now,
    }
    _atomic_write_json(cp_file, record)
    return record


def complete_checkpoint(
    project_root: Path | str,
    *,
    task_id: str,
    verification_summary: str = "",
) -> dict[str, Any]:
    """Mark the active checkpoint as COMPLETED cleanly."""
    if not task_id or not task_id.strip():
        raise ValueError("task_id must be a non-empty string.")
    root = Path(project_root).resolve()
    cp_file = _checkpoint_path(root)
    now = datetime.now(UTC).isoformat()
    if cp_file.is_file():
        data = json.loads(cp_file.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("Corrupted checkpoint cannot be completed.")
        existing_task_id = str(data.get("task_id") or "").strip()
        if existing_task_id and existing_task_id != task_id:
            raise ValueError(
                f"Checkpoint task_id mismatch: expected '{task_id}', found '{existing_task_id}'."
            )
    else:
        data = {"schema_version": "1.0", "task_id": task_id, "project_root": str(root), "created_at": now}
    if data.get("current_step") and data["current_step"] not in data.get("completed_steps", []):
        data.setdefault("completed_steps", []).append(data["current_step"])
    data["current_step"] = ""
    data["pending_steps"] = []
    data["status"] = "COMPLETED"
    data["interruption_reason"] = ""
    data["last_verification"] = {"status": "PASSED", "summary": verification_summary, "at": now}
    data["updated_at"] = now
    _atomic_write_json(cp_file, data)
    return data


def _git_changed_files(root: Path) -> list[str]:
    if not (root / ".git").exists():
        return []
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "status", "--short"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode != 0:
            return []
        return [line.strip() for line in proc.stdout.splitlines() if line.strip()][:50]
    except Exception as exc:
        logger.warning("Failed to inspect git status for %s: %s", root, exc)
        return []


def _validate_checkpoint_payload(root: Path, data: Any) -> Optional[dict[str, Any]]:
    """Return an error Resume Packet if checkpoint payload is malformed or inconsistent, else None."""
    if not isinstance(data, dict):
        return {
            "has_active_checkpoint": False,
            "status": "CORRUPTED_CHECKPOINT",
            "ambiguous": True,
            "project_root": str(root),
            "resume_from_step": None,
            "error": "Checkpoint root JSON value must be an object.",
            "recommended_next_action": "Safe stop: invalid checkpoint payload.",
        }

    schema_ver = str(data.get("schema_version", ""))
    task_id = str(data.get("task_id", "")).strip()
    status = str(data.get("status", "")).strip()
    completed = data.get("completed_steps", [])
    pending = data.get("pending_steps", [])
    current_step = str(data.get("current_step") or "").strip()

    if (
        schema_ver not in SUPPORTED_CHECKPOINT_VERSIONS
        or not task_id
        or status not in VALID_CHECKPOINT_STATUSES
        or not isinstance(completed, list)
        or not isinstance(pending, list)
        or not all(isinstance(step, str) for step in completed)
        or not all(isinstance(step, str) for step in pending)
    ):
        return {
            "has_active_checkpoint": False,
            "status": "INVALID_CHECKPOINT",
            "ambiguous": True,
            "project_root": str(root),
            "resume_from_step": None,
            "error": "Missing/invalid schema_version, task_id, status, or step lists.",
            "recommended_next_action": "Safe stop: invalid checkpoint schema; refuse to guess execution.",
        }

    if "touched_files" in data:
        touched_files = data["touched_files"]
        if not isinstance(touched_files, list) or not all(isinstance(rel, str) for rel in touched_files):
            return {
                "has_active_checkpoint": False,
                "status": "INVALID_CHECKPOINT",
                "ambiguous": True,
                "task_id": task_id,
                "project_root": str(root),
                "resume_from_step": None,
                "error": "Invalid touched_files field: expected a list of strings.",
                "recommended_next_action": "Safe stop: invalid checkpoint touched_files metadata.",
            }

    if "file_hashes" in data and data["file_hashes"] is not None:
        file_hashes = data["file_hashes"]
        if not isinstance(file_hashes, dict) or not all(
            isinstance(k, str) and (v is None or isinstance(v, str))
            for k, v in file_hashes.items()
        ):
            return {
                "has_active_checkpoint": False,
                "status": "INVALID_CHECKPOINT",
                "ambiguous": True,
                "task_id": task_id,
                "project_root": str(root),
                "resume_from_step": None,
                "error": "Invalid file_hashes field: expected a mapping of string paths to digests.",
                "recommended_next_action": "Safe stop: invalid checkpoint file_hashes metadata.",
            }

    if (current_step and current_step in completed) or (set(completed) & set(pending)):
        return {
            "has_active_checkpoint": False,
            "status": "INVALID_CHECKPOINT",
            "ambiguous": True,
            "task_id": task_id,
            "project_root": str(root),
            "resume_from_step": None,
            "error": "Inconsistent step cursor: overlap between completed/current/pending steps.",
            "recommended_next_action": "Safe stop: inconsistent checkpoint cursor.",
        }
    return None


def _detect_workspace_drift(root: Path, data: dict[str, Any]) -> dict[str, Any]:
    """Compare recorded file hashes against live workspace files and git status."""
    touched = list(data.get("touched_files", []))
    touched_status = {rel: (root / rel).exists() for rel in touched}
    recorded_hashes = data.get("file_hashes", {}) if isinstance(data.get("file_hashes"), dict) else {}
    live_hashes = _hash_touched_files(root, touched)
    modified_files: list[str] = []
    deleted_files: list[str] = []
    for rel, old_digest in recorded_hashes.items():
        new_digest = live_hashes.get(rel)
        if old_digest is not None and new_digest is None:
            deleted_files.append(rel)
        elif old_digest is not None and new_digest is not None and old_digest != new_digest:
            modified_files.append(rel)
    return {
        "touched_files_status": touched_status,
        "stale_workspace": bool(modified_files or deleted_files),
        "modified_files": modified_files,
        "deleted_files": deleted_files,
        "git_dirty_files": _git_changed_files(root),
    }


def _build_resume_packet(root: Path, data: dict[str, Any], drift: dict[str, Any]) -> dict[str, Any]:
    """Build final Resume Packet from validated checkpoint payload and workspace drift."""
    task_id = str(data.get("task_id", "")).strip()
    status = str(data.get("status", "")).strip()
    completed = data.get("completed_steps", [])
    pending = data.get("pending_steps", [])
    current_step = str(data.get("current_step") or "").strip()

    if status == "COMPLETED":
        return {
            "has_active_checkpoint": False,
            "status": "COMPLETED",
            "ambiguous": False,
            "task_id": task_id,
            "goal": data.get("goal"),
            "phase": data.get("phase"),
            "completed_steps": completed,
            "resume_from_step": None,
            "last_verification": data.get("last_verification", {}),
            "recommended_next_action": f"Task '{task_id}' already COMPLETED.",
            **drift,
        }

    resume_step = current_step or (str(pending[0]) if pending else None)
    if not resume_step:
        return {
            "has_active_checkpoint": False,
            "status": "INVALID_CHECKPOINT",
            "ambiguous": True,
            "task_id": task_id,
            "project_root": str(root),
            "resume_from_step": None,
            "error": f"Checkpoint status='{status}' has neither current_step nor pending_steps.",
            "recommended_next_action": "Safe stop: ambiguous cursor with no resume step.",
        }

    return {
        "has_active_checkpoint": True,
        "status": status,
        "ambiguous": False,
        "task_id": task_id,
        "goal": data.get("goal"),
        "phase": data.get("phase"),
        "completed_steps": completed,
        "resume_from_step": resume_step,
        "pending_steps": pending,
        "last_verification": data.get("last_verification", {}),
        "interruption_reason": data.get("interruption_reason", ""),
        "updated_at": data.get("updated_at", ""),
        "recommended_next_action": (
            f"Resume task '{task_id}' directly at step '{resume_step}' "
            f"(skip {len(completed)} already-completed steps"
            + ("; WARNING: stale workspace changes detected" if drift["stale_workspace"] else "")
            + ")."
        ),
        **drift,
    }


def analyze_and_resume(project_root: Path | str) -> dict[str, Any]:
    """
    Inspect saved checkpoint + live workspace files + git status and build a
    deterministic Resume Packet pointing to the exact interrupted step.
    Fails closed (no guessed execution) on corrupted, malformed, or inconsistent state.
    """
    root = Path(project_root).resolve()
    cp_file = _checkpoint_path(root)
    if not cp_file.is_file():
        return {
            "has_active_checkpoint": False,
            "status": "NO_CHECKPOINT",
            "ambiguous": False,
            "project_root": str(root),
            "resume_from_step": None,
            "recommended_next_action": "No interrupted task checkpoint found; ready for a new task.",
        }

    try:
        data = json.loads(cp_file.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return {
            "has_active_checkpoint": False,
            "status": "CORRUPTED_CHECKPOINT",
            "ambiguous": True,
            "project_root": str(root),
            "resume_from_step": None,
            "error": f"Failed parsing checkpoint JSON: {exc}",
            "recommended_next_action": "Safe stop: checkpoint is malformed/corrupted; manual inspection required.",
        }

    err = _validate_checkpoint_payload(root, data)
    if err is not None:
        return err

    drift = _detect_workspace_drift(root, data)
    return _build_resume_packet(root, data, drift)
