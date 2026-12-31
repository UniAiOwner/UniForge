from __future__ import annotations
import hashlib
import json
import logging
import sys
import uuid
from pathlib import Path
from typing import Any, Optional
import typer
from rich.console import Console
from rich.panel import Panel
from .db import compute_task_revision, get_db
from .state_machine import evaluate_and_unlock_dependents, rollup_parent_states, transition_task


from .executor_patching import extract_actionable_error_log
from .executor_sandbox import (
    SandboxUnavailableError,
    _capture_git_head,
    _classify_and_build_sandbox_source,
    _compute_working_tree_sha256,
    _parse_safe_verify_argv,
    _record_verification_failure,
    _run_verify_in_sandbox,
    _run_verify_with_univerify,
    _utc_now_iso,
)

logger = logging.getLogger(__name__)
console = Console()


def _exec_attr(name: str, default: Any) -> Any:
    mod = sys.modules.get("unigov.executor")
    return getattr(mod, name, default) if mod is not None else default


def _record_verification_outcome(
    work_root: Path,
    *,
    skill_id: str,
    passed: bool,
    source_check: str,
    detail: str,
    file_path: str = "",
    error_message: str = "",
) -> None:
    """Record repo-local telemetry (.unigov/state.db) and failure episodes (.unigov/learning)."""
    try:
        from unigov.db import resolve_gov_dir
        from unigov.reflexive_learner import ErrorCategory, ReflexiveLearner
        from uniskill.learning_telemetry import SkillOutcomeType, record_skill_outcome

        if not (work_root / ".unigov").is_dir():
            return
        gov_dir = resolve_gov_dir(work_root)
        state_db = gov_dir / "state.db"
        outcome = SkillOutcomeType.APPLIED_CLEAN if passed else SkillOutcomeType.REGRESSED
        record_skill_outcome(
            state_db,
            skill_id=skill_id or "unigov:executor_verify",
            outcome=outcome,
            source_check=source_check,
            detail=detail,
        )
        if not passed:
            rl = ReflexiveLearner(storage_dir=gov_dir / "learning")
            rl.record_failure(
                ErrorCategory.TEST_ASSERTION_FAILURE,
                file_path or str(work_root),
                error_message or detail,
            )
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        logger.warning("Repo-local verification outcome recording failed: %s", exc)

