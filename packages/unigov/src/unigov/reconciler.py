"""UniGov workspace reality reconciler, ghost-file purger, and state recovery."""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import time
from pathlib import Path
from typing import List, Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .constants import is_code_file, normalize_posix_path
from .llm import generate_structured
from .models import ReconciliationSummary, TaskReconciliationResult
from .reconciler_discovery import (
    IGNORED_DIRS,
    check_tier1_deterministic_completion,
    extract_code_excerpts,
    find_candidate_files,
)

__all__ = [
    "IGNORED_DIRS",
    "cascade_task_completions",
    "check_tier1_deterministic_completion",
    "extract_code_excerpts",
    "find_candidate_files",
    "purge_ghost_files",
    "reconcile_orphan_files",
    "reconcile_project",
    "reconcile_single_task",
    "recover_workspace_state",
]

logger = logging.getLogger(__name__)
console = Console()


def purge_ghost_files(conn: sqlite3.Connection, root_dir: Path = Path(".")) -> List[str]:
    """Scans all tasks in the DAG, normalizes target file paths, and purges any ghost
    (non-existent or deleted) files from target_files_json to prevent index inflation.
    Returns list of purged ghost file paths formatted as 'task_id: file_path'.
    """
    tasks = conn.execute("SELECT task_id, target_files_json FROM tasks WHERE target_files_json IS NOT NULL").fetchall()
    purged: List[str] = []

    with conn:
        for t in tasks:
            tid = t["task_id"]
            raw_text = (t["target_files_json"] or "").strip()
            try:
                raw_files = json.loads(raw_text) if raw_text else []
            except json.JSONDecodeError:
                raw_files = []
            if not raw_files:
                continue

            cleaned_files: List[str] = []
            seen = set()

            for f in raw_files:
                norm = normalize_posix_path(f)
                if not norm or norm in seen:
                    continue
                p = root_dir / norm
                if p.exists() and p.is_file():
                    cleaned_files.append(norm)
                    seen.add(norm)
                else:
                    purged.append(f"{tid}: {norm}")

            if len(cleaned_files) != len(raw_files) or cleaned_files != raw_files:
                conn.execute(
                    "UPDATE tasks SET target_files_json = ? WHERE task_id = ?",
                    (json.dumps(cleaned_files), tid),
                )

    return purged


def reconcile_orphan_files(
    conn: sqlite3.Connection,
    root_dir: Path = Path("."),
    timeout_seconds: float = 30.0,
) -> List[str]:
    """Identifies physical code files in the workspace that are not tracked in the DAG,
    and binds them into the baseline subsystems registry so that DAG coverage remains 100.0%.
    Returns list of newly registered file paths.
    """
    from .baseline import classify_source_file, load_unigovernor_ignores, should_ignore_path

    ignore_patterns = load_unigovernor_ignores(root_dir)
    deadline = time.monotonic() + timeout_seconds if timeout_seconds > 0 else float("inf")

    tasks = conn.execute("SELECT target_files_json FROM tasks").fetchall()
    tracked = set()
    for t in tasks:
        for f in json.loads(t["target_files_json"] or "[]"):
            tracked.add(normalize_posix_path(f))

    newly_registered: List[str] = []
    subsystem_additions: dict[str, list[str]] = {}
    timed_out = False

    for dirpath, dirnames, filenames in os.walk(root_dir, topdown=True):
        if time.monotonic() > deadline:
            timed_out = True
            break

        cur_dir = Path(dirpath)
        pruned: list[str] = []
        for d in dirnames:
            if d in IGNORED_DIRS:
                continue
            rel_dir = (cur_dir / d).relative_to(root_dir)
            if should_ignore_path(rel_dir, ignore_patterns):
                continue
            pruned.append(d)
        dirnames[:] = pruned

        for fname in filenames:
            if time.monotonic() > deadline:
                timed_out = True
                break
            p = cur_dir / fname
            if not is_code_file(p):
                continue
            rel_path = p.relative_to(root_dir)
            if should_ignore_path(rel_path, ignore_patterns):
                continue

            rel_posix = normalize_posix_path(rel_path)
            if rel_posix not in tracked:
                sub_id, _, _ = classify_source_file(rel_posix)
                if sub_id not in subsystem_additions:
                    subsystem_additions[sub_id] = []
                subsystem_additions[sub_id].append(rel_posix)
                newly_registered.append(rel_posix)
        if timed_out:
            break

    if timed_out:
        logger.warning("reconcile_orphan_files timed out after %.1fs; returning partial results.", timeout_seconds)
        console.print(f"[yellow]Orphan scan timeout reached ({timeout_seconds:.0f}s); continuing with partial scan.[/yellow]")

    if newly_registered:
        with conn:
            for sub_id, files in subsystem_additions.items():
                row = conn.execute("SELECT target_files_json FROM tasks WHERE task_id = ?", (sub_id,)).fetchone()
                existing = json.loads(row["target_files_json"] or "[]") if row else []
                combined = sorted(list(set(existing + files)))
                if row:
                    conn.execute(
                        "UPDATE tasks SET target_files_json = ? WHERE task_id = ?",
                        (json.dumps(combined), sub_id),
                    )
                else:
                    _, sub_title, layer = classify_source_file(files[0])
                    conn.execute("""
                        INSERT OR IGNORE INTO tasks (
                            task_id, parent_id, level, layer, title, description,
                            target_files_json, verify_cmd, status, completed_at, is_baseline, subsystem
                        ) VALUES (
                            'M0-BASELINE', NULL, 'MILESTONE', 'L1 DOMAIN', 'Baseline Subsystems', 'Master container for existing baseline subsystems.',
                            '[]', 'echo "Baseline OK"', 'COMPLETED', CURRENT_TIMESTAMP, 1, 'BASELINE'
                        )
                    """)
                    conn.execute(
                        """
                        INSERT INTO tasks (
                            task_id, parent_id, level, layer, title, description,
                            target_files_json, verify_cmd, status, completed_at, is_baseline, subsystem
                        ) VALUES (
                            ?, 'M0-BASELINE', 'MODULE', ?, ?, ?, ?, 'echo "Subsystem Verified"', 'COMPLETED', CURRENT_TIMESTAMP, 1, ?
                        )
                        """,
                        (
                            sub_id,
                            layer,
                            sub_title,
                            f"Subsystem covering {len(combined)} verified production files.",
                            json.dumps(combined),
                            sub_id,
                        ),
                    )

    return newly_registered


