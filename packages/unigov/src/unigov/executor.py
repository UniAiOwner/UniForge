import ast
import hashlib
import json
import logging
import os

logger = logging.getLogger(__name__)
import re
import shlex
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import typer
from rich.console import Console
from rich.panel import Panel

from .checkpoints import (
    create_task_checkpoint,
    finalize_task_checkpoint,
    rollback_task_checkpoint,
)
from .db import compute_task_revision, get_db
from .llm import generate_structured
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
from .state_machine import (
    evaluate_and_unlock_dependents,
    rollup_parent_states,
    transition_task,
)

console = Console()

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

    if not yes and not typer.confirm("Roll back only task-owned files to the verified task checkpoint?"):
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


def pick_next_ready_task() -> None:
    conn = get_db()
    from .invariants import apply_topological_phase_locks
    apply_topological_phase_locks(conn)
    vision = conn.execute("SELECT * FROM project_vision WHERE id = 1").fetchone()
    task = conn.execute("SELECT * FROM tasks WHERE level = 'TASK' AND status = 'READY' LIMIT 1").fetchone()

    if not task:
        console.print("[yellow]No READY atomic tasks available. Check dependencies or ingest docs.[/yellow]")
        return

    transition_task(
        conn,
        task["task_id"],
        "IN_PROGRESS",
        actor="executor",
        reason="Picked READY atomic task",
        require_evidence=False,
    )

    bundle = (
        f"PROJECT: {vision['project_name']}\n"
        f"CONSTRAINTS: {vision['hard_constraints_json']}\n"
        f"TASK ID: {task['task_id']} — {task['title']}\n"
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

    if not typer.confirm("\nApprove and apply these surgical patches?"):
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


def get_unicortex_prime_persona(task_title: str, task_desc: str, task_id: str) -> str:
    """Selects and distills the relevant UniCortex Green Prime cognitive persona for the task."""
    prime_map = {
        "LAYER_1_DOMAIN": ("05_software_architecture", "ENTERPRISE_DDD_PRIME"),
        "LAYER_2_DATA": ("11_database_data", "DATABASE_DATA_PRIME"),
        "LAYER_3_SURFACES": ("56_adaptive_ui_prime", "ADAPTIVE_UI_PRIME"),
        "LAYER_4_SECURITY": ("21_security_appsec", "SECURITY_APPSEC_PRIME"),
        "LAYER_5_INTELLIGENCE": ("18_agentic_ai", "AGENTIC_AI_PRIME"),
    }
    text = f"{task_id} {task_title} {task_desc}".upper()
    selected_dir, selected_name = None, None
    for layer_k, (dir_name, p_name) in prime_map.items():
        if layer_k in text or layer_k.replace("LAYER_", "L").replace("_", " ") in text:
            selected_dir = dir_name
            selected_name = p_name
            break
    if not selected_dir:
        if any(w in text for w in ["DB", "SQL", "ROOM", "DATABASE", "SCHEMA", "STORE", "MIGRATION"]):
            selected_dir, selected_name = "11_database_data", "DATABASE_DATA_PRIME"
        elif any(w in text for w in ["UI", "COMPOSE", "VIEW", "SCREEN", "LAYOUT", "CANVAS", "SURFACE"]):
            selected_dir, selected_name = "56_adaptive_ui_prime", "ADAPTIVE_UI_PRIME"
        elif any(w in text for w in ["AUTH", "SECURITY", "CRYPTO", "TOKEN", "PERMISSION", "GUARD"]):
            selected_dir, selected_name = "21_security_appsec", "SECURITY_APPSEC_PRIME"
        elif any(w in text for w in ["AI", "AGENT", "LLM", "INFERENCE", "BRAIN", "COGNITIVE"]):
            selected_dir, selected_name = "18_agentic_ai", "AGENTIC_AI_PRIME"
        elif any(w in text for w in ["KOTLIN", "ANDROID", "GRADLE", "JETPACK"]):
            selected_dir, selected_name = "06_kotlin_android", "KOTLIN_ANDROID_PRIME"
        elif any(w in text for w in ["PYTHON", "UV", "RUFF", "PYPROJECT"]):
            selected_dir, selected_name = "07_python_engineering", "PYTHON_ENGINEERING_PRIME"
        elif any(w in text for w in ["FORMAL", "VERIFY", "INVARIANT", "SMT", "Z3"]):
            selected_dir, selected_name = "45_formal_verification_prime", "FORMAL_VERIFICATION_PRIME"
        else:
            selected_dir, selected_name = "05_software_architecture", "SOFTWARE_ARCHITECTURE_PRIME"

    primes_base = Path(os.environ.get("UNICORTEX_PRIMES_DIR", str(Path.home() / ".unicortex" / "primes")))
    target_path = primes_base / selected_dir
    if not target_path.exists() and primes_base.exists():
        matches = [d for d in primes_base.iterdir() if d.is_dir() and selected_dir in d.name]
        if matches:
            target_path = matches[0]

    if target_path.exists():
        spec_file = target_path / "PRIME_SPECIFICATION.md"
        if not spec_file.exists():
            spec_file = target_path / "SKILL.md"
        if spec_file.exists():
            lines = [line for line in spec_file.read_text(encoding="utf-8", errors="ignore").splitlines() if line.strip()]
            snippet = "\n".join(lines[:25])
            return f"\n\nUNICORTEX COGNITIVE PERSONA ({selected_name}):\n{snippet}\n"
    return ""


def execute_task_with_agent(
    task_id: str,
    error_feedback: str = "",
    model: Optional[str] = None,
    provider: Optional[str] = None,
    locked_test_cage: bool = False,
    workspace_root: Path | None = None,
) -> bool:
    effective_root = Path(workspace_root) if workspace_root is not None else Path.cwd()
    root_identity = get_root_identity(effective_root)

    conn = get_db()
    task = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
    vision = conn.execute("SELECT * FROM project_vision WHERE id = 1").fetchone()

    if not task:
        console.print(f"[bold red]Error:[/bold red] Task '{task_id}' not found.")
        raise typer.Exit(1)

    target_files = json.loads(task["target_files_json"] or "[]")
    current_files: dict[str, str] = {}
    for f in target_files:
        resolved_f = resolve_confined_path(
            f,
            effective_root,
            allow_internal=False,
            require_exists=False,
            reject_hardlinks=True,
            expected_root_identity=root_identity,
        )
        if resolved_f.exists():
            current_files[f] = confined_read_text(
                resolved_f,
                effective_root,
                allow_internal=False,
                reject_hardlinks=True,
                expected_root_identity=root_identity,
            )
        else:
            current_files[f] = "<NEW_FILE>"

    from .context_bundler import bundle_one_hop_context
    one_hop_context = bundle_one_hop_context(effective_root, target_files)

    # 🧠 UniCortex Green Prime Cognitive Persona Injection
    prime_persona_section = get_unicortex_prime_persona(task["title"], task["description"], task["task_id"])

    # 🧬 Sovereign Skill Injection & Dynamic Elevation Gate via UniSkill Economizer
    skill_blueprint_section = ""
    try:
        import sys
        skills_src = str(Path(__file__).resolve().parents[3] / "uniskill" / "src")
        if Path(skills_src).exists() and skills_src not in sys.path:
            sys.path.insert(0, skills_src)
        from uniskill.router import route_skills_for_task
        from uniskill.economizer import economize_skill

        task_query = f"{task['title']} {task['description']}"
        routed = route_skills_for_task(task_query, top_k=1)
        if routed:
            best_skill = routed[0]
            econ = economize_skill(best_skill["skill_name"], blueprint_only=True)
            if econ and econ.get("content"):
                skill_blueprint_section = (
                    f"\n\nSOVEREIGN 2026 SOTA SKILL BLUEPRINT ({best_skill['skill_name']} - "
                    f"Relevance: {best_skill['relevance_score']}% - Economized: {econ.get('compression_percentage', 0)}% tokens saved):\n"
                    f"{econ['content'][:3500]}\n"
                )
            else:
                skill_p = Path(best_skill["file_path"])
                if skill_p.exists():
                    skill_text = skill_p.read_text(encoding="utf-8", errors="ignore")
                    skill_blueprint_section = f"\n\nSOVEREIGN 2026 SOTA SKILL BLUEPRINT ({best_skill['skill_name']} - Precision: {best_skill['relevance_score']}%):\n{skill_text[:3000]}\n"
    except (ImportError, OSError, RuntimeError, ValueError) as exc:
        logger.debug("Optional skill blueprint injection skipped: %s", exc)

    feedback_section = f"\nPREVIOUS VERIFICATION FAILURE LOG (FIX THIS):\n{error_feedback}\n" if error_feedback else ""
    prompt = f"""
    Implement or fix the following atomic software engineering task while obeying all Locked Constraints.
    RULES:
    - For existing files, set is_new_file=false and provide exact verbatim SEARCH/REPLACE blocks with enough surrounding lines to be unique.
    - Never rewrite an entire existing file; output only minimal surgical edits.
    - For brand-new files, set is_new_file=true and populate new_file_content.

    PROJECT: {vision['project_name']}
    LOCKED CONSTRAINTS: {vision['hard_constraints_json']}
    TASK ID: {task['task_id']} — {task['title']}
    SPECIFICATION: {task['description']}
    {prime_persona_section}
    {skill_blueprint_section}
    {feedback_section}
    CURRENT FILE STATES:
    {json.dumps(current_files)}
    {one_hop_context}
    """

    console.print(f"[cyan]Generating surgical patches for {task_id}...[/cyan]")
    plan = generate_structured(
        conn,
        "execute",
        prompt,
        AgentExecutionPlan,
        complexity="pro",
        model=model,
        provider=provider,
    )
    return _preview_and_apply_plan(
        conn,
        task_id,
        plan,
        locked_test_cage=locked_test_cage,
        workspace_root=effective_root,
        expected_root_identity=root_identity,
    )


_SHELL_META_RE = re.compile(r"(?:&&|\|\||[;|`><\n\r]|\$\()")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_safe_verify_argv(cmd: str) -> list[str]:
    if _SHELL_META_RE.search(cmd):
        raise ValueError("Shell metacharacters and chaining operators are disallowed in verify_cmd")
    argv = shlex.split(cmd)
    if not argv:
        raise ValueError("Verification command parsed to empty argument vector")
    return argv


def _capture_git_head(repo_root: Path) -> Optional[str]:
    proc = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
    )
    return proc.stdout.strip() if proc.returncode == 0 else None


