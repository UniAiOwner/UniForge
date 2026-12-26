from __future__ import annotations

import ast
import json
import logging
import re
import sys
from pathlib import Path
from typing import Any, Optional

import typer
from rich.console import Console
from rich.panel import Panel

from .checkpoints import CheckpointError, create_task_checkpoint, finalize_task_checkpoint, rollback_task_checkpoint
from .db import get_db, resolve_gov_dir
from .models import AgentExecutionPlan
from .path_confinement import (
    PathConfinementError,
    canonical_relative_posix,
    confined_read_text,
    confined_write_text,
    get_root_identity,
    resolve_confined_path,
)
from .reviewer import print_quality_gate_table, review_execution_plan
from .state_machine import claim_task, recover_stale_claims, transition_task

logger = logging.getLogger(__name__)
console = Console()


def _exec_attr(name: str, default: Any) -> Any:
    mod = sys.modules.get("unigov.executor")
    return getattr(mod, name, default) if mod is not None else default

ERROR_SIGNALS = [
    re.compile(r"\b(?:error|ERROR|Error)\b:?"),
    re.compile(r"\b(?:fatal|FATAL|Fatal)\b:?"),
    re.compile(r"\b(?:FAILED|FAIL)\b"),
    re.compile(r"\bTraceback \(most recent call last\):"),
    re.compile(r"\b(?:Exception|AssertionError|NullPointerException|TypeError|ValueError|KeyError|IndexError|AttributeError)\b"),
    re.compile(r"^\s*E\s+.*", re.MULTILINE),
    re.compile(r"FAILED\s+tests/"),
    re.compile(r"\b[\w./\\-]+\.(?:py|kt|java|ts|tsx|rs|go|cpp|c|h):\d+(?::\d+)?"),
    re.compile(r"\bBUILD FAILED\b"),
]


def extract_actionable_error_log(raw_output: str, max_chars: int = 2500) -> str:
    """Intelligently scrapes compiler, test, and runtime failure logs to surface root causes

    instead of blindly truncating the tail of stdout/stderr.
    """
    if not raw_output:
        return ""

    text = raw_output.strip()
    if len(text) <= max_chars:
        return text

    lines = text.splitlines()
    matching_indices: set[int] = set()

    for idx, line in enumerate(lines):
        for pattern in ERROR_SIGNALS:
            if pattern.search(line):
                matching_indices.add(idx)
                break

    if not matching_indices:
        return text[-max_chars:]

    extracted_indices: set[int] = set()
    for idx in matching_indices:
        start = max(0, idx - 3)
        end = min(len(lines), idx + 6)
        for i in range(start, end):
            extracted_indices.add(i)

    sorted_indices = sorted(extracted_indices)
    blocks: list[list[str]] = []
    current_block: list[str] = []
    prev_idx = None

    for i in sorted_indices:
        if prev_idx is not None and i > prev_idx + 1:
            if current_block:
                blocks.append(current_block)
                current_block = []
        current_block.append(lines[i])
        prev_idx = i
    if current_block:
        blocks.append(current_block)

    formatted_blocks = ["\n".join(b) for b in blocks]
    combined = "\n\n--- [Diagnostics Context] ---\n\n".join(formatted_blocks)

    if len(combined) > max_chars:
        return combined[:max_chars] + "\n...[truncated]"
    return combined


