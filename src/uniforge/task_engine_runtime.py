"""Handoff, stale-task reclamation, and autonomous loop helpers for UniForge TaskEngine."""

from __future__ import annotations

import json
import logging
import sqlite3
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, List, Optional

from uniforge.task_engine_models import TaskItem

logger = logging.getLogger(__name__)


def prepare_antigravity_handoff(
    conn_factory: Callable[[], sqlite3.Connection],
    repo_root: Path,
    task_id: Optional[str] = None,
    skip_deliberation: bool = False,
) -> dict:
    """Build a governed Antigravity task-handoff packet uniting UniGov, UniSkill, UniMemory, Deliberation, UniExec, UniVerify, and Triad."""
    conn = conn_factory()
    try:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(tasks)").fetchall()}
        do_not_edit_col = ", do_not_edit_json" if "do_not_edit_json" in cols else ""
        if task_id:
            row = conn.execute(
                f"SELECT task_id, title, description, layer, verify_cmd, target_files_json, status{do_not_edit_col} FROM tasks WHERE task_id = ?",
                (task_id,),
            ).fetchone()
        else:
            row = conn.execute(
                f"SELECT task_id, title, description, layer, verify_cmd, target_files_json, status{do_not_edit_col} FROM tasks WHERE level = 'TASK' AND status = 'READY' LIMIT 1"
            ).fetchone()
        if not row:
            return {"ok": False, "error": "No matching READY task found", "human_approval_required": True}
        do_not_edit_raw = row["do_not_edit_json"] if "do_not_edit_json" in row.keys() else "[]"
        task_info = {
            "task_id": row["task_id"],
            "title": row["title"],
            "description": row["description"],
            "layer": row["layer"],
            "verify_cmd": row["verify_cmd"],
            "target_files": json.loads(row["target_files_json"] or "[]"),
            "do_not_edit": json.loads(do_not_edit_raw or "[]"),
            "status": row["status"],
        }
    finally:
        conn.close()

    routed_skills = []
    try:
        from uniskill.router import route_skills_for_task
        routed_skills = route_skills_for_task(f"{task_info['title']} {task_info['description']}", top_k=3)
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        logger.warning("Skill routing unavailable for %s: %s", task_id, exc)

    memory_hits = []
    try:
        from uniforge.memory_routing import open_project_memory_engine

        mem = open_project_memory_engine(repo_root, register_if_missing=True)
        try:
            if hasattr(mem, "recall"):
                memory_hits = mem.recall(
                    task_info["title"],
                    project_scope=repo_root.name,
                    top_k=3,
                )
        finally:
            mem.close()
    except (ImportError, OSError, sqlite3.Error, RuntimeError, ValueError) as exc:
        logger.warning("Project-scoped UniMemory recall unavailable for %s: %s", task_id, exc)

    deliberation_summary: dict = {}
    plan_gate_dict: Optional[dict] = None
    gate_ok = True
    blocked_reason: Optional[str] = None

    if skip_deliberation:
        deliberation_summary = {"skipped": True, "ratified": True, "score": None}
    else:
        try:
            from councils.deliberation.frontal_lobe import UniCortexFrontalLobe

            frontal_lobe = UniCortexFrontalLobe(repo_root=str(repo_root))
            decision = frontal_lobe.deliberate(
                topic=task_info["title"],
                spec_or_code=task_info["description"],
            )
            plan_gate = frontal_lobe.gate_plan_execution(
                topic=task_info["title"],
                plan_text=task_info["description"],
            )
            plan_gate_dict = plan_gate.model_dump()
            gate_ok = bool(plan_gate.passed)
            if not gate_ok:
                blocked_reason = "PLAN_GATE_BELOW_9_5"
            deliberation_summary = {
                "ratified": getattr(decision, "is_ratified", True),
                "score": getattr(decision, "overall_consensus_score", None),
                "plan_gate_score_10": plan_gate.final_score_10,
                "plan_gate_passed": plan_gate.passed,
            }
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            logger.warning("Frontal lobe deliberation unavailable for %s: %s", task_id, exc)

    cgroup_parent = None
    try:
        from uniexec.runtime import discover_delegated_cgroup_parent
        cgroup_parent = discover_delegated_cgroup_parent()
    except (ImportError, OSError, RuntimeError) as exc:
        logger.warning("Cgroup parent discovery unavailable for %s: %s", task_id, exc)

    prompt_memory: dict = {
        "global_dna": [],
        "project_rejected_pivots": [],
        "project_approved_plans": [],
        "project_timeline": [],
        "subagent_archetypes": [],
    }
    try:
        from uniforge.unimemory_prompt_sync import recall_two_tier

        prompt_memory = recall_two_tier(task_info["title"], repo_root, limit_per_tier=5)
    except (ImportError, OSError, sqlite3.Error, RuntimeError, ValueError) as exc:
        logger.warning("Two-tier PromptMemoryStore recall unavailable for %s: %s", task_id, exc)

    return {
        "ok": gate_ok,
        "blocked_reason": blocked_reason,
        "contract_version": "uniforge-antigravity-handoff-v1",
        "task": task_info,
        "routed_skills": routed_skills,
        "memory_hits": memory_hits,
        "prompt_memory": prompt_memory,
        "deliberation": deliberation_summary,
        "plan_gate": plan_gate_dict,
        "uniexec": {"delegated_cgroup_parent": cgroup_parent, "seccomp": "allowlist"},
        "verification_gates": ["univerify", "triad", "uniwatch"],
        "human_approval_required": True,
    }