_FINGERPRINT_IGNORE_DIRS = frozenset({
    ".git", ".unigov", "__pycache__", ".pytest_cache", ".ruff_cache",
    ".mypy_cache", ".venv", "venv", "node_modules", "build", ".gradle",
})


def _is_ignored_fingerprint_path(rel_posix: str) -> bool:
    parts = set(Path(rel_posix).parts)
    if parts & _FINGERPRINT_IGNORE_DIRS:
        return True
    name = Path(rel_posix).name
    if name in ("state.db", "state.db-wal", "state.db-shm", "state.db-journal"):
        return True
    return name.endswith((".pyc", ".pyo", ".db-wal", ".db-shm", ".db-journal"))


def _compute_working_tree_sha256(repo_root: Path, target_files: list[str]) -> str:
    """Compute a deterministic content SHA-256 across all relevant workspace and target files."""
    candidate_paths: set[str] = set()
    for tf in target_files:
        p = Path(tf)
        if p.is_absolute():
            try:
                candidate_paths.add(p.resolve().relative_to(repo_root).as_posix())
            except ValueError:
                candidate_paths.add(p.as_posix())
        else:
            candidate_paths.add(p.as_posix())

    ls_proc = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=str(repo_root),
        capture_output=True,
    )
    if ls_proc.returncode == 0:
        for raw_entry in ls_proc.stdout.split(b"\x00"):
            if not raw_entry:
                continue
            rel_posix = raw_entry.decode("utf-8", errors="replace")
            if not _is_ignored_fingerprint_path(rel_posix):
                candidate_paths.add(rel_posix)
    else:
        for fpath in repo_root.rglob("*"):
            if not fpath.is_file():
                continue
            rel_posix = fpath.relative_to(repo_root).as_posix()
            if not _is_ignored_fingerprint_path(rel_posix):
                candidate_paths.add(rel_posix)

    h = hashlib.sha256()
    for rel in sorted(candidate_paths):
        p = (repo_root / rel).resolve() if not Path(rel).is_absolute() else Path(rel).resolve()
        h.update(rel.encode("utf-8"))
        h.update(b"\x00")
        if p.is_file():
            h.update(hashlib.sha256(p.read_bytes()).digest())
        else:
            h.update(b"<MISSING>")
        h.update(b"\x00")

    status_proc = subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
    )
    if status_proc.returncode == 0:
        h.update(status_proc.stdout.encode("utf-8"))
    return h.hexdigest()


