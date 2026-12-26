"""Authoritative Task State Machine, Atomic Claiming, DAG Enforcement, and Rollup (UG-101..108)."""

from __future__ import annotations

import json
import sqlite3
from collections import deque
from collections.abc import Iterator
from contextlib import contextmanager
from enum import Enum
from typing import Any

from .db import compute_task_revision


class TaskStatus(str, Enum):
    PENDING = "PENDING"
    READY = "READY"
    CLAIMED = "CLAIMED"
    RUNNING = "RUNNING"
    IN_PROGRESS = "IN_PROGRESS"
    VERIFYING = "VERIFYING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"
    CANCELLED = "CANCELLED"


ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "PENDING": frozenset({"READY", "BLOCKED", "CANCELLED"}),
    "READY": frozenset({"CLAIMED", "IN_PROGRESS", "RUNNING", "VERIFYING", "BLOCKED", "CANCELLED"}),
    "CLAIMED": frozenset({"RUNNING", "IN_PROGRESS", "VERIFYING", "READY", "FAILED", "BLOCKED", "CANCELLED"}),
    "RUNNING": frozenset({"IN_PROGRESS", "VERIFYING", "READY", "FAILED", "BLOCKED", "CANCELLED"}),
    "IN_PROGRESS": frozenset({"VERIFYING", "READY", "FAILED", "BLOCKED", "CANCELLED"}),
    "VERIFYING": frozenset({"COMPLETED", "FAILED", "READY", "BLOCKED", "CANCELLED"}),
    "FAILED": frozenset({"READY", "IN_PROGRESS", "RUNNING", "CLAIMED", "BLOCKED", "CANCELLED"}),
    "BLOCKED": frozenset({"PENDING", "READY", "CANCELLED"}),
    "COMPLETED": frozenset(),
    "CANCELLED": frozenset(),
}


class IllegalTransitionError(ValueError):
    """Raised whenever a requested task state transition violates the canonical state machine."""


class ClaimError(RuntimeError):
    """Raised when atomic task claiming or ownership validation fails."""


class DependencyCycleError(ValueError):
    """Raised when a dependency edge would create a cycle or references a missing task."""


@contextmanager
def _immediate_tx(conn: sqlite3.Connection) -> Iterator[None]:
    """Acquires an immediate SQLite write lock when not already inside a transaction."""
    if conn.in_transaction:
        yield
        return
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def _check_dependencies_completed(conn: sqlite3.Connection, task_id: str) -> list[str]:
    rows = conn.execute(
        """
        SELECT td.depends_on_task_id, t.status
        FROM task_dependencies td
        JOIN tasks t ON td.depends_on_task_id = t.task_id
        WHERE td.task_id = ? AND t.status != 'COMPLETED'
        """,
        (task_id,),
    ).fetchall()
    return [f"{r['depends_on_task_id']}({r['status']})" for r in rows]


def _validate_completion_evidence(
    conn: sqlite3.Connection,
    task_row: sqlite3.Row,
    *,
    evidence_run_id: str | None,
    require_evidence: bool,
) -> str:
    level = task_row["level"]
    task_id = task_row["task_id"]

    if level in ("MODULE", "MILESTONE") and not require_evidence:
        incomplete = conn.execute(
            "SELECT COUNT(*) AS cnt FROM tasks WHERE parent_id = ? AND status != 'COMPLETED'",
            (task_id,),
        ).fetchone()["cnt"]
        if incomplete > 0:
            raise IllegalTransitionError(
                f"Cannot complete parent {level} '{task_id}': {incomplete} child task(s) remain incomplete"
            )
        return "parent-rollup"

    if not evidence_run_id:
        raise IllegalTransitionError(
            f"Cannot transition task '{task_id}' to COMPLETED without verified evidence_run_id"
        )

    current_rev = compute_task_revision(task_row)
    run_row = conn.execute(
        """
        SELECT run_id, task_id, task_revision, status, passed, exit_code
        FROM verification_runs
        WHERE run_id = ? AND task_id = ?
        """,
        (evidence_run_id, task_id),
    ).fetchone()
    if run_row is None:
        raise IllegalTransitionError(
            f"Verification run '{evidence_run_id}' not found for task '{task_id}'"
        )
    if run_row["task_revision"] != current_rev:
        raise IllegalTransitionError(
            f"Stale verification evidence for '{task_id}': run revision {run_row['task_revision'][:12]} != current {current_rev[:12]}"
        )
    if run_row["status"] != "VERIFICATION_PASSED" or run_row["passed"] != 1 or run_row["exit_code"] != 0:
        raise IllegalTransitionError(
            f"Verification run '{evidence_run_id}' did not pass (status={run_row['status']}, passed={run_row['passed']}, exit_code={run_row['exit_code']})"
        )

    return evidence_run_id