def _parse_target_files(raw: Optional[str]) -> List[str]:
    """Parse `target_files_json`, falling back safely for legacy plain-string paths."""
    text = (raw or "").strip()
    if not text:
        return []
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return [text]
    if isinstance(parsed, list):
        return [str(item).strip() for item in parsed if str(item).strip()]
    single = str(parsed).strip()
    return [single] if single else []


def reconcile_single_task(
    conn: sqlite3.Connection,
    task_row: sqlite3.Row,
    root_dir: Path = Path("."),
    model: Optional[str] = None,
    provider: Optional[str] = None,
) -> TaskReconciliationResult:
    task_id = task_row["task_id"]
    title = task_row["title"]
    desc = task_row["description"]
    target_files = _parse_target_files(task_row["target_files_json"])

    if task_row["status"] == "COMPLETED" and target_files:
        existing_targets = [root_dir / tf for tf in target_files if (root_dir / tf).exists()]
        if len(existing_targets) == len(target_files):
            return TaskReconciliationResult(
                task_id=task_id,
                status="COMPLETED",
                matched_files=[c.as_posix() for c in existing_targets],
                evidence=f"Deterministic Verification: Previously completed task with verified physical target files ({', '.join(c.name for c in existing_targets)}).",
                missing_items=[],
            )

    candidates = find_candidate_files(root_dir, target_files, title, desc)
    if not candidates:
        return TaskReconciliationResult(
            task_id=task_id,
            status="MISSING",
            matched_files=[],
            evidence="No matching source files found in the repository.",
            missing_items=target_files or [title],
        )

    tier1_res = check_tier1_deterministic_completion(root_dir, candidates, target_files, title, desc)
    if tier1_res:
        tier1_res.task_id = task_id
        return tier1_res

    code_context = extract_code_excerpts(candidates)
    if not code_context.strip():
        return TaskReconciliationResult(
            task_id=task_id,
            status="MISSING",
            matched_files=[c.as_posix() for c in candidates],
            evidence="Matched files are empty or unreadable.",
            missing_items=target_files or [title],
        )

    prompt = f"""
    You are a Principal Software Auditor verifying whether an engineering task is ALREADY implemented in this codebase.

    TASK DEFINITION:
    - ID: {task_id}
    - Title: {title}
    - Description: {desc}
    - Expected Target Files: {target_files}

    EXISTING CODE EXCERPTS FOUND IN WORKSPACE:
    {code_context}

    EVALUATE STRICTLY BASED ON CODE EVIDENCE:
    1. status: Must be strictly one of:
       - 'COMPLETED' (The domain model, function, DAO, UI component, or logic described is already genuinely present)
       - 'PARTIAL' (Some related files or stubs exist, but core functions/classes are missing)
       - 'MISSING' (The existing files do not satisfy this task)
    2. matched_files: list of relative file paths that satisfy this task.
    3. evidence: concrete, concise explanation naming classes, methods, or entities found.
    4. missing_items: list of things missing if status is PARTIAL or MISSING.
    """

    if provider is None and model is None:
        return TaskReconciliationResult(
            task_id=task_id,
            status="PARTIAL",
            matched_files=[c.as_posix() for c in candidates],
            evidence=(
                "Deterministic, LLM-free scan: candidate files found, but semantic task completion "
                "was not evaluated. Candidate files: "
                f"({', '.join(c.name for c in candidates[:5])}). "
                "Review these files with the host agent, or explicitly pass --provider/--model for an LLM audit."
            ),
            missing_items=["Semantic completion has not been verified."],
        )

    res = generate_structured(
        conn,
        "reconcile",
        prompt,
        TaskReconciliationResult,
        complexity="fast",
        model=model,
        provider=provider,
    )
    res.task_id = task_id
    if not res.matched_files:
        res.matched_files = [c.as_posix() for c in candidates]
    return res