class SandboxUnavailableError(RuntimeError):
    """Raised when UniExec Bubblewrap/cgroup sandbox cannot be provisioned."""


def _classify_and_build_sandbox_source(
    argv: list[str], work_root: Path, *, allow_pytest: bool = False
) -> tuple[str, str]:
    """Translate an approved Python/Pytest verify_cmd into an in-sandbox Python bootstrap."""
    exe_name = Path(argv[0]).name.lower()
    is_python = exe_name == "python" or exe_name.startswith("python3")
    ws_literal = repr(str(work_root))

    if exe_name == "pytest":
        if allow_pytest:
            return "PYTEST", ""
        raise ValueError(
            "pytest is temporarily unsupported inside the UniExec sandbox until packaged in the approved runtime (UG-003-BL-PYTEST)"
        )

    if not is_python or len(argv) < 2:
        raise ValueError(f"Unsupported verification command '{argv[0]}': only approved Python commands are permitted")

    flag_or_script = argv[1]
    if flag_or_script == "-m":
        if len(argv) < 3:
            raise ValueError("Missing module name after -m")
        mod_name = argv[2]
        mod_args = argv[3:]
        if mod_name == "pytest":
            if allow_pytest:
                return "PYTEST", ""
            raise ValueError(
                "python -m pytest is temporarily unsupported inside the UniExec sandbox until packaged in the approved runtime (UG-003-BL-PYTEST)"
            )
        src = (
            "import runpy, sys\n"
            f"sys.path.insert(0, {ws_literal})\n"
            f"sys.argv = {repr([mod_name, *mod_args])}\n"
            f"runpy.run_module({repr(mod_name)}, run_name='__main__')\n"
        )
        return "PYTHON_MODULE", src

    if flag_or_script == "-c":
        if len(argv) < 3:
            raise ValueError("Missing inline code after -c")
        inline_code = argv[2]
        inline_args = argv[3:]
        src = (
            "import sys\n"
            f"sys.path.insert(0, {ws_literal})\n"
            f"sys.argv = {repr(['-c', *inline_args])}\n"
            f"exec(compile({repr(inline_code)}, '<verify_cmd>', 'exec'), {{'__name__': '__main__'}})\n"
        )
        return "PYTHON_INLINE", src

    if flag_or_script.startswith("-"):
        raise ValueError(f"Unsupported Python flag '{flag_or_script}' in verify_cmd")

    script_args = argv[2:]
    src = (
        "import runpy, sys\n"
        f"sys.path.insert(0, {ws_literal})\n"
        f"sys.argv = {repr([flag_or_script, *script_args])}\n"
        f"runpy.run_path({repr(flag_or_script)}, run_name='__main__')\n"
    )
    return "PYTHON_SCRIPT", src


