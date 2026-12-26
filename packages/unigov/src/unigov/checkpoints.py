"""Task-scoped checkpoint and conflict-aware rollback subsystem (UG-005 & UG-006).

Checkpoints capture ONLY explicit task-owned files inside the authorized workspace
using UG-004 canonical path confinement and descriptor-relative I/O. Never uses
blanket `git add -A`, `git reset --hard`, or `git clean -fd`.
"""

from __future__ import annotations

import base64
import hashlib
import json
import sqlite3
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