def cascade_task_completions(conn: sqlite3.Connection) -> None:
    """Updates parent modules/milestones and unblocks ready dependent tasks via canonical state machine."""
    from .state_machine import _check_dependencies_completed, rollup_parent_states, transition_task

    children_rows = conn.execute(
        "SELECT task_id FROM tasks WHERE parent_id IS NOT NULL AND status = 'COMPLETED'"
    ).fetchall()
    for ch in children_rows:
        rollup_parent_states(conn, ch["task_id"], actor="reconciler")

    pending_tasks = conn.execute("SELECT task_id FROM tasks WHERE status = 'PENDING' AND level = 'TASK'").fetchall()
    for pt in pending_tasks:
        tid = pt["task_id"]
        if not _check_dependencies_completed(conn, tid):
            transition_task(
                conn,
                tid,
                "READY",
                actor="reconciler",
                reason="All task dependencies completed",
                require_evidence=False,
            )


def recover_workspace_state(conn: sqlite3.Connection, *, actor: str = "reconciler") -> dict:
    """Detects and recovers interrupted claims, verifying runs, and incomplete checkpoints."""
    from .state_machine import recover_stale_claims, transition_task

    recovered_claims = recover_stale_claims(conn, actor=actor)
    aborted_checkpoints = 0
    recovered_verifying: list[str] = []

    with conn:
        cur = conn.execute(
            "UPDATE task_checkpoints SET status = 'ABORTED' WHERE status = 'CREATING'"
        )
        aborted_checkpoints = cur.rowcount

    verifying_rows = conn.execute(
        "SELECT task_id FROM tasks WHERE status = 'VERIFYING'"
    ).fetchall()
    for vr in verifying_rows:
        tid = vr["task_id"]
        passed_run = conn.execute(
            """
            SELECT 1 FROM verification_runs
            WHERE task_id = ? AND status = 'VERIFICATION_PASSED' AND passed = 1 AND exit_code = 0
            LIMIT 1
            """,
            (tid,),
        ).fetchone()
        if not passed_run:
            transition_task(
                conn,
                tid,
                "FAILED",
                actor=actor,
                failure_reason="INTERRUPTED_VERIFICATION",
                reason="Recovered interrupted VERIFYING task without passing verification evidence",
                require_evidence=False,
            )
            recovered_verifying.append(tid)

    cascade_task_completions(conn)
    return {
        "recovered_claims": len(recovered_claims),
        "aborted_checkpoints": aborted_checkpoints,
        "recovered_verifying": recovered_verifying,
    }