def verify_and_unlock(
    task_id: str,
    auto_fix: bool = False,
    strict_cage: bool = True,
    max_retries: int = 2,
    model: Optional[str] = None,
    provider: Optional[str] = None,
    use_univerify: Optional[bool] = None,
    auto_next: bool = False,
    max_consecutive_auto: int = 2,
    _auto_depth: int = 0,
    *,
    conn=None,
    repo_root: Optional[Path] = None,
    univerify_adapter: Any = None,
) -> None:
    if conn is None:
        conn = get_db()
    work_root = (repo_root or Path(".")).resolve()
    task = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
    if not task:
        console.print(f"[bold red]Error:[/bold red] Task '{task_id}' not found.")
        raise typer.Exit(1)

    if task["status"] == "FAILED":
        transition_task(
            conn,
            task_id,
            "READY",
            actor="verifier",
            expected_revision=compute_task_revision(task),
            reason="Recovering FAILED task for re-verification",
            require_evidence=False,
        )

    for attempt in range(max_retries + 1):
        task = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
        task_revision = compute_task_revision(task)
        started_at = _utc_now_iso()
        run_id = f"vr-{task_id}-{uuid.uuid4().hex[:12]}"
        transition_task(
            conn,
            task_id,
            "VERIFYING",
            actor="verifier",
            expected_revision=task_revision,
            reason=f"Verification run {run_id} started",
            require_evidence=False,
        )

        target_files = json.loads(task["target_files_json"] or "[]")
        git_before = _capture_git_head(work_root)
        wt_before = _compute_working_tree_sha256(work_root, target_files)

        missing = [
            f for f in target_files
            if not ((work_root / f).exists() if not Path(f).is_absolute() else Path(f).exists())
        ]
        if missing:
            err_msg = f"Missing target files: {missing}"
            console.print(f"[bold red]Gate 1 Failed:[/bold red] {err_msg}")
            if auto_fix and attempt < max_retries:
                agent_fn = _exec_attr("execute_task_with_agent", None)
                if agent_fn and agent_fn(task_id, error_feedback=err_msg, model=model, provider=provider):
                    continue
            _record_verification_failure(
                conn,
                run_id=run_id,
                task_id=task_id,
                task_revision=task_revision,
                command_executed=task["verify_cmd"],
                exit_code=None,
                status="VERIFICATION_FAILED",
                output_text=err_msg,
                git_before=git_before,
                git_after=git_before,
                wt_before=wt_before,
                wt_after=wt_before,
                started_at=started_at,
            )
            _record_verification_outcome(
                work_root,
                skill_id="unigov:executor_verify",
                passed=False,
                source_check=f"executor_verify:{task_id}",
                detail=err_msg,
                file_path=target_files[0] if target_files else "",
                error_message=err_msg,
            )
            raise typer.Exit(1)

        verify_cmd = task["verify_cmd"]
        if verify_cmd is None:
            err_msg = "Missing verify_cmd: task cannot be completed without verification evidence"
            console.print(f"[bold red]Gate 2 Failed:[/bold red] {err_msg}")
            _record_verification_failure(
                conn,
                run_id=run_id,
                task_id=task_id,
                task_revision=task_revision,
                command_executed=None,
                exit_code=None,
                status="MISSING_COMMAND",
                output_text=err_msg,
                git_before=git_before,
                git_after=git_before,
                wt_before=wt_before,
                wt_after=wt_before,
                started_at=started_at,
            )
            raise typer.Exit(1)

        if not verify_cmd.strip():
            err_msg = "Invalid empty verify_cmd: task cannot be completed without a valid command"
            console.print(f"[bold red]Gate 2 Failed:[/bold red] {err_msg}")
            _record_verification_failure(
                conn,
                run_id=run_id,
                task_id=task_id,
                task_revision=task_revision,
                command_executed=verify_cmd,
                exit_code=None,
                status="INVALID_COMMAND",
                output_text=err_msg,
                git_before=git_before,
                git_after=git_before,
                wt_before=wt_before,
                wt_after=wt_before,
                started_at=started_at,
            )
            raise typer.Exit(1)

        from .tia import get_targeted_verification_command
        targeted_cmd = get_targeted_verification_command(work_root, target_files, fallback_cmd=verify_cmd)
        exec_cmd = targeted_cmd if targeted_cmd else verify_cmd
        univerify_enabled = True if use_univerify is None else bool(use_univerify)
        try:
            argv = _parse_safe_verify_argv(exec_cmd)
            classification, _ = _classify_and_build_sandbox_source(
                argv, work_root, allow_pytest=univerify_enabled
            )
        except ValueError as exc:
            err_msg = f"Invalid verification command '{exec_cmd}': {exc}"
            console.print(f"[bold red]Gate 2 Failed:[/bold red] {err_msg}")
            _record_verification_failure(
                conn,
                run_id=run_id,
                task_id=task_id,
                task_revision=task_revision,
                command_executed=exec_cmd,
                exit_code=None,
                status="INVALID_COMMAND",
                output_text=err_msg,
                git_before=git_before,
                git_after=git_before,
                wt_before=wt_before,
                wt_after=wt_before,
                workspace_sha256=wt_before,
                started_at=started_at,
            )
            raise typer.Exit(1)

        with conn:
            conn.execute(
                """
                INSERT INTO verification_runs (
                    run_id, task_id, task_revision, command_executed, status, passed,
                    git_revision_before, working_tree_sha256_before,
                    command_classification, workspace_sha256, started_at
                ) VALUES (?, ?, ?, ?, 'RUNNING', 0, ?, ?, ?, ?, ?)
                """,
                (run_id, task_id, task_revision, exec_cmd, git_before, wt_before, classification, wt_before, started_at),
            )

        if exec_cmd != verify_cmd:
            console.print(f"[cyan]Smart TIA (Attempt {attempt + 1}):[/cyan] {exec_cmd}")
        elif univerify_enabled:
            console.print(f"[cyan]Running Gate 2 via UniVerify Adapter (Attempt {attempt + 1}):[/cyan] {exec_cmd}")
        else:
            console.print(f"[cyan]Running Gate 2 in Legacy UniExec Sandbox (Attempt {attempt + 1}):[/cyan] {exec_cmd}")

        try:
            if univerify_enabled:
                sb_res = _exec_attr("_run_verify_with_univerify", _run_verify_with_univerify)(
                    task_id=task_id,
                    work_root=work_root,
                    exec_cmd=exec_cmd,
                    classification=classification,
                    adapter=univerify_adapter,
                )
            else:
                sb_res = _exec_attr("_run_verify_in_sandbox", _run_verify_in_sandbox)(argv=argv, work_root=work_root, task_id=task_id)
        except SandboxUnavailableError as exc:
            err_msg = f"Sandbox unavailable: {exc}"
            console.print(f"[bold red]Gate 2 Sandbox Unavailable:[/bold red] {err_msg}")
            _record_verification_failure(
                conn,
                run_id=run_id,
                task_id=task_id,
                task_revision=task_revision,
                command_executed=exec_cmd,
                exit_code=None,
                status="SANDBOX_UNAVAILABLE",
                output_text=err_msg,
                git_before=git_before,
                git_after=_capture_git_head(work_root),
                wt_before=wt_before,
                wt_after=_compute_working_tree_sha256(work_root, target_files),
                command_classification=classification,
                workspace_sha256=wt_before,
                started_at=started_at,
            )
            raise typer.Exit(1)
        except OSError as exc:
            err_msg = f"Verification execution error: {exc}"
            console.print(f"[bold red]Gate 2 Execution Error:[/bold red] {err_msg}")
            _record_verification_failure(
                conn,
                run_id=run_id,
                task_id=task_id,
                task_revision=task_revision,
                command_executed=exec_cmd,
                exit_code=None,
                status="EXECUTION_ERROR",
                output_text=err_msg,
                git_before=git_before,
                git_after=_capture_git_head(work_root),
                wt_before=wt_before,
                wt_after=_compute_working_tree_sha256(work_root, target_files),
                command_classification=classification,
                workspace_sha256=wt_before,
                started_at=started_at,
            )
            raise typer.Exit(1)

        finished_at = _utc_now_iso()
        git_after = _capture_git_head(work_root)
        wt_after = _compute_working_tree_sha256(work_root, target_files)
        full_raw = ((sb_res["stderr"] or "") + "\n" + (sb_res["stdout"] or "")).strip()

        if sb_res["exit_code"] != 0:
            latest_task = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
            latest_rev = compute_task_revision(latest_task) if latest_task else task_revision
            fail_status = "STALE_EVIDENCE" if latest_rev != task_revision else "VERIFICATION_FAILED"
            err_out = extract_actionable_error_log(full_raw)
            console.print(Panel(err_out, title="Gate 2 Failed: Actionable Diagnostics", border_style="red"))
            _record_verification_failure(
                conn,
                run_id=run_id,
                task_id=task_id,
                task_revision=task_revision,
                command_executed=exec_cmd,
                exit_code=sb_res["exit_code"],
                status=fail_status,
                output_text=err_out,
                git_before=git_before,
                git_after=git_after,
                wt_before=wt_before,
                wt_after=wt_after,
                sandbox_backend=sb_res["sandbox_backend"],
                sandbox_profile=sb_res["sandbox_profile"],
                command_classification=sb_res["command_classification"],
                workspace_sha256=wt_before,
                cgroup_parent=sb_res["cgroup_parent"],
                failure_category=sb_res["failure_category"],
                started_at=started_at,
                mark_failed=not (auto_fix and attempt < max_retries),
            )
            if auto_fix and attempt < max_retries:
                console.print(f"[yellow]Triggering Self-Healing Fix ({attempt + 1}/{max_retries})...[/yellow]")
                agent_fn = _exec_attr("execute_task_with_agent", None)
                if agent_fn and agent_fn(task_id, error_feedback=err_out, model=model, provider=provider, locked_test_cage=strict_cage, workspace_root=work_root):
                    continue
            # Record failure in skill empirical reliability & repo-local learning stores
            resolved_sid = "unigov:executor_verify"
            try:
                import sys
                skills_src = str(Path(__file__).resolve().parents[3] / "uniskill" / "src")
                if Path(skills_src).exists() and skills_src not in sys.path:
                    sys.path.insert(0, skills_src)
                from uniskill.registry import record_skill_execution_outcome
                from uniskill.router import route_skills_for_task
                routed = route_skills_for_task(f"{task['title']} {task['description']}", top_k=1)
                if routed and routed[0]["relevance_score"] >= 35.0:
                    resolved_sid = routed[0]["skill_name"]
                    outcome = record_skill_execution_outcome(resolved_sid, passed=False)
                    if outcome["reliability_score"] < 80.0:
                        console.print(f"[bold yellow]⚠️ Skill Reliability Alert:[/bold yellow] {outcome['skill_name']} dropped to {outcome['reliability_score']}%. SOTA upgrade recommended.")
            except (ImportError, OSError, RuntimeError, ValueError) as exc:
                logger.warning("Skill failure outcome recording skipped: %s", exc)
            _record_verification_outcome(
                work_root,
                skill_id=resolved_sid,
                passed=False,
                source_check=f"executor_verify:{task_id}",
                detail=err_out[:300],
                file_path=target_files[0] if target_files else "",
                error_message=err_out[:400],
            )
            raise typer.Exit(1)

        if wt_after != wt_before or git_after != git_before:
            err_msg = "Source state changed during verification run; evidence rejected"
            _record_verification_failure(
                conn,
                run_id=run_id,
                task_id=task_id,
                task_revision=task_revision,
                command_executed=exec_cmd,
                exit_code=sb_res["exit_code"],
                status="VERIFICATION_FAILED",
                output_text=err_msg,
                git_before=git_before,
                git_after=git_after,
                wt_before=wt_before,
                wt_after=wt_after,
                sandbox_backend=sb_res["sandbox_backend"],
                sandbox_profile=sb_res["sandbox_profile"],
                command_classification=sb_res["command_classification"],
                workspace_sha256=wt_before,
                cgroup_parent=sb_res["cgroup_parent"],
                started_at=started_at,
            )
            raise typer.Exit(1)

        fresh_task = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
        if not fresh_task or compute_task_revision(fresh_task) != task_revision:
            err_msg = "Task specification changed during verification; evidence is stale"
            _record_verification_failure(
                conn,
                run_id=run_id,
                task_id=task_id,
                task_revision=task_revision,
                command_executed=exec_cmd,
                exit_code=sb_res["exit_code"],
                status="STALE_EVIDENCE",
                output_text=err_msg,
                git_before=git_before,
                git_after=git_after,
                wt_before=wt_before,
                wt_after=wt_after,
                sandbox_backend=sb_res["sandbox_backend"],
                sandbox_profile=sb_res["sandbox_profile"],
                command_classification=sb_res["command_classification"],
                workspace_sha256=wt_before,
                cgroup_parent=sb_res["cgroup_parent"],
                started_at=started_at,
            )
            raise typer.Exit(1)

        out_sha256 = hashlib.sha256(full_raw.encode("utf-8", errors="replace")).hexdigest()
        with conn:
            conn.execute(
                """
                UPDATE verification_runs
                SET exit_code = 0,
                    status = 'VERIFICATION_PASSED',
                    passed = 1,
                    output_sha256 = ?,
                    output_snippet = ?,
                    git_revision_after = ?,
                    working_tree_sha256_after = ?,
                    sandbox_backend = ?,
                    sandbox_profile = ?,
                    command_classification = ?,
                    workspace_sha256 = ?,
                    cgroup_parent = ?,
                    failure_category = NULL,
                    finished_at = ?
                WHERE run_id = ?
                """,
                (
                    out_sha256,
                    full_raw[:1000],
                    git_after,
                    wt_after,
                    sb_res["sandbox_backend"],
                    sb_res["sandbox_profile"],
                    sb_res["command_classification"],
                    wt_before,
                    sb_res["cgroup_parent"],
                    finished_at,
                    run_id,
                ),
            )
            verified_row = conn.execute(
                """
                SELECT run_id FROM verification_runs
                WHERE run_id = ? AND task_id = ? AND task_revision = ?
                  AND status = 'VERIFICATION_PASSED' AND passed = 1 AND exit_code = 0
                """,
                (run_id, task_id, task_revision),
            ).fetchone()
            if not verified_row:
                raise RuntimeError("Verification evidence validation failed; refusing COMPLETED transition")

            transition_task(
                conn,
                task_id,
                "COMPLETED",
                actor="verifier",
                expected_revision=task_revision,
                evidence_run_id=run_id,
                reason=f"Verification passed (run_id={run_id}, sha256={out_sha256[:16]})",
                require_evidence=True,
            )

            unlocked = evaluate_and_unlock_dependents(conn, task_id, actor="verifier")
            for cand_id in unlocked:
                console.print(f"[green]DAG Unlocked:[/green] {cand_id} is now READY.")

            _rollup_completed_parents(conn, task_id)

        try:
            from .db import resolve_gov_dir
            from .vision_plan_sync import sync_vision_and_plan
            sync_vision_and_plan(conn, resolve_gov_dir(work_root).parent)
        except (ImportError, OSError, RuntimeError) as exc:
            logger.warning("Vision/plan sync after verification skipped: %s", exc)

        console.print(f"[bold green]Task {task_id} VERIFIED & LOCKED![/bold green]")

        try:
            from .next_task_advisor import recommend_next_task

            rec = recommend_next_task(
                conn,
                completed_task_id=task_id,
                workspace_root=work_root,
                unlocked_dependents=unlocked,
                consecutive_auto_count=_auto_depth,
                max_consecutive_auto=max_consecutive_auto,
            )
            if rec.get("has_next"):
                band_title = f"Next Task Advisor [{rec['band']} | {round(rec['confidence_score'] * 100, 1)}%]"
                console.print(Panel(rec["suggested_prompt"], title=band_title, border_style="cyan"))
                if auto_next and rec.get("mode") == "AUTO_EXECUTE" and _auto_depth < max_consecutive_auto:
                    next_id = rec["next_task_id"]
                    agent_fn = _exec_attr("execute_task_with_agent", None)
                    if agent_fn and agent_fn(next_id, model=model, provider=provider, locked_test_cage=strict_cage, workspace_root=work_root):
                        verify_and_unlock(
                            next_id,
                            auto_fix=auto_fix,
                            strict_cage=strict_cage,
                            max_retries=max_retries,
                            model=model,
                            provider=provider,
                            use_univerify=use_univerify,
                            auto_next=auto_next,
                            max_consecutive_auto=max_consecutive_auto,
                            _auto_depth=_auto_depth + 1,
                            conn=conn,
                            repo_root=work_root,
                            univerify_adapter=univerify_adapter,
                        )
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            logger.debug("NextTaskAdvisor skipped: %s", exc)

        # 🧠 Record Empirical Skill Reliability Outcome
        resolved_pass_sid = "unigov:executor_verify"
        try:
            import sys
            skills_src = str(Path(__file__).resolve().parents[3] / "uniskill" / "src")
            if Path(skills_src).exists() and skills_src not in sys.path:
                sys.path.insert(0, skills_src)
            from uniskill.router import route_skills_for_task
            from uniskill.registry import record_skill_execution_outcome
            routed = route_skills_for_task(f"{task['title']} {task['description']}", top_k=1)
            if routed and routed[0]["relevance_score"] >= 35.0:
                resolved_pass_sid = routed[0]["skill_name"]
                outcome = record_skill_execution_outcome(resolved_pass_sid, passed=True)
                console.print(f"[cyan]Skill Reliability Boosted:[/cyan] {outcome['skill_name']} -> {outcome['reliability_score']}% ({outcome['success_count']} passed)")
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            logger.warning("Skill pass outcome recording skipped: %s", exc)
        _record_verification_outcome(
            work_root,
            skill_id=resolved_pass_sid,
            passed=True,
            source_check=f"executor_verify:{task_id}",
            detail=f"run_id={run_id}",
        )

        # 🧠 Governed Learning Proposal Extraction (WP-3 P2: never direct-writes canonical skills)
        try:
            import sys
            skills_src = str(Path(__file__).resolve().parents[3] / "uniskill" / "src")
            if Path(skills_src).exists() and skills_src not in sys.path:
                sys.path.insert(0, skills_src)
            from unigov.db import resolve_gov_dir
            from uniskill.learner import distill_lesson_into_skill

            ok, msg, details = distill_lesson_into_skill(
                work_root,
                state_db_path=resolve_gov_dir(work_root) / "state.db",
                source_component="unigov.executor",
            )
            if ok:
                console.print(
                    f"[cyan]Learning Proposal Submitted:[/cyan] {details.get('proposal_id')} "
                    f"({details.get('status')}, promoted={details.get('promoted')})"
                )
            else:
                logger.debug("Governed learning proposal not created: %s", msg)
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            logger.debug("Governed learning proposal skipped: %s", exc)

        return


def _rollup_completed_parents(conn, task_id: str) -> None:
    """Walk parent_id chain and mark parent MODULE/MILESTONE COMPLETED via canonical state machine."""
    rolled_up = rollup_parent_states(conn, task_id, actor="rollup")
    for parent_id in rolled_up:
        console.print(f"[bold green]Milestone Rolled Up:[/bold green] {parent_id} -> COMPLETED")
