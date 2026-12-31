"""Task-scoped checkpoint and conflict-aware rollback subsystem (UG-005 & UG-006).

Checkpoints capture ONLY explicit task-owned files inside the authorized workspace
using UG-004 canonical path confinement and descriptor-relative I/O. Never uses
blanket `git add -A`, `git reset --hard`, or `git clean -fd`.
"""

from __future__ import annotations

import base64
from datetime import UTC, datetime
import hashlib
import json
import sqlite3
import subprocess
import uuid
from pathlib import Path
from typing import Any

from .db import compute_task_revision
from .path_confinement import (
    PathConfinementError,
    canonical_relative_posix,
    confined_read_text,
    confined_unlink,
    confined_write_text,
    get_root_identity,
    resolve_confined_path,
)
from .state_machine import _immediate_tx, transition_task


class CheckpointError(RuntimeError):
    """Raised when task-scoped checkpoint creation or validation fails closed."""


class RollbackConflictError(RuntimeError):
    """Raised when rollback detects concurrent modification or ambiguous ownership."""


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def create_task_checkpoint(
    conn: sqlite3.Connection,
    task_id: str,
    target_files: list[str],
    workspace_root: Path | None,
    *,
    actor: str = "executor",
    expected_root_identity: tuple[int, int] | None = None,
) -> str:
    """Creates an atomic, task-scoped checkpoint capturing pre-task file state."""
    try:
        root_identity = get_root_identity(workspace_root)
        if expected_root_identity is not None and root_identity != expected_root_identity:
            raise PathConfinementError(
                f"Workspace root identity changed: expected {expected_root_identity}, got {root_identity}"
            )
    except PathConfinementError as exc:
        raise CheckpointError(f"Checkpoint confinement failed: {exc}") from exc

    task_row = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
    if task_row is None:
        raise CheckpointError(f"Task '{task_id}' not found; cannot create checkpoint")

    task_revision = compute_task_revision(task_row)
    checkpoint_id = f"ag-chk-{task_id}-{uuid.uuid4().hex[:10]}"

    # Deduplicate and confine all target files BEFORE writing checkpoint records
    confined_targets: list[tuple[str, Path]] = []
    seen_rel: set[str] = set()
    for tf in target_files:
        try:
            resolved = resolve_confined_path(
                tf,
                workspace_root,
                allow_internal=False,
                require_exists=False,
                reject_hardlinks=True,
                expected_root_identity=root_identity,
            )
            rel_posix = canonical_relative_posix(
                resolved,
                workspace_root,
                allow_internal=False,
                expected_root_identity=root_identity,
            )
        except PathConfinementError as exc:
            raise CheckpointError(f"Unauthorized checkpoint target '{tf}': {exc}") from exc
        if rel_posix not in seen_rel:
            seen_rel.add(rel_posix)
            confined_targets.append((rel_posix, resolved))

    with _immediate_tx(conn):
        conn.execute(
            """
            INSERT INTO task_checkpoints (
                checkpoint_id, task_id, task_revision, root_dev, root_ino, status, created_by
            ) VALUES (?, ?, ?, ?, ?, 'CREATING', ?)
            """,
            (checkpoint_id, task_id, task_revision, root_identity[0], root_identity[1], actor),
        )

    try:
        snapshots: list[tuple[str, int, str | None, str | None]] = []
        for rel_posix, resolved in confined_targets:
            if resolved.exists():
                content = confined_read_text(
                    resolved,
                    workspace_root,
                    allow_internal=False,
                    reject_hardlinks=True,
                    expected_root_identity=root_identity,
                )
                b64 = base64.b64encode(content.encode("utf-8")).decode("ascii")
                snapshots.append((rel_posix, 1, _sha256_text(content), b64))
            else:
                snapshots.append((rel_posix, 0, None, None))

        with _immediate_tx(conn):
            for rel_posix, before_exists, before_sha, before_b64 in snapshots:
                conn.execute(
                    """
                    INSERT INTO task_checkpoint_files (
                        checkpoint_id, rel_path, before_exists, before_sha256, before_content_b64
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    (checkpoint_id, rel_posix, before_exists, before_sha, before_b64),
                )
            conn.execute(
                "UPDATE task_checkpoints SET status = 'ACTIVE' WHERE checkpoint_id = ?",
                (checkpoint_id,),
            )
            conn.execute(
                "UPDATE tasks SET active_checkpoint_id = ?, updated_at = CURRENT_TIMESTAMP WHERE task_id = ?",
                (checkpoint_id, task_id),
            )
            conn.execute(
                "INSERT INTO audit_logs (task_id, check_type, passed, output_snippet) VALUES (?, 'CHECKPOINT_CREATED', 1, ?)",
                (
                    task_id,
                    json.dumps(
                        {
                            "checkpoint_id": checkpoint_id,
                            "task_revision": task_revision,
                            "files": [s[0] for s in snapshots],
                        },
                        sort_keys=True,
                    ),
                ),
            )
    except Exception as exc:
        with _immediate_tx(conn):
            conn.execute(
                "UPDATE task_checkpoints SET status = 'ABORTED' WHERE checkpoint_id = ? AND status = 'CREATING'",
                (checkpoint_id,),
            )
        if isinstance(exc, CheckpointError):
            raise
        raise CheckpointError(f"Interrupted checkpoint creation for '{task_id}': {exc}") from exc

    return checkpoint_id


def finalize_task_checkpoint(
    conn: sqlite3.Connection,
    checkpoint_id: str,
    workspace_root: Path | None,
    *,
    expected_root_identity: tuple[int, int] | None = None,
) -> dict[str, Any]:
    """Records post-task file hashes for an ACTIVE checkpoint."""
    chk = conn.execute(
        "SELECT * FROM task_checkpoints WHERE checkpoint_id = ?", (checkpoint_id,)
    ).fetchone()
    if chk is None:
        raise CheckpointError(f"Checkpoint '{checkpoint_id}' not found")
    if chk["status"] != "ACTIVE":
        raise CheckpointError(
            f"Checkpoint '{checkpoint_id}' cannot be finalized from status '{chk['status']}'"
        )

    locked_identity = (chk["root_dev"], chk["root_ino"])
    if expected_root_identity is not None and expected_root_identity != locked_identity:
        raise CheckpointError(
            f"Workspace root identity mismatch finalizing '{checkpoint_id}'"
        )

    actual_identity = get_root_identity(workspace_root)
    if actual_identity != locked_identity:
        raise CheckpointError(
            f"Workspace root identity changed since checkpoint '{checkpoint_id}' was created"
        )

    file_rows = conn.execute(
        "SELECT id, rel_path FROM task_checkpoint_files WHERE checkpoint_id = ?",
        (checkpoint_id,),
    ).fetchall()

    after_updates: list[tuple[int, str | None, int]] = []
    for fr in file_rows:
        resolved = resolve_confined_path(
            fr["rel_path"],
            workspace_root,
            allow_internal=False,
            require_exists=False,
            reject_hardlinks=True,
            expected_root_identity=locked_identity,
        )
        if resolved.exists():
            content = confined_read_text(
                resolved,
                workspace_root,
                allow_internal=False,
                reject_hardlinks=True,
                expected_root_identity=locked_identity,
            )
            after_updates.append((1, _sha256_text(content), fr["id"]))
        else:
            after_updates.append((0, None, fr["id"]))

    with _immediate_tx(conn):
        for after_exists, after_sha, row_id in after_updates:
            conn.execute(
                "UPDATE task_checkpoint_files SET after_exists = ?, after_sha256 = ? WHERE id = ?",
                (after_exists, after_sha, row_id),
            )
        conn.execute(
            "UPDATE task_checkpoints SET status = 'FINALIZED', finalized_at = CURRENT_TIMESTAMP WHERE checkpoint_id = ?",
            (checkpoint_id,),
        )
        conn.execute(
            "INSERT INTO audit_logs (task_id, check_type, passed, output_snippet) VALUES (?, 'CHECKPOINT_FINALIZED', 1, ?)",
            (chk["task_id"], json.dumps({"checkpoint_id": checkpoint_id})),
        )

    return {"checkpoint_id": checkpoint_id, "status": "FINALIZED", "files": len(after_updates)}


def rollback_task_checkpoint(
    conn: sqlite3.Connection,
    task_id: str,
    workspace_root: Path | None,
    *,
    checkpoint_id: str | None = None,
    actor: str = "rollback",
    expected_root_identity: tuple[int, int] | None = None,
    check_conflicts: bool = True,
) -> dict[str, Any]:
    """Conflict-aware, task-scoped rollback restoring ONLY task-owned files."""
    if checkpoint_id:
        chk = conn.execute(
            "SELECT * FROM task_checkpoints WHERE checkpoint_id = ? AND task_id = ?",
            (checkpoint_id, task_id),
        ).fetchone()
    else:
        chk = conn.execute(
            """
            SELECT * FROM task_checkpoints
            WHERE task_id = ? AND status IN ('ACTIVE', 'FINALIZED')
            ORDER BY created_at DESC, rowid DESC
            LIMIT 1
            """,
            (task_id,),
        ).fetchone()

    if chk is None:
        raise CheckpointError(f"No valid checkpoint found for task '{task_id}'")
    if chk["status"] not in ("ACTIVE", "FINALIZED"):
        raise CheckpointError(
            f"Checkpoint '{chk['checkpoint_id']}' is in status '{chk['status']}', cannot roll back"
        )

    locked_identity = (chk["root_dev"], chk["root_ino"])
    if expected_root_identity is not None and expected_root_identity != locked_identity:
        raise CheckpointError("Workspace root identity mismatch on rollback")

    actual_identity = get_root_identity(workspace_root)
    if actual_identity != locked_identity:
        raise CheckpointError("Workspace root identity changed; rollback aborted")

    task_row = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
    if task_row is None:
        raise CheckpointError(f"Task '{task_id}' not found in database")
    current_rev = compute_task_revision(task_row)
    if current_rev != chk["task_revision"]:
        raise CheckpointError(
            f"Task revision mismatch for '{task_id}': checkpoint={chk['task_revision'][:12]}, current={current_rev[:12]}"
        )

    file_rows = conn.execute(
        "SELECT * FROM task_checkpoint_files WHERE checkpoint_id = ?",
        (chk["checkpoint_id"],),
    ).fetchall()

    # Phase 1: Conflict & confinement pre-check on ALL task files before touching disk
    planned_actions: list[tuple[str, Path, int, str | None]] = []
    for fr in file_rows:
        resolved = resolve_confined_path(
            fr["rel_path"],
            workspace_root,
            allow_internal=False,
            require_exists=False,
            reject_hardlinks=True,
            expected_root_identity=locked_identity,
        )
        currently_exists = resolved.exists()
        current_sha = None
        if currently_exists:
            cur_text = confined_read_text(
                resolved,
                workspace_root,
                allow_internal=False,
                reject_hardlinks=True,
                expected_root_identity=locked_identity,
            )
            current_sha = _sha256_text(cur_text)

        if check_conflicts and chk["status"] == "FINALIZED":
            if fr["after_exists"] is not None and int(currently_exists) != int(fr["after_exists"]):
                raise RollbackConflictError(
                    f"Rollback conflict on '{fr['rel_path']}': existence changed since task completion"
                )
            if fr["after_sha256"] is not None and current_sha != fr["after_sha256"]:
                raise RollbackConflictError(
                    f"Rollback conflict on '{fr['rel_path']}': file was modified outside task scope"
                )

        planned_actions.append(
            (fr["rel_path"], resolved, fr["before_exists"], fr["before_content_b64"])
        )

    # Phase 2: Execute confined file restoration / deletion
    restored_files: list[str] = []
    removed_files: list[str] = []
    for rel_posix, resolved, before_exists, before_b64 in planned_actions:
        if before_exists == 1:
            content = base64.b64decode(before_b64 or "").decode("utf-8")
            confined_write_text(
                resolved,
                content,
                workspace_root,
                allow_internal=False,
                create_parents=True,
                reject_hardlinks=True,
                expected_root_identity=locked_identity,
            )
            restored_files.append(rel_posix)
        else:
            if resolved.exists():
                confined_unlink(
                    resolved,
                    workspace_root,
                    allow_internal=False,
                    reject_hardlinks=True,
                    expected_root_identity=locked_identity,
                )
                removed_files.append(rel_posix)

    # Phase 3: Persist checkpoint status & canonical task transition atomically
    with _immediate_tx(conn):
        conn.execute(
            "UPDATE task_checkpoints SET status = 'ROLLED_BACK', rolled_back_at = CURRENT_TIMESTAMP WHERE checkpoint_id = ?",
            (chk["checkpoint_id"],),
        )
        conn.execute(
            "UPDATE tasks SET active_checkpoint_id = NULL, updated_at = CURRENT_TIMESTAMP WHERE task_id = ?",
            (task_id,),
        )
        if task_row["status"] in ("CLAIMED", "RUNNING", "IN_PROGRESS", "VERIFYING", "FAILED"):
            transition_task(
                conn,
                task_id,
                "READY",
                actor=actor,
                reason=f"Rolled back checkpoint {chk['checkpoint_id']}",
                require_evidence=False,
            )
        conn.execute(
            "INSERT INTO audit_logs (task_id, check_type, passed, output_snippet) VALUES (?, 'ROLLBACK', 1, ?)",
            (
                task_id,
                json.dumps(
                    {
                        "checkpoint_id": chk["checkpoint_id"],
                        "restored": restored_files,
                        "removed": removed_files,
                    },
                    sort_keys=True,
                ),
            ),
        )

    return {
        "task_id": task_id,
        "checkpoint": chk["checkpoint_id"],
        "status": "READY",
        "rolled_back": True,
        "restored_files": restored_files,
        "removed_files": removed_files,
    }


def _resolve_git_head(workspace_root: Path | None) -> str:
    if workspace_root is None:
        return "NO_GIT_HEAD"
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=str(workspace_root),
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return "NO_GIT_HEAD"


def _open_working_memory(
    memory_db_path: Path | str | None,
    memory_conn: sqlite3.Connection | None,
) -> tuple[Any, sqlite3.Connection | None]:
    from unimemory.db import init_db
    from unimemory.working import WorkingMemoryManager

    if memory_conn is not None:
        return WorkingMemoryManager(db_conn=memory_conn), None
    opened_conn = init_db(Path(memory_db_path) if memory_db_path is not None else None)
    return WorkingMemoryManager(db_conn=opened_conn), opened_conn


def _milestone_fallback_path(
    workspace_root: Path | None,
    milestone_id: str,
    fallback_json_path: Path | str | None,
) -> Path | None:
    if fallback_json_path is not None:
        return Path(fallback_json_path)
    if workspace_root is not None:
        return Path(workspace_root) / ".unigov" / f"milestone_{milestone_id}.json"
    return None


def pause_milestone_checkpoint(
    conn: sqlite3.Connection,
    task_id: str,
    workspace_root: Path | None,
    *,
    milestone_id: str = "default",
    next_action: str = "",
    project_scope: str = "GLOBAL",
    memory_db_path: Path | str | None = None,
    memory_conn: sqlite3.Connection | None = None,
    fallback_json_path: Path | str | None = None,
    git_head: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Store a PINNED milestone checkpoint via WorkingMemoryManager (with JSON fallback)."""
    task_row = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
    if task_row is None:
        raise CheckpointError(f"Task '{task_id}' not found; cannot pause milestone checkpoint")

    task_revision = compute_task_revision(task_row)
    resolved_git_head = git_head if git_head is not None else _resolve_git_head(workspace_root)
    payload: dict[str, Any] = {
        "milestone_id": milestone_id,
        "task_id": task_id,
        "task_revision": task_revision,
        "git_head": resolved_git_head,
        "next_action": next_action,
        "project_scope": project_scope,
        "workspace_root": str(workspace_root.resolve()) if workspace_root is not None else None,
        "paused_at": datetime.now(UTC).isoformat(),
        "memory_class": "PINNED",
        "metadata": metadata or {},
    }

    key = f"milestone_checkpoint:{milestone_id}"
    storage = "unimemory"
    opened_conn: sqlite3.Connection | None = None
    try:
        wm, opened_conn = _open_working_memory(memory_db_path, memory_conn)
        wm.set(
            key=key,
            value=payload,
            project_scope=project_scope,
            priority=10,
            memory_class="PINNED",
        )
    except Exception as exc:
        fb_path = _milestone_fallback_path(workspace_root, milestone_id, fallback_json_path)
        if fb_path is None:
            raise CheckpointError(f"Failed to persist milestone checkpoint '{milestone_id}': {exc}") from exc
        fb_path.parent.mkdir(parents=True, exist_ok=True)
        fb_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
        storage = "json_fallback"
    finally:
        if opened_conn is not None:
            opened_conn.close()

    with _immediate_tx(conn):
        conn.execute(
            "INSERT INTO audit_logs (task_id, check_type, passed, output_snippet) VALUES (?, 'CHECKPOINT_PAUSED', 1, ?)",
            (task_id, json.dumps({"milestone_id": milestone_id, "storage": storage}, sort_keys=True)),
        )

    return {**payload, "paused": True, "storage": storage}


def resume_milestone_checkpoint(
    conn: sqlite3.Connection,
    workspace_root: Path | None,
    *,
    milestone_id: str = "default",
    project_scope: str = "GLOBAL",
    memory_db_path: Path | str | None = None,
    memory_conn: sqlite3.Connection | None = None,
    fallback_json_path: Path | str | None = None,
    current_git_head: str | None = None,
) -> dict[str, Any]:
    """Resume a PINNED milestone checkpoint with fail-closed git_head + task_revision drift checks."""
    key = f"milestone_checkpoint:{milestone_id}"
    saved: dict[str, Any] | None = None
    storage = "unimemory"
    opened_conn: sqlite3.Connection | None = None

    try:
        wm, opened_conn = _open_working_memory(memory_db_path, memory_conn)
        item = wm.get(key=key, project_scope=project_scope)
        if item is not None:
            saved = json.loads(item.value_json)
    except Exception:
        saved = None
    finally:
        if opened_conn is not None:
            opened_conn.close()

    if saved is None:
        fb_path = _milestone_fallback_path(workspace_root, milestone_id, fallback_json_path)
        if fb_path is not None and fb_path.is_file():
            saved = json.loads(fb_path.read_text(encoding="utf-8"))
            storage = "json_fallback"

    if saved is None:
        raise CheckpointError(f"No PINNED milestone checkpoint found for '{milestone_id}'")

    task_id = str(saved["task_id"])
    task_row = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
    if task_row is None:
        raise CheckpointError(f"Pinned milestone task '{task_id}' not found in database")

    actual_rev = compute_task_revision(task_row)
    expected_rev = str(saved["task_revision"])
    if actual_rev != expected_rev:
        raise CheckpointError(
            f"Task revision drift detected for '{task_id}': expected {expected_rev[:12]}, got {actual_rev[:12]}"
        )

    actual_git_head = current_git_head if current_git_head is not None else _resolve_git_head(workspace_root)
    expected_git_head = str(saved["git_head"])
    if actual_git_head != expected_git_head:
        raise CheckpointError(
            f"Git HEAD drift detected for milestone '{milestone_id}': expected {expected_git_head}, got {actual_git_head}"
        )

    with _immediate_tx(conn):
        conn.execute(
            "INSERT INTO audit_logs (task_id, check_type, passed, output_snippet) VALUES (?, 'CHECKPOINT_RESUMED', 1, ?)",
            (task_id, json.dumps({"milestone_id": milestone_id, "storage": storage}, sort_keys=True)),
        )

    return {**saved, "resumed": True, "storage": storage}