def reconcile_project(
    conn: sqlite3.Connection,
    root_dir: Path = Path("."),
    model: Optional[str] = None,
    provider: Optional[str] = None,
    auto_apply: bool = False,
    purge_ghosts: bool = True,
    reconcile_orphans: bool = True,
    timeout_seconds: float = 60.0,
) -> ReconciliationSummary:
    """Audits existing workspace files against WBS tasks and reconciles actual implementation state."""
    deadline = time.monotonic() + timeout_seconds if timeout_seconds > 0 else float("inf")

    if purge_ghosts:
        purged = purge_ghost_files(conn, root_dir=root_dir)
        if purged:
            console.print(f"[yellow]Self-Healing:[/yellow] Purged {len(purged)} ghost/deleted file mapping(s) from DAG.")

    if reconcile_orphans:
        remaining_orphan_budget = min(30.0, max(1.0, deadline - time.monotonic())) if timeout_seconds > 0 else 0.0
        newly_bound = reconcile_orphan_files(conn, root_dir=root_dir, timeout_seconds=remaining_orphan_budget)
        if newly_bound:
            console.print(f"[green]Self-Healing:[/green] Automatically bound {len(newly_bound)} orphan file(s) into baseline subsystems.")

    tasks = conn.execute("SELECT * FROM tasks WHERE level = 'TASK' ORDER BY rowid ASC").fetchall()
    if not tasks:
        console.print("[yellow]No leaf TASK items found in the workspace governance database.[/yellow]")
        return ReconciliationSummary(total_tasks=0, completed_tasks=0, partial_tasks=0, missing_tasks=0, results=[])

    console.print(f"[cyan]Auditing codebase reality across {len(tasks)} task(s)...[/cyan]")
    results: List[TaskReconciliationResult] = []

    for idx, t in enumerate(tasks, 1):
        if time.monotonic() > deadline:
            console.print(
                f"[yellow]Reconciliation timeout reached ({timeout_seconds:.0f}s) after {idx - 1}/{len(tasks)} task(s); stopping early.[/yellow]"
            )
            break
        console.print(f" • [{idx}/{len(tasks)}] Evaluating [bold cyan]{t['task_id']}[/bold cyan]: {t['title']}...")
        res = reconcile_single_task(conn, t, root_dir=root_dir, model=model, provider=provider)
        results.append(res)

    completed_cnt = sum(1 for r in results if r.status == "COMPLETED")
    partial_cnt = sum(1 for r in results if r.status == "PARTIAL")
    missing_cnt = sum(1 for r in results if r.status == "MISSING")

    table = Table(title="Autonomous Codebase Reality Reconciliation", border_style="cyan")
    table.add_column("Task ID", style="bold cyan")
    table.add_column("Level / Title", style="white")
    table.add_column("Status", style="bold")
    table.add_column("Evidence & Matched Files", style="dim")

    for r in results:
        t_row = conn.execute("SELECT title, level FROM tasks WHERE task_id = ?", (r.task_id,)).fetchone()
        color = "green" if r.status == "COMPLETED" else ("yellow" if r.status == "PARTIAL" else "red")
        files_str = ", ".join(Path(f).name for f in r.matched_files[:2])
        ev_summary = f"{r.evidence}"
        if files_str:
            ev_summary += f" [cyan]({files_str})[/cyan]"
        table.add_row(
            r.task_id,
            f"({t_row['level']}) {t_row['title']}",
            f"[{color}]{r.status}[/{color}]",
            ev_summary,
        )

    console.print(table)

    pct = round((completed_cnt / len(tasks)) * 100, 1) if tasks else 0
    summary_panel = Panel(
        f"[bold]Total Tasks Analyzed:[/bold] {len(tasks)}\n"
        f"• [green]Already Implemented & Completed:[/green] {completed_cnt} ({pct}%)\n"
        f"• [yellow]Partially Implemented (Gaps):[/yellow] {partial_cnt}\n"
        f"• [red]Missing / Remaining To Build:[/red] {missing_cnt}\n",
        title="Project Reality Reconciliation Summary",
        border_style="green" if missing_cnt == 0 else "yellow",
    )
    console.print(summary_panel)

    if not auto_apply:
        if not typer.confirm("Apply these reconciled reality statuses to the workspace governance database?", default=True):
            console.print("[yellow]Reconciliation changes skipped by user.[/yellow]")
            return ReconciliationSummary(
                total_tasks=len(tasks),
                completed_tasks=completed_cnt,
                partial_tasks=partial_cnt,
                missing_tasks=missing_cnt,
                results=results,
            )

    from .state_machine import IllegalTransitionError, transition_task

    with conn:
        for r in results:
            if r.status == "COMPLETED":
                conn.execute(
                    "INSERT INTO audit_logs (task_id, check_type, passed, output_snippet) VALUES (?, 'RECONCILE_OBSERVATION', 1, ?)",
                    (
                        r.task_id,
                        f"Heuristic match observed (verification still required): {r.evidence}",
                    ),
                )
            elif r.status == "PARTIAL":
                conn.execute(
                    "INSERT INTO audit_logs (task_id, check_type, passed, output_snippet) VALUES (?, 'RECONCILE_OBSERVATION', 1, ?)",
                    (r.task_id, f"Partial implementation observed: {r.evidence}"),
                )
                row = conn.execute("SELECT status FROM tasks WHERE task_id = ?", (r.task_id,)).fetchone()
                if row and row["status"] in ("READY", "FAILED"):
                    try:
                        transition_task(
                            conn,
                            r.task_id,
                            "IN_PROGRESS",
                            actor="reconciler",
                            reason="Partial implementation observed during reconciliation",
                            require_evidence=False,
                        )
                    except IllegalTransitionError as exc:
                        logger.debug("Skipping illegal IN_PROGRESS transition for %s: %s", r.task_id, exc)
        cascade_task_completions(conn)
        from .invariants import apply_topological_phase_locks

        apply_topological_phase_locks(conn)

    console.print("[bold green]Success:[/bold green] Workspace governance state synchronized with codebase reality.")
    return ReconciliationSummary(
        total_tasks=len(tasks),
        completed_tasks=completed_cnt,
        partial_tasks=partial_cnt,
        missing_tasks=missing_cnt,
        results=results,
    )