def transition_task(
    conn: sqlite3.Connection,
    task_id: str,
    to_status: str | TaskStatus,
    *,
    actor: str,
    reason: str = "",
    expected_revision: str | None = None,
    evidence_run_id: str | None = None,
    checkpoint_id: str | None = None,
    failure_reason: str | None = None,
    require_evidence: bool = True,
) -> dict[str, Any]:
    """Centralized, transactionally enforced task state transition."""
    if not actor or not actor.strip():
        raise IllegalTransitionError("Transition actor is required (fail-closed)")

    target = to_status.value if isinstance(to_status, TaskStatus) else str(to_status)
    if target not in ALLOWED_TRANSITIONS:
        raise IllegalTransitionError(f"Unknown target status '{target}'")

    with _immediate_tx(conn):
        row = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
        if row is None:
            raise IllegalTransitionError(f"Task '{task_id}' does not exist")

        from_status = row["status"]
        if from_status == target and target == "COMPLETED":
            # Idempotent rollup / already completed check is a no-op only for parent rollup
            raise IllegalTransitionError(f"Task '{task_id}' is already COMPLETED")

        allowed = ALLOWED_TRANSITIONS.get(from_status, frozenset())
        if target not in allowed:
            raise IllegalTransitionError(
                f"Illegal transition for '{task_id}': {from_status} -> {target}"
            )

        current_rev = compute_task_revision(row)
        if expected_revision is not None and expected_revision != current_rev:
            raise IllegalTransitionError(
                f"Task revision mismatch for '{task_id}': expected {expected_revision[:12]}, got {current_rev[:12]}"
            )

        if target == "READY":
            unmet = _check_dependencies_completed(conn, task_id)
            if unmet:
                raise IllegalTransitionError(
                    f"Cannot mark '{task_id}' READY with unmet dependencies: {', '.join(unmet)}"
                )

        if target == "COMPLETED":
            _validate_completion_evidence(
                conn,
                row,
                evidence_run_id=evidence_run_id,
                require_evidence=require_evidence,
            )

        clear_claim = target in {"READY", "BLOCKED", "COMPLETED", "FAILED", "CANCELLED"}
        clear_checkpoint = target in {"READY", "BLOCKED", "FAILED", "CANCELLED"} and checkpoint_id is None
        updates = [
            "status = ?",
            "state_version = COALESCE(state_version, 1) + 1",
            "updated_at = CURRENT_TIMESTAMP",
        ]
        params: list[Any] = [target]

        if target == "COMPLETED":
            updates.append("completed_at = CURRENT_TIMESTAMP")
        if clear_claim:
            updates.extend(["claimed_by = NULL", "claimed_at = NULL", "lease_expires_at = NULL"])
        if clear_checkpoint:
            updates.append("active_checkpoint_id = NULL")
        if checkpoint_id is not None:
            updates.append("active_checkpoint_id = ?")
            params.append(checkpoint_id)
        if failure_reason is not None:
            updates.append("failure_reason = ?")
            params.append(failure_reason)
        elif target in {"READY", "COMPLETED"}:
            updates.append("failure_reason = NULL")

        params.append(task_id)
        conn.execute(f"UPDATE tasks SET {', '.join(updates)} WHERE task_id = ?", params)

        audit_payload = {
            "actor": actor,
            "from": from_status,
            "to": target,
            "revision": current_rev,
            "reason": reason,
        }
        if evidence_run_id:
            audit_payload["evidence_run_id"] = evidence_run_id
        if checkpoint_id:
            audit_payload["checkpoint_id"] = checkpoint_id

        conn.execute(
            "INSERT INTO audit_logs (task_id, check_type, passed, output_snippet) VALUES (?, ?, ?, ?)",
            (
                task_id,
                f"STATE_{target}",
                0 if target in {"FAILED", "BLOCKED"} else 1,
                json.dumps(audit_payload, sort_keys=True),
            ),
        )

    return {
        "task_id": task_id,
        "from_status": from_status,
        "to_status": target,
        "task_revision": current_rev,
        "actor": actor,
    }