def _run_verify_in_sandbox(
    *,
    argv: list[str],
    work_root: Path,
    task_id: str,
    timeout_seconds: float = 30.0,
) -> dict:
    """Execute an approved verification command inside UniExec LinuxBubblewrapBackend (fail-closed)."""
    classification, bootstrap_source = _classify_and_build_sandbox_source(argv, work_root)
    try:
        from uniexec.models import ExecutionRequest
        from uniexec.platforms.cgroups import CgroupV2Unavailable
        from uniexec.platforms.linux import (
            LinuxBubblewrapBackend,
            LinuxIsolationUnavailable,
            LinuxSandboxConfig,
            OutputLimitExceeded,
        )
        from uniexec.runtime import _resolve_sandbox_python, discover_delegated_cgroup_parent
    except ImportError as exc:
        raise SandboxUnavailableError(f"UniExec sandbox runtime unavailable: {exc}") from exc

    cgroup_parent = discover_delegated_cgroup_parent()
    if not cgroup_parent:
        raise SandboxUnavailableError("Delegated cgroup v2 parent is unavailable; refusing unsandboxed execution")

    config = LinuxSandboxConfig(
        cgroup_parent=cgroup_parent,
        python_executable=_resolve_sandbox_python(),
        workspace_ro_dir=str(work_root),
        enable_scratch_tmp=True,
        allow_unverified_for_testing=False,
        trust_mode="VERIFIED_LOCAL",
        max_timeout_seconds=timeout_seconds,
    )
    backend = LinuxBubblewrapBackend(config)
    preflight = backend.preflight()
    if not preflight.ready:
        reasons = "; ".join(f"{c.name}: {c.detail}" for c in preflight.failures)
        raise SandboxUnavailableError(f"Sandbox preflight failed: {reasons}")

    req = ExecutionRequest(
        source=bootstrap_source,
        actor_id="unigov-verifier",
        task_id=task_id,
        timeout_seconds=timeout_seconds,
    )
    try:
        res = backend.execute(req)
    except (LinuxIsolationUnavailable, CgroupV2Unavailable) as exc:
        raise SandboxUnavailableError(str(exc)) from exc
    except (TimeoutError, OutputLimitExceeded, RuntimeError) as exc:
        msg = str(exc)
        exit_code = 1
        m = re.search(r"exited with status (\d+)", msg)
        if m:
            exit_code = int(m.group(1))
        return {
            "exit_code": exit_code,
            "stdout": "",
            "stderr": msg,
            "sandbox_backend": "LinuxBubblewrapBackend",
            "sandbox_profile": backend.security_profile,
            "command_classification": classification,
            "cgroup_parent": cgroup_parent,
            "failure_category": "TIMEOUT" if isinstance(exc, TimeoutError) else "VERIFICATION_FAILED",
        }

    return {
        "exit_code": 0,
        "stdout": res.stdout,
        "stderr": res.stderr,
        "sandbox_backend": "LinuxBubblewrapBackend",
        "sandbox_profile": backend.security_profile,
        "command_classification": classification,
        "cgroup_parent": cgroup_parent,
        "failure_category": None,
    }