def is_stale_task(tid: str, created_str: Optional[str], now_ts: float, stale_after_seconds: int) -> bool:
    """Return True if an IN_PROGRESS task has exceeded its lease age."""
    if stale_after_seconds <= 0:
        return True
    if not created_str:
        return False
    try:
        dt = datetime.strptime(created_str, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        return (now_ts - dt.timestamp()) >= stale_after_seconds
    except ValueError as exc:
        logger.warning("Invalid created_at timestamp %r for task %s: %s", created_str, tid, exc)
        return False


def reclaim_stale_tasks(
    conn_factory: Callable[[], sqlite3.Connection],
    stale_after_seconds: int = 120,
) -> dict:
    """Reclaim expired IN_PROGRESS tasks back to READY and detect deadlocked PENDING tasks."""
    conn = conn_factory()
    reclaimed: List[str] = []
    deadlocked: List[str] = []
    now_ts = time.time()
    try:
        in_prog = conn.execute(
            "SELECT task_id, retry_count, COALESCE(started_at, created_at) AS active_since FROM tasks WHERE level = 'TASK' AND status = 'IN_PROGRESS'"
        ).fetchall()
        for row in in_prog:
            tid = str(row["task_id"])
            if not is_stale_task(tid, row["active_since"], now_ts, stale_after_seconds):
                continue
            next_retry = int(row["retry_count"] or 0) + 1
            conn.execute(
                "UPDATE tasks SET status = 'READY', retry_count = ?, assigned_agent = NULL, "
                "last_error = 'stale lease reclaimed' WHERE task_id = ?",
                (next_retry, tid),
            )
            reclaimed.append(tid)

        pending_rows = conn.execute(
            "SELECT task_id FROM tasks WHERE level = 'TASK' AND status = 'PENDING'"
        ).fetchall()
        for prow in pending_rows:
            tid = str(prow["task_id"])
            failed_dep = conn.execute(
                """
                SELECT COUNT(*) AS cnt FROM task_dependencies d
                JOIN tasks dep ON dep.task_id = d.depends_on_task_id
                WHERE d.task_id = ? AND dep.status IN ('FAILED', 'DEADLOCKED')
                """,
                (tid,),
            ).fetchone()["cnt"]
            if failed_dep > 0:
                conn.execute(
                    "UPDATE tasks SET status = 'DEADLOCKED', last_error = 'blocked by failed dependency' WHERE task_id = ?",
                    (tid,),
                )
                deadlocked.append(tid)

        conn.commit()
    finally:
        conn.close()

    return {"reclaimed": reclaimed, "deadlocked": deadlocked}


def run_autonomous_loop(
    repo_root: Path,
    schedule_next_batch: Callable[..., List[TaskItem]],
    complete_task: Callable[[str], bool],
    fail_task: Callable[[str, str], str],
    worker_fn: Callable[[TaskItem], bool],
    max_workers: int = 4,
    max_cycles: int = 20,
    use_git_checkpoint: bool = True,
) -> dict:
    """Execute scheduled batches with optional Git checkpoint rollback on worker failure."""
    completed_ids: List[str] = []
    failed_ids: List[str] = []
    has_git = use_git_checkpoint and (repo_root / ".git").exists()

    for _ in range(max_cycles):
        batch = schedule_next_batch(max_workers=max_workers, owner_agent="auto-loop")
        if not batch:
            break
        for item in batch:
            checkpoint_ref: Optional[str] = None
            if has_git:
                chk = subprocess.run(
                    ["git", "rev-parse", "HEAD"],
                    cwd=str(repo_root),
                    capture_output=True,
                    text=True,
                    timeout=15,
                    check=False,
                )
                if chk.returncode == 0:
                    checkpoint_ref = chk.stdout.strip()
            ok = False
            err_reason = "worker returned False"
            try:
                ok = bool(worker_fn(item))
            except Exception as exc:
                err_reason = str(exc)
                ok = False

            if ok:
                complete_task(item.task_id)
                completed_ids.append(item.task_id)
            else:
                if checkpoint_ref and item.target_files:
                    tracked_targets = [
                        p for p in item.target_files
                        if (repo_root / p).exists()
                    ]
                    if tracked_targets:
                        subprocess.run(
                            ["git", "checkout", "--", *tracked_targets],
                            cwd=str(repo_root),
                            capture_output=True,
                            timeout=30,
                            check=False,
                        )
                fail_task(item.task_id, reason=err_reason)
                failed_ids.append(item.task_id)

    return {"completed": completed_ids, "failed": failed_ids}


__all__ = [
    "is_stale_task",
    "prepare_antigravity_handoff",
    "reclaim_stale_tasks",
    "run_autonomous_loop",
]
