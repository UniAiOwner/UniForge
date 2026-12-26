from __future__ import annotations
import json
import logging
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Optional
import typer
from rich.console import Console
from .db import get_db
from .llm import generate_structured
from .models import AgentExecutionPlan
from .path_confinement import (
    confined_read_text,
    get_root_identity,
    resolve_confined_path,
)


from .executor_patching import (
    ERROR_SIGNALS,
    _apply_surgical_patches,
    _check_balanced_brackets,
    _preview_and_apply_plan,
    create_git_checkpoint,
    extract_actionable_error_log,
    is_test_file_path,
    pick_next_ready_task,
    rollback_task,
    validate_code_syntax,
)
from .executor_sandbox import (
    SandboxUnavailableError,
    _capture_git_head,
    _classify_and_build_sandbox_source,
    _compute_working_tree_sha256,
    _is_ignored_fingerprint_path,
    _parse_safe_verify_argv,
    _record_verification_failure,
    _run_verify_in_sandbox,
    _run_verify_with_univerify,
    _utc_now_iso,
)
from .executor_verify import _rollup_completed_parents, verify_and_unlock

logger = logging.getLogger(__name__)
console = Console()


def _exec_attr(name: str, default: Any) -> Any:
    mod = sys.modules.get("unigov.executor")
    return getattr(mod, name, default) if mod is not None else default

__all__ = [
    "ERROR_SIGNALS",
    "SandboxUnavailableError",
    "_apply_surgical_patches",
    "_capture_git_head",
    "_check_balanced_brackets",
    "_classify_and_build_sandbox_source",
    "_compute_working_tree_sha256",
    "_is_ignored_fingerprint_path",
    "_parse_safe_verify_argv",
    "_preview_and_apply_plan",
    "_record_verification_failure",
    "_rollup_completed_parents",
    "_run_verify_in_sandbox",
    "_run_verify_with_univerify",
    "_utc_now_iso",
    "create_git_checkpoint",
    "execute_task_with_agent",
    "extract_actionable_error_log",
    "get_unicortex_prime_persona",
    "is_test_file_path",
    "pick_next_ready_task",
    "rollback_task",
    "subprocess",
    "typer",
    "validate_code_syntax",
    "verify_and_unlock",
]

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