def claim_task(
    conn: sqlite3.Connection,
    task_id: str,
    *,
    agent_id: str,
    lease_seconds: int = 300,
    expected_revision: str | None = None,
) -> dict[str, Any]:
    """Atomically claims a READY task for exclusive execution by agent_id."""
    if not agent_id or not agent_id.strip():
        raise ClaimError("agent_id is required to claim a task")
    if lease_seconds <= 0:
        raise ClaimError("lease_seconds must be positive")

    with _immediate_tx(conn):
        row = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
        if row is None:
            raise ClaimError(f"Task '{task_id}' does not exist")

        current_rev = compute_task_revision(row)
        if expected_revision is not None and expected_revision != current_rev:
            raise ClaimError(
                f"Task revision mismatch on claim for '{task_id}': expected {expected_revision[:12]}, got {current_rev[:12]}"
            )

        if row["status"] != "READY":
            raise ClaimError(
                f"Task '{task_id}' cannot be claimed in status '{row['status']}' (must be READY)"
            )

        unmet = _check_dependencies_completed(conn, task_id)
        if unmet:
            raise ClaimError(f"Task '{task_id}' has unmet dependencies: {', '.join(unmet)}")

        cur = conn.execute(
            """
            UPDATE tasks
            SET status = 'CLAIMED',
                claimed_by = ?,
                claimed_at = CURRENT_TIMESTAMP,
                lease_expires_at = datetime('now', '+' || ? || ' seconds'),
                state_version = COALESCE(state_version, 1) + 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE task_id = ?
              AND status = 'READY'
              AND (claimed_by IS NULL OR claimed_by = '' OR lease_expires_at < CURRENT_TIMESTAMP)
            """,
            (agent_id, int(lease_seconds), task_id),
        )
        if cur.rowcount != 1:
            raise ClaimError(f"Concurrent claim conflict: task '{task_id}' is already claimed")

        conn.execute(
            "INSERT INTO audit_logs (task_id, check_type, passed, output_snippet) VALUES (?, 'STATE_CLAIMED', 1, ?)",
            (
                task_id,
                json.dumps({"actor": agent_id, "lease_seconds": lease_seconds, "revision": current_rev}),
            ),
        )

    return {
        "task_id": task_id,
        "status": "CLAIMED",
        "claimed_by": agent_id,
        "task_revision": current_rev,
    }


def release_claim(
    conn: sqlite3.Connection,
    task_id: str,
    *,
    actor: str,
    reason: str = "Explicit claim release",
    target_status: str = "READY",
) -> dict[str, Any]:
    """Releases an active claim back to READY/FAILED/BLOCKED if authorized."""
    with _immediate_tx(conn):
        row = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
        if row is None:
            raise ClaimError(f"Task '{task_id}' does not exist")
        owner = row["claimed_by"]
        if owner and actor != owner and actor not in {"recovery", "reconciler", "system"}:
            raise ClaimError(
                f"Unauthorized claim release by '{actor}': task '{task_id}' is owned by '{owner}'"
            )
        return transition_task(
            conn,
            task_id,
            target_status,
            actor=actor,
            reason=reason,
            require_evidence=False,
        )


def recover_stale_claims(conn: sqlite3.Connection, *, actor: str = "recovery") -> list[dict[str, Any]]:
    """Recovers tasks whose claim lease has expired back to READY."""
    recovered: list[dict[str, Any]] = []
    with _immediate_tx(conn):
        stale_rows = conn.execute(
            """
            SELECT task_id, status, claimed_by, lease_expires_at
            FROM tasks
            WHERE status IN ('CLAIMED', 'RUNNING', 'IN_PROGRESS')
              AND lease_expires_at IS NOT NULL
              AND lease_expires_at < CURRENT_TIMESTAMP
            """
        ).fetchall()
        for r in stale_rows:
            res = transition_task(
                conn,
                r["task_id"],
                "READY",
                actor=actor,
                reason=f"Recovered expired lease from {r['claimed_by']} ({r['status']})",
                require_evidence=False,
            )
            recovered.append(res)
    return recovered