def _record_verification_failure(
    conn,
    *,
    run_id: str,
    task_id: str,
    task_revision: str,
    command_executed: Optional[str],
    exit_code: Optional[int],
    status: str,
    output_text: str,
    git_before: Optional[str],
    git_after: Optional[str],
    wt_before: Optional[str],
    wt_after: Optional[str],
    started_at: str,
    sandbox_backend: Optional[str] = None,
    sandbox_profile: Optional[str] = None,
    command_classification: Optional[str] = None,
    workspace_sha256: Optional[str] = None,
    cgroup_parent: Optional[str] = None,
    failure_category: Optional[str] = None,
    mark_failed: bool = True,
) -> None:
    finished_at = _utc_now_iso()
    digest = hashlib.sha256(output_text.encode("utf-8", errors="replace")).hexdigest()
    with conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO verification_runs (
                run_id, task_id, task_revision, command_executed, exit_code, status,
                passed, output_sha256, output_snippet, git_revision_before, git_revision_after,
                working_tree_sha256_before, working_tree_sha256_after,
                sandbox_backend, sandbox_profile, command_classification, workspace_sha256,
                cgroup_parent, failure_category, started_at, finished_at
            ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                task_id,
                task_revision,
                command_executed,
                exit_code,
                status,
                digest,
                output_text[:1000],
                git_before,
                git_after,
                wt_before,
                wt_after,
                sandbox_backend,
                sandbox_profile,
                command_classification,
                workspace_sha256,
                cgroup_parent,
                failure_category or status,
                started_at,
                finished_at,
            ),
        )
        conn.execute(
            "INSERT INTO audit_logs (task_id, check_type, passed, output_snippet) VALUES (?, ?, 0, ?)",
            (task_id, status, output_text[:1000]),
        )
        if mark_failed:
            transition_task(
                conn,
                task_id,
                "FAILED",
                actor="verifier",
                expected_revision=None if status == "STALE_EVIDENCE" else task_revision,
                failure_reason=status,
                reason=f"Verification failed ({status})",
                require_evidence=False,
            )