def create_git_checkpoint(
    conn,
    task_id: str,
    repo_root: Optional[Path] = None,
    *,
    target_files: Optional[list[str]] = None,
    expected_root_identity: Optional[tuple[int, int]] = None,
) -> str:
    """Creates a task-scoped checkpoint (never uses blanket `git add -A`)."""
    if repo_root is None:
        raise PathConfinementError("repo_root/workspace_root is required for task checkpoint creation (fail-closed)")
    if target_files is None:
        row = conn.execute("SELECT target_files_json FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
        target_files = json.loads(row["target_files_json"] or "[]") if row else []
    return create_task_checkpoint(
        conn,
        task_id,
        target_files,
        repo_root,
        actor="executor",
        expected_root_identity=expected_root_identity,
    )


def rollback_task(
    task_id: str,
    *,
    yes: bool = False,
    conn=None,
    repo_root: Optional[Path] = None,
    checkpoint_id: Optional[str] = None,
) -> dict:
    """Task-scoped, conflict-aware rollback (never uses `git reset --hard` or `git clean -fd`)."""
    own_conn = conn is None
    if own_conn:
        conn = get_db()
    if repo_root is None:
        raise PathConfinementError("repo_root/workspace_root is required for task rollback (fail-closed)")

    if not yes and not _exec_attr("typer", typer).confirm("Roll back only task-owned files to the verified task checkpoint?"):
        console.print("[yellow]Rollback aborted.[/yellow]")
        return {"task_id": task_id, "checkpoint": checkpoint_id, "status": "ABORTED", "rolled_back": False}

    res = rollback_task_checkpoint(
        conn,
        task_id,
        repo_root,
        checkpoint_id=checkpoint_id,
        actor="rollback",
    )
    console.print(f"[bold green]Rolled back '{task_id}' to {res['checkpoint']}. Status reset to READY.[/bold green]")
    return res


def pick_next_ready_task(agent_id: str = "executor", lease_seconds: int = 1800) -> None:
    conn = get_db()
    try:
        repo_root = resolve_gov_dir(Path.cwd()).parent
    except Exception:
        repo_root = Path.cwd().resolve()

    recover_stale_claims(conn, actor="recovery")

    orphaned = conn.execute(
        """
        SELECT task_id FROM tasks
        WHERE level = 'TASK'
          AND status = 'IN_PROGRESS'
          AND (claimed_by IS NULL OR claimed_by = '')
          AND lease_expires_at IS NULL
        """
    ).fetchall()
    for row in orphaned:
        transition_task(
            conn,
            row["task_id"],
            "READY",
            actor="recovery",
            reason="Recovered unleased orphaned IN_PROGRESS task back to READY",
            require_evidence=False,
        )

    from .invariants import apply_topological_phase_locks
    apply_topological_phase_locks(conn)
    vision = conn.execute("SELECT * FROM project_vision WHERE id = 1").fetchone()
    task = conn.execute(
        "SELECT * FROM tasks WHERE level = 'TASK' AND status = 'READY' ORDER BY rowid ASC LIMIT 1"
    ).fetchone()

    if not task:
        console.print("[yellow]No READY atomic tasks available. Check dependencies or ingest docs.[/yellow]")
        return

    claim_task(
        conn,
        task["task_id"],
        agent_id=agent_id,
        lease_seconds=lease_seconds,
    )

    chk_id: Optional[str] = None
    try:
        chk_id = create_git_checkpoint(conn, task["task_id"], repo_root=repo_root)
    except (CheckpointError, PathConfinementError) as exc:
        logger.debug("Skipping task checkpoint for %s: %s", task["task_id"], exc)

    transition_task(
        conn,
        task["task_id"],
        "IN_PROGRESS",
        actor=agent_id,
        reason="Picked READY atomic task",
        require_evidence=False,
        checkpoint_id=chk_id,
    )

    bundle = (
        f"PROJECT: {vision['project_name']}\n"
        f"CONSTRAINTS: {vision['hard_constraints_json']}\n"
        f"TASK ID: {task['task_id']} — {task['title']}\n"
        f"CLAIMED BY: {agent_id}\n"
        f"CHECKPOINT: {chk_id or 'None'}\n"
        f"SPECIFICATION: {task['description']}\n"
        f"TARGET FILES: {task['target_files_json']}\n"
        f"VERIFY CMD: {task['verify_cmd'] or 'None'}"
    )
    console.print(Panel(bundle, title="Zero-Noise Context Bundle (Status -> IN_PROGRESS)", border_style="cyan"))


def _check_balanced_brackets(file_path: Path, code: str) -> None:
    stack = []
    pairs = {")": "(", "}": "{", "]": "["}
    opening = set(pairs.values())
    closing = set(pairs.keys())

    in_single_str = False
    in_double_str = False
    in_backtick = False
    in_line_comment = False
    in_block_comment = False

    i = 0
    n = len(code)
    line = 1

    while i < n:
        c = code[i]
        if c == "\n":
            line += 1
            in_line_comment = False
            i += 1
            continue

        if in_line_comment:
            i += 1
            continue

        if in_block_comment:
            if c == "*" and i + 1 < n and code[i + 1] == "/":
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue

        if in_single_str:
            if c == "\\":
                i += 2
                continue
            if c == "'":
                in_single_str = False
            i += 1
            continue

        if in_double_str:
            if c == "\\":
                i += 2
                continue
            if c == '"':
                in_double_str = False
            i += 1
            continue

        if in_backtick:
            if c == "\\":
                i += 2
                continue
            if c == "`":
                in_backtick = False
            i += 1
            continue

        # Comments
        if c == "/" and i + 1 < n:
            next_c = code[i + 1]
            if next_c == "/":
                in_line_comment = True
                i += 2
                continue
            elif next_c == "*":
                in_block_comment = True
                i += 2
                continue

        # Strings
        if c == '"':
            in_double_str = True
            i += 1
            continue
        elif c == "'":
            in_single_str = True
            i += 1
            continue
        elif c == "`":
            in_backtick = True
            i += 1
            continue

        # Brackets
        if c in opening:
            stack.append((c, line))
        elif c in closing:
            expected = pairs[c]
            if not stack:
                raise ValueError(f"Unmatched closing '{c}' at line {line} in '{file_path}'")
            last_op, op_line = stack.pop()
            if last_op != expected:
                raise ValueError(
                    f"Mismatched bracket in '{file_path}': expected closing for '{last_op}' (opened at line {op_line}), got '{c}' at line {line}"
                )

        i += 1

    if stack:
        unclosed, op_line = stack[-1]
        raise ValueError(f"Unclosed bracket '{unclosed}' opened at line {op_line} in '{file_path}'")


def validate_code_syntax(file_path: Path, code: str) -> None:
    """Pre-validates modified code syntax before saving to disk to prevent corrupting files."""
    suffix = file_path.suffix.lower()

    if suffix == ".py":
        try:
            ast.parse(code, filename=str(file_path))
        except SyntaxError as e:
            raise ValueError(f"AST Syntax Validation Error in '{file_path}': Line {e.lineno}: {e.msg}") from e

    elif suffix == ".json":
        try:
            json.loads(code)
        except Exception as e:
            raise ValueError(f"JSON Syntax Validation Error in '{file_path}': {e}") from e

    elif suffix in {".kt", ".java", ".ts", ".tsx", ".js", ".rs", ".go", ".c", ".cpp", ".h"}:
        _check_balanced_brackets(file_path, code)


def is_test_file_path(file_path: str | Path) -> bool:
    """Checks whether a path belongs to a test suite."""
    norm = str(file_path).replace("\\", "/")
    stem = Path(norm).stem
    return (
        norm.startswith("tests/")
        or "/tests/" in norm
        or "/test/" in norm
        or stem.startswith("test_")
        or stem.endswith("_test")
        or stem.endswith("Test")
    )


def _apply_surgical_patches(
    patches,
    locked_test_cage: bool = False,
    workspace_root: Path | None = None,
    expected_root_identity: tuple[int, int] | None = None,
) -> None:
    if workspace_root is None:
        raise PathConfinementError("workspace_root is required for surgical patch execution (fail-closed)")

    root_identity = (
        expected_root_identity
        if expected_root_identity is not None
        else get_root_identity(workspace_root)
    )

    resolved_targets: list[tuple[object, Path, str]] = []
    for patch in patches:
        canonical_target = resolve_confined_path(
            patch.file_path,
            workspace_root,
            allow_internal=False,
            require_exists=False,
            reject_hardlinks=True,
            expected_root_identity=root_identity,
        )
        canonical_rel = canonical_relative_posix(
            canonical_target,
            workspace_root,
            allow_internal=False,
            expected_root_identity=root_identity,
        )
        if locked_test_cage and is_test_file_path(canonical_rel):
            raise PermissionError(
                f"LOCKED TEST CAGE VIOLATION: Patch on '{patch.file_path}' (canonical: '{canonical_rel}') blocked! "
                "Tests are strictly write-locked during self-healing repair."
            )
        resolved_targets.append((patch, canonical_target, canonical_rel))

    staged_writes: dict[Path, str] = {}

    for patch, p, _canonical_rel in resolved_targets:
        if patch.is_new_file:
            if patch.new_file_content is None:
                raise ValueError(f"Patch for new file '{patch.file_path}' missing new_file_content.")
            staged_writes[p] = patch.new_file_content
            continue

        if p in staged_writes:
            content = staged_writes[p]
        else:
            content = confined_read_text(
                p,
                workspace_root,
                allow_internal=False,
                reject_hardlinks=True,
                expected_root_identity=root_identity,
            )
        for idx, block in enumerate(patch.edits, 1):
            count = content.count(block.search)
            if count == 1:
                content = content.replace(block.search, block.replace, 1)
                continue
            if count > 1:
                raise ValueError(f"Block #{idx} SEARCH snippet matched {count} times in '{patch.file_path}'. Needs more context.")

            # Resilient fallback: Try line-by-line whitespace-trimmed match
            search_lines = [" ".join(line.split()) for line in block.search.splitlines() if line.strip()]
            if not search_lines:
                raise ValueError(f"Block #{idx} SEARCH snippet is empty.")

            file_lines = content.splitlines(keepends=True)
            matched_indices = []
            for i in range(len(file_lines) - len(search_lines) + 1):
                window = [" ".join(file_lines[i + k].split()) for k in range(len(search_lines))]
                if window == search_lines:
                    matched_indices.append(i)

            if len(matched_indices) == 1:
                start_i = matched_indices[0]
                end_i = start_i + len(search_lines)
                new_lines = block.replace.splitlines(keepends=True)
                file_lines[start_i:end_i] = new_lines
                content = "".join(file_lines)
            elif len(matched_indices) > 1:
                raise ValueError(f"Block #{idx} SEARCH snippet matched {len(matched_indices)} times after whitespace normalization in '{patch.file_path}'. Needs more context.")
            else:
                raise ValueError(f"Block #{idx} SEARCH snippet not found in '{patch.file_path}'. Aborting write.")

        staged_writes[p] = content

    # Phase 2 AST Pre-validation: Verify syntax for ALL files before touching disk
    for path_obj, final_text in staged_writes.items():
        validate_code_syntax(path_obj, final_text)

    for path_obj, final_text in staged_writes.items():
        confined_write_text(
            path_obj,
            final_text,
            workspace_root,
            allow_internal=False,
            create_parents=True,
            reject_hardlinks=True,
            expected_root_identity=root_identity,
        )
        console.print(f"[green]Patched:[/green] {path_obj.as_posix()}")


def _preview_and_apply_plan(
    conn,
    task_id: str,
    plan: AgentExecutionPlan,
    locked_test_cage: bool = False,
    workspace_root: Path | None = None,
    expected_root_identity: tuple[int, int] | None = None,
) -> bool:
    console.print(Panel(f"[bold]Agent Reasoning:[/bold]\n{plan.reasoning}", title=f"Surgical Proposal: {task_id}"))

    locked_identity = expected_root_identity
    if locked_identity is None and workspace_root is not None:
        try:
            locked_identity = get_root_identity(workspace_root)
        except PathConfinementError:
            locked_identity = None

    # Automated Quality Gate Review (Path Confinement, Law-000, Secrets, ACC-001, Baseline Tripwire, Checker Integrity)
    gate_res = review_execution_plan(
        plan,
        conn=conn,
        require_baseline_check=True,
        workspace_root=workspace_root,
        expected_root_identity=locked_identity,
    )
    print_quality_gate_table(gate_res)

    if not gate_res.passed:
        console.print("[bold red]Pre-Apply Quality Gate FAILED (policy violation or checker failure). Patch application blocked.[/bold red]")
        return False

    for patch in plan.patches:
        console.print(f"\n[bold yellow]File:[/bold yellow] {patch.file_path} — [italic]{patch.explanation}[/italic]")
        if patch.is_new_file:
            preview = (patch.new_file_content or "")[:1200]
            console.print(Panel(preview, title="NEW FILE", border_style="green"))
        else:
            for idx, b in enumerate(patch.edits, 1):
                diff_view = f"[red]<<<<<<< SEARCH[/red]\n{b.search}\n[yellow]=======[/yellow]\n{b.replace}\n[green]>>>>>>> REPLACE[/green]"
                console.print(Panel(diff_view, title=f"Hunk #{idx}", border_style="blue"))

    if not _exec_attr("typer", typer).confirm("\nApprove and apply these surgical patches?"):
        console.print("[yellow]Discarded by user. Disk untouched.[/yellow]")
        return False

    if workspace_root is None:
        console.print("[bold red]Patch Validation Failed:[/bold red] workspace_root is required (fail-closed)")
        return False

    patch_targets = [p.file_path for p in plan.patches]
    try:
        tag = create_git_checkpoint(
            conn,
            task_id,
            repo_root=workspace_root,
            target_files=patch_targets,
            expected_root_identity=locked_identity,
        )
    except Exception as exc:
        console.print(f"[bold red]Checkpoint Creation Failed:[/bold red] {exc}")
        return False
    if tag:
        console.print(f"[cyan]Task Checkpoint Created:[/cyan] {tag}")

    try:
        _apply_surgical_patches(
            plan.patches,
            locked_test_cage=locked_test_cage,
            workspace_root=workspace_root,
            expected_root_identity=locked_identity,
        )
        if tag:
            finalize_task_checkpoint(
                conn,
                tag,
                workspace_root,
                expected_root_identity=locked_identity,
            )
    except Exception as exc:
        console.print(f"[bold red]Patch Validation Failed:[/bold red] {exc}")
        return False

    transition_task(
        conn,
        task_id,
        "IN_PROGRESS",
        actor="executor",
        reason=f"Applied {len(plan.patches)} confined patch(es)",
        checkpoint_id=tag or None,
        require_evidence=False,
    )
    return True