def add_task_dependency(conn: sqlite3.Connection, task_id: str, depends_on_task_id: str) -> None:
    """Adds a dependency edge after verifying existence and acyclicity."""
    if task_id == depends_on_task_id:
        raise DependencyCycleError(f"Self-dependency forbidden on '{task_id}'")

    with _immediate_tx(conn):
        for tid in (task_id, depends_on_task_id):
            if not conn.execute("SELECT 1 FROM tasks WHERE task_id = ?", (tid,)).fetchone():
                raise DependencyCycleError(f"Missing task in dependency edge: '{tid}'")

        # Check if task_id is reachable from depends_on_task_id (which would form a cycle)
        visited: set[str] = set()
        queue = deque([depends_on_task_id])
        while queue:
            cur = queue.popleft()
            if cur == task_id:
                raise DependencyCycleError(
                    f"Dependency cycle detected: adding '{task_id} -> {depends_on_task_id}' creates a cycle"
                )
            if cur in visited:
                continue
            visited.add(cur)
            for row in conn.execute(
                "SELECT depends_on_task_id FROM task_dependencies WHERE task_id = ?", (cur,)
            ).fetchall():
                queue.append(row["depends_on_task_id"])

        conn.execute(
            "INSERT OR IGNORE INTO task_dependencies (task_id, depends_on_task_id) VALUES (?, ?)",
            (task_id, depends_on_task_id),
        )


def evaluate_and_unlock_dependents(
    conn: sqlite3.Connection,
    completed_task_id: str,
    *,
    actor: str = "dag_unlocker",
) -> list[str]:
    """Transactionally promotes PENDING dependents to READY when all dependencies are COMPLETED."""
    unlocked: list[str] = []
    with _immediate_tx(conn):
        dependents = conn.execute(
            "SELECT task_id FROM task_dependencies WHERE depends_on_task_id = ?",
            (completed_task_id,),
        ).fetchall()
        for row in dependents:
            cand_id = row["task_id"]
            cand_row = conn.execute("SELECT status FROM tasks WHERE task_id = ?", (cand_id,)).fetchone()
            if not cand_row or cand_row["status"] != "PENDING":
                continue
            if not _check_dependencies_completed(conn, cand_id):
                transition_task(
                    conn,
                    cand_id,
                    "READY",
                    actor=actor,
                    reason=f"All dependencies completed (triggered by {completed_task_id})",
                    require_evidence=False,
                )
                unlocked.append(cand_id)
    return unlocked


def rollup_parent_states(
    conn: sqlite3.Connection,
    child_task_id: str,
    *,
    actor: str = "rollup",
) -> list[str]:
    """Deterministically rolls up completed parent MODULE/MILESTONE records via transition_task."""
    rolled_up: list[str] = []
    with _immediate_tx(conn):
        cur_id = child_task_id
        visited: set[str] = set()
        while cur_id and cur_id not in visited:
            visited.add(cur_id)
            row = conn.execute("SELECT parent_id FROM tasks WHERE task_id = ?", (cur_id,)).fetchone()
            if not row or not row["parent_id"]:
                break
            parent_id = row["parent_id"]
            parent_row = conn.execute(
                "SELECT status, level FROM tasks WHERE task_id = ?", (parent_id,)
            ).fetchone()
            if not parent_row:
                break
            if parent_row["status"] == "COMPLETED":
                cur_id = parent_id
                continue
            incomplete = conn.execute(
                "SELECT COUNT(*) AS cnt FROM tasks WHERE parent_id = ? AND status != 'COMPLETED'",
                (parent_id,),
            ).fetchone()["cnt"]
            if incomplete > 0:
                break
            if parent_row["status"] in ("PENDING", "FAILED"):
                transition_task(
                    conn,
                    parent_id,
                    "READY",
                    actor=actor,
                    reason=f"Preparing {parent_row['level']} '{parent_id}' for rollup",
                    require_evidence=False,
                )
            current_parent_status = conn.execute(
                "SELECT status FROM tasks WHERE task_id = ?", (parent_id,)
            ).fetchone()["status"]
            if current_parent_status in ("READY", "CLAIMED", "RUNNING", "IN_PROGRESS"):
                transition_task(
                    conn,
                    parent_id,
                    "VERIFYING",
                    actor=actor,
                    reason=f"Verifying children of {parent_row['level']} '{parent_id}'",
                    require_evidence=False,
                )
            transition_task(
                conn,
                parent_id,
                "COMPLETED",
                actor=actor,
                reason=f"All children of {parent_row['level']} '{parent_id}' completed",
                require_evidence=False,
            )
            rolled_up.append(parent_id)
            cur_id = parent_id
    return rolled_up