def _run_verify_with_univerify(
    *,
    task_id: str,
    work_root: Path,
    exec_cmd: str,
    classification: str,
    adapter: Any = None,
) -> dict:
    """Delegate verification to UniVerify's UniGovVerificationAdapter (default UV-C3 path)."""
    from .verification_policy import map_decision_to_governance_action, validate_univerify_response

    if adapter is None:
        try:
            from univerify.integrations.unigov_adapter import UniGovVerificationAdapter
        except ImportError as exc:
            raise SandboxUnavailableError(f"UniVerify adapter unavailable: {exc}") from exc
        adapter = UniGovVerificationAdapter()

    res = adapter.verify_task_workspace(
        task_id=task_id,
        workspace_root=work_root,
        test_command=exec_cmd,
    )
    valid_resp, val_errors = validate_univerify_response(res, expected_task_id=task_id)
    if not valid_resp:
        return {
            "exit_code": 2,
            "stdout": "",
            "stderr": "; ".join(val_errors),
            "sandbox_backend": "univerify-uniexec-adapter",
            "sandbox_profile": str(res.get("sandbox_profile") or "univerify-policy-v2")
            if isinstance(res, dict)
            else "univerify-policy-v2",
            "command_classification": classification,
            "cgroup_parent": None,
            "failure_category": "UNIVERIFY_INVALID_RESPONSE",
            "decision_status": "INVALID",
            "governance_action": "ESCALATE",
        }

    decision_status = str(res["decision_status"])
    governance_action = map_decision_to_governance_action(decision_status)
    passed = bool(res.get("passed")) and decision_status == "PASS" and governance_action == "ALLOW"
    exit_code = 0 if passed else (int(res.get("exit_code") or 1))
    failure_category = None if passed else f"UNIVERIFY_{decision_status}"
    failures = res.get("failures") or []
    stderr_text = "\n".join(str(f) for f in failures)
    stdout_text = str(res.get("summary") or "")
    combined_lower = (stderr_text + "\n" + stdout_text).lower()
    if decision_status == "INCOMPLETE" and any(
        tok in combined_lower for tok in ("unavailable", "preflight_failed", "cgroup", "bubblewrap")
    ):
        raise SandboxUnavailableError(stderr_text or stdout_text or "UniExec sandbox unavailable")
    return {
        "exit_code": exit_code,
        "stdout": stdout_text,
        "stderr": stderr_text,
        "sandbox_backend": "univerify-uniexec-adapter",
        "sandbox_profile": str(res.get("sandbox_profile") or "univerify-policy-v2"),
        "command_classification": classification,
        "cgroup_parent": None,
        "failure_category": failure_category,
        "decision_status": decision_status,
        "governance_action": governance_action,
        "artifact_digest": str(res.get("artifact_digest") or ""),
        "evidence_digest": str(res.get("evidence_digest") or ""),
    }


def verify_and_unlock(
    task_id: str,
    auto_fix: bool = False,
    strict_cage: bool = True,
    max_retries: int = 2,
    model: Optional[str] = None,
    provider: Optional[str] = None,
    use_univerify: Optional[bool] = None,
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
                if execute_task_with_agent(task_id, error_feedback=err_msg, model=model, provider=provider):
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
                sb_res = _run_verify_with_univerify(
                    task_id=task_id,
                    work_root=work_root,
                    exec_cmd=exec_cmd,
                    classification=classification,
                    adapter=univerify_adapter,
                )
            else:
                sb_res = _run_verify_in_sandbox(argv=argv, work_root=work_root, task_id=task_id)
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
                if execute_task_with_agent(task_id, error_feedback=err_out, model=model, provider=provider, locked_test_cage=strict_cage, workspace_root=work_root):
                    continue
            # Record failure in skill empirical reliability
            try:
                import sys
                skills_src = str(Path(__file__).resolve().parents[3] / "uniskill" / "src")
                if Path(skills_src).exists() and skills_src not in sys.path:
                    sys.path.insert(0, skills_src)
                from uniskill.registry import record_skill_execution_outcome
                from uniskill.router import route_skills_for_task
                routed = route_skills_for_task(f"{task['title']} {task['description']}", top_k=1)
                if routed and routed[0]["relevance_score"] >= 35.0:
                    outcome = record_skill_execution_outcome(routed[0]["skill_name"], passed=False)
                    if outcome["reliability_score"] < 80.0:
                        console.print(f"[bold yellow]⚠️ Skill Reliability Alert:[/bold yellow] {outcome['skill_name']} dropped to {outcome['reliability_score']}%. SOTA upgrade recommended.")
            except (ImportError, OSError, RuntimeError, ValueError) as exc:
                logger.debug("Skill failure outcome recording skipped: %s", exc)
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

        # 🧠 Record Empirical Skill Reliability Outcome
        try:
            import sys
            skills_src = str(Path(__file__).resolve().parents[3] / "uniskill" / "src")
            if Path(skills_src).exists() and skills_src not in sys.path:
                sys.path.insert(0, skills_src)
            from uniskill.router import route_skills_for_task
            from uniskill.registry import record_skill_execution_outcome
            routed = route_skills_for_task(f"{task['title']} {task['description']}", top_k=1)
            if routed and routed[0]["relevance_score"] >= 35.0:
                outcome = record_skill_execution_outcome(routed[0]["skill_name"], passed=True)
                console.print(f"[cyan]Skill Reliability Boosted:[/cyan] {outcome['skill_name']} -> {outcome['reliability_score']}% ({outcome['success_count']} passed)")
        except (ImportError, OSError, RuntimeError, ValueError) as exc:
            logger.debug("Skill pass outcome recording skipped: %s", exc)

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
