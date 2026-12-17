"""Native Model Context Protocol (MCP) stdio Server for UniGov.

Enables AI IDEs and agents (Antigravity, Claude Code, Cursor) to natively query
the UniGov Deterministic State Machine via standard JSON-RPC 2.0 tool calls.
Universally dynamic across any target project directory with zero static path locks.
"""

import sys
import json
import sqlite3
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

_uniskill_src = Path(__file__).resolve().parents[3] / "uniskill" / "src"
if _uniskill_src.exists() and str(_uniskill_src) not in sys.path:
    sys.path.insert(0, str(_uniskill_src))

from .db import resolve_gov_dir
from .drift import SECRET_SIGNATURES


TOOLS_MANIFEST = [
    {
        "name": "unigov_status",
        "description": "Returns current project vision, locked constitutional constraints, and execution DAG status counts.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {
                    "type": "string",
                    "description": "Target project root directory (default '.')"
                }
            },
        },
    },
    {
        "name": "unigov_get_ready_tasks",
        "description": "Returns all atomic software engineering tasks currently in READY state (all dependencies completed, phase-locks satisfied).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {
                    "type": "string",
                    "description": "Target project root directory (default '.')"
                },
                "limit": {
                    "type": "integer",
                    "description": "Max number of ready tasks to return (default 5)"
                }
            },
        },
    },
    {
        "name": "unigov_get_invariants",
        "description": "Returns all compiled machine-executable constitutional invariants (e.g. Law ACC-001 integer paise math, zero floating point).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {
                    "type": "string",
                    "description": "Target project root directory (default '.')"
                }
            },
        },
    },
    {
        "name": "unigov_check_drift",
        "description": "Scans staged Git diff for secret leaks, @Suppress / @ts-ignore shortcuts, and financial float drift.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {
                    "type": "string",
                    "description": "Target project root directory (default '.')"
                }
            },
        },
    },
    {
        "name": "unigov_claim_task",
        "description": "Atomically claims a READY task for exclusive execution using the canonical state machine.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "task_id": {"type": "string"},
                "agent_id": {"type": "string"},
                "lease_seconds": {"type": "integer"},
                "expected_revision": {"type": "string"},
            },
            "required": ["task_id", "agent_id"],
        },
    },
    {
        "name": "unigov_transition_task",
        "description": "Transitions a task through the canonical state machine (COMPLETED requires verified evidence_run_id).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "task_id": {"type": "string"},
                "to_status": {"type": "string"},
                "actor": {"type": "string"},
                "reason": {"type": "string"},
                "expected_revision": {"type": "string"},
                "evidence_run_id": {"type": "string"},
            },
            "required": ["task_id", "to_status", "actor"],
        },
    },
    {
        "name": "unigov_rollback_task",
        "description": "Performs conflict-aware, task-scoped rollback using verified checkpoint ownership.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "task_id": {"type": "string"},
                "checkpoint_id": {"type": "string"},
                "actor": {"type": "string"},
            },
            "required": ["project_path", "task_id"],
        },
    },
    {
        "name": "unigov_recover_state",
        "description": "Recovers expired claims, interrupted VERIFYING tasks, and aborted checkpoints via the canonical state machine.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "actor": {"type": "string"},
            },
        },
    },
    {
        "name": "uniskill_route",
        "description": "Routes a task description or query to the top surgical skills, returning relevance scores, scripts, and direct directives.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "User prompt or task description"},
                "top_k": {"type": "integer", "description": "Number of top skills to return (default 3)"}
            },
            "required": ["query"]
        },
    },
    {
        "name": "uniskill_ensure",
        "description": "Dynamic 100% Convergence Gate: Audits prompt gaps against candidate skill, injects 2026 SOTA blueprints, and elevates skill to 100% precision.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "Task requirement to elevate to 100%"},
                "skill_name": {"type": "string", "description": "Target skill (optional, auto-routed if omitted)"}
            },
            "required": ["prompt"]
        },
    },
    {
        "name": "uniskill_eval",
        "description": "Pre-execution suitability gate: Evaluates skill compatibility against target project's actual stack.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "skill_name": {"type": "string", "description": "Name of the skill"},
                "project_path": {"type": "string", "description": "Target project root directory (default '.')"}
            },
            "required": ["skill_name"]
        },
    },
    {
        "name": "uniskill_run_script",
        "description": "Executes a pre-tested helper script inside a skill's scripts/ directory.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "skill_name": {"type": "string", "description": "Name of the skill"},
                "script_name": {"type": "string", "description": "Name of the script in scripts/"},
                "args": {"type": "array", "items": {"type": "string"}, "description": "CLI arguments"}
            },
            "required": ["skill_name", "script_name"]
        },
    },
    {
        "name": "uniskill_status",
        "description": "Returns total physical files (1093), unique skills (317), 8-domain breakdown, and triple-parity status.",
        "inputSchema": {
            "type": "object",
            "properties": {},
        },
    },
    {
        "name": "uniskill_extract",
        "description": "Zero-Noise Token Economizer: Extracts high-density code blueprints and constitutional invariants, stripping token fluff.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "skill_name": {"type": "string", "description": "Name of the skill or path to SKILL.md"},
                "blueprint_only": {"type": "boolean", "description": "Extract only code blocks and headings"},
                "invariants_only": {"type": "boolean", "description": "Extract only invariants, rules, and checklists"}
            },
            "required": ["skill_name"]
        },
    },
    {
        "name": "uniskill_compose",
        "description": "Multi-Skill Intelligent Composer: Merges multiple skills into a single deduplicated prompt payload respecting token budgets.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "skills": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of skill names to combine"
                },
                "max_tokens": {"type": "integer", "description": "Token budget cap (default 2500)"}
            },
            "required": ["skills"]
        },
    },
    {
        "name": "unigov_screen_render",
        "description": "Render a Jetpack Compose *Screen.kt file into a PNG/JPEG via Roborazzi, Paparazzi, or Studio fallback with layout audit JSON.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "screen_file": {"type": "string", "description": "Path to *Screen.kt file"},
                "out_path": {"type": "string", "description": "Output .png or .jpg path"},
                "engine": {"type": "string", "description": "auto, roborazzi, paparazzi, or ast (default auto)"},
                "theme": {"type": "string", "description": "light or dark (default light)"},
                "device": {"type": "string", "description": "phone or tablet (default phone)"},
            },
            "required": ["screen_file", "out_path"]
        },
    },
    {
        "name": "unigov_screen_diff",
        "description": "Compare a reference mockup/golden image against a rendered Compose PNG and generate a diff heatmap PNG.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "reference_img": {"type": "string", "description": "Reference mockup or golden image path"},
                "actual_img": {"type": "string", "description": "Actual rendered image path"},
                "diff_out_path": {"type": "string", "description": "Optional diff heatmap PNG output path"},
            },
            "required": ["reference_img", "actual_img"]
        },
    },
    {
        "name": "unigov_screen_verify",
        "description": "Run Roborazzi or Paparazzi visual regression verification on an Android project.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target": {"type": "string", "description": "Android project root or *Screen.kt path (default '.')"},
                "engine": {"type": "string", "description": "auto, roborazzi, or paparazzi (default auto)"},
            },
        },
    },
    {
        "name": "unigov_agent_register",
        "description": "Register an external execution agent (e.g. Antigravity) with UniGov.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "agent_id": {"type": "string"},
                "agent_type": {"type": "string"},
                "agent_version": {"type": "string"},
                "protocol_version": {"type": "string"},
                "supported_capabilities": {"type": "array", "items": {"type": "string"}},
                "registration_secret": {"type": "string"},
            },
            "required": ["agent_id", "agent_type", "agent_version", "protocol_version", "supported_capabilities", "registration_secret"],
        },
    },
    {
        "name": "unigov_agent_revoke",
        "description": "Revoke an external agent registration and close its active MCP sessions.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "agent_id": {"type": "string"},
                "reason": {"type": "string"},
            },
            "required": ["agent_id"],
        },
    },
    {
        "name": "unigov_session_open",
        "description": "Authenticate an external agent and open a bound MCP lifecycle session.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "agent_id": {"type": "string"},
                "agent_secret": {"type": "string"},
                "protocol_version": {"type": "string"},
                "workspace_root": {"type": "string"},
                "requested_capabilities": {"type": "array", "items": {"type": "string"}},
                "ttl_seconds": {"type": "integer"},
            },
            "required": ["agent_id", "agent_secret", "protocol_version", "workspace_root"],
        },
    },
    {
        "name": "unigov_session_close",
        "description": "Close or mark disconnected an active MCP session.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "session_id": {"type": "string"},
                "agent_id": {"type": "string"},
                "disconnect": {"type": "boolean"},
            },
            "required": ["session_id", "agent_id"],
        },
    },
    {
        "name": "unigov_discover_tasks",
        "description": "Read-only governed task discovery for an authenticated MCP session.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "session_id": {"type": "string"},
                "agent_id": {"type": "string"},
            },
            "required": ["session_id", "agent_id"],
        },
    },
    {
        "name": "unigov_claim_governed_task",
        "description": "Atomically claim an eligible task under an authenticated MCP session.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "session_id": {"type": "string"},
                "agent_id": {"type": "string"},
                "task_id": {"type": "string"},
                "lease_seconds": {"type": "integer"},
                "expected_revision": {"type": "string"},
                "idempotency_key": {"type": "string"},
            },
            "required": ["session_id", "agent_id", "task_id"],
        },
    },
    {
        "name": "unigov_execution_start",
        "description": "Start governed execution for a claimed task after policy and human approval checks.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "session_id": {"type": "string"},
                "agent_id": {"type": "string"},
                "task_id": {"type": "string"},
                "task_revision": {"type": "string"},
                "capability": {"type": "string"},
                "operation": {"type": "string"},
                "operation_scope": {"type": "object"},
                "approval_id": {"type": "string"},
                "idempotency_key": {"type": "string"},
            },
            "required": ["session_id", "agent_id", "task_id", "task_revision", "capability"],
        },
    },
    {
        "name": "unigov_heartbeat",
        "description": "Renew lease for the owning agent with an active session.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "session_id": {"type": "string"},
                "agent_id": {"type": "string"},
                "task_id": {"type": "string"},
                "task_revision": {"type": "string"},
                "lease_seconds": {"type": "integer"},
            },
            "required": ["session_id", "agent_id", "task_id", "task_revision"],
        },
    },
    {
        "name": "unigov_report_progress",
        "description": "Report structured execution progress (cannot declare COMPLETED).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "session_id": {"type": "string"},
                "agent_id": {"type": "string"},
                "task_id": {"type": "string"},
                "task_revision": {"type": "string"},
                "message": {"type": "string"},
                "progress_pct": {"type": "integer"},
                "stage": {"type": "string"},
            },
            "required": ["session_id", "agent_id", "task_id", "task_revision", "message"],
        },
    },
    {
        "name": "unigov_submit_evidence",
        "description": "Submit completion candidate evidence for independent UniGov verification.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "session_id": {"type": "string"},
                "agent_id": {"type": "string"},
                "task_id": {"type": "string"},
                "task_revision": {"type": "string"},
                "changed_files": {"type": "array", "items": {"type": "string"}},
                "test_command": {"type": "string"},
                "workspace_root": {"type": "string"},
                "idempotency_key": {"type": "string"},
            },
            "required": ["session_id", "agent_id", "task_id", "task_revision", "changed_files", "test_command", "workspace_root"],
        },
    },
    {
        "name": "unigov_cancel_task",
        "description": "Governed cancellation of an active claimed task.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "session_id": {"type": "string"},
                "agent_id": {"type": "string"},
                "task_id": {"type": "string"},
                "task_revision": {"type": "string"},
                "reason": {"type": "string"},
                "idempotency_key": {"type": "string"},
            },
            "required": ["session_id", "agent_id", "task_id", "task_revision"],
        },
    },
    {
        "name": "unigov_recover_execution",
        "description": "Deterministic recovery check on reconnection.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "session_id": {"type": "string"},
                "agent_id": {"type": "string"},
                "task_id": {"type": "string"},
                "expected_revision": {"type": "string"},
            },
            "required": ["session_id", "agent_id", "task_id", "expected_revision"],
        },
    },
    {
        "name": "unigov_diagnostics",
        "description": "Read-only diagnostics for an authenticated MCP session and agent.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "session_id": {"type": "string"},
                "agent_id": {"type": "string"},
            },
            "required": ["session_id", "agent_id"],
        },
    },
    {
        "name": "unigov_invoke",
        "description": "Invoke a UniGov capability through the Unified Invocation Contract (UF-MA-07).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "project_path": {"type": "string"},
                "capability_id": {"type": "string"},
                "parameters": {"type": "object"},
                "actor_id": {"type": "string"},
                "principal_type": {"type": "string"},
                "task_id": {"type": "string"},
                "context_query": {"type": "string"},
                "idempotency_key": {"type": "string"},
                "timeout_seconds": {"type": "number"},
            },
            "required": ["capability_id"],
        },
    },
]


def _get_project_db(args: Dict[str, Any]) -> Tuple[Optional[sqlite3.Connection], Optional[Dict[str, Any]]]:
    project_path = args.get("project_path")
    target_dir = Path(project_path).resolve() if project_path else Path(".").resolve()
    gov_dir = resolve_gov_dir(target_dir)
    db_file = gov_dir / "state.db"
    if not db_file.exists():
        return None, {
            "status": "UNINITIALIZED",
            "error": f"Workspace not initialized at '{target_dir}'. Run 'unigov init' first in that directory.",
            "resolved_path": str(target_dir),
        }
    conn = sqlite3.connect(db_file)
    conn.row_factory = sqlite3.Row
    return conn, None


def handle_unigov_status(args: Dict[str, Any]) -> Dict[str, Any]:
    conn, err = _get_project_db(args)
    if err:
        return err
    try:
        vision = conn.execute("SELECT project_name, core_objective, hard_constraints_json FROM project_vision WHERE id = 1").fetchone()
        if not vision:
            return {"status": "UNINITIALIZED", "error": "Project not initialized in .unigov/. Run 'unigov init' first."}

        tasks = conn.execute("SELECT status, count(*) as cnt FROM tasks GROUP BY status").fetchall()
        status_counts = {t["status"]: t["cnt"] for t in tasks}

        return {
            "status": "INITIALIZED",
            "project_name": vision["project_name"],
            "core_objective": vision["core_objective"],
            "hard_constraints": json.loads(vision["hard_constraints_json"] or "[]"),
            "task_counts": status_counts,
        }
    finally:
        conn.close()


def handle_unigov_get_ready_tasks(args: Dict[str, Any]) -> Dict[str, Any]:
    conn, err = _get_project_db(args)
    if err:
        return err
    try:
        limit = args.get("limit", 5)
        rows = conn.execute("""
            SELECT task_id, level, layer, title, description, target_files_json, verify_cmd
            FROM tasks
            WHERE status = 'READY' AND is_baseline = 0
            ORDER BY task_id ASC
            LIMIT ?
        """, (limit,)).fetchall()

        ready_tasks = [
            {
                "task_id": r["task_id"],
                "level": r["level"],
                "layer": r["layer"],
                "title": r["title"],
                "description": r["description"],
                "target_files": json.loads(r["target_files_json"] or "[]"),
                "verify_cmd": r["verify_cmd"],
            }
            for r in rows
        ]
        return {"status": "INITIALIZED", "ready_tasks": ready_tasks, "count": len(ready_tasks)}
    finally:
        conn.close()


def handle_unigov_get_invariants(args: Dict[str, Any]) -> Dict[str, Any]:
    conn, err = _get_project_db(args)
    if err:
        return err
    try:
        rows = conn.execute("SELECT invariant_id, layer, rule_name, description, severity FROM constitutional_invariants").fetchall()
        invariants = [
            {
                "invariant_id": r["invariant_id"],
                "layer": r["layer"],
                "rule_name": r["rule_name"],
                "description": r["description"],
                "severity": r["severity"],
            }
            for r in rows
        ]
        return {"status": "INITIALIZED", "invariants": invariants, "count": len(invariants)}
    finally:
        conn.close()


def handle_unigov_check_drift(args: Dict[str, Any]) -> Dict[str, Any]:
    project_path = args.get("project_path")
    target_dir = str(Path(project_path).resolve()) if project_path else "."
    cmd = ["git", "-C", target_dir, "diff", "--cached"]
    diff_text = subprocess.run(cmd, capture_output=True, text=True).stdout
    violations = []
    for sig in SECRET_SIGNATURES:
        if sig in diff_text:
            violations.append(f"Secret signature found: {sig}")
    for shortcut in ["@Suppress", "@ts-ignore", "eslint-disable"]:
        if shortcut in diff_text:
            violations.append(f"Shortcut found: {shortcut}")
    return {
        "status": "CHECKED",
        "checked_path": target_dir,
        "is_clean": len(violations) == 0,
        "violations": violations,
    }


def handle_uniskill_route(args: Dict[str, Any]) -> Dict[str, Any]:
    from uniskill.router import route_skills_for_task
    query = args.get("query", "")
    top_k = args.get("top_k", 3)
    matches = route_skills_for_task(query, top_k=top_k)
    return {"query": query, "matches": matches, "count": len(matches)}


def handle_uniskill_ensure(args: Dict[str, Any]) -> Dict[str, Any]:
    from uniskill.elevate import elevate_skill_to_100_percent
    prompt = args.get("prompt", "")
    skill_name = args.get("skill_name")
    return elevate_skill_to_100_percent(prompt, target_skill_name=skill_name)


def handle_uniskill_eval(args: Dict[str, Any]) -> Dict[str, Any]:
    from uniskill.evaluator import evaluate_skill_for_project
    skill_name = args.get("skill_name", "")
    project_path = Path(args.get("project_path", "."))
    return evaluate_skill_for_project(skill_name, project_path)


def handle_uniskill_run_script(args: Dict[str, Any]) -> Dict[str, Any]:
    from uniskill.registry import get_skill
    from uniskill.runner import (
        create_bwrap_uniexec_adapter,
        get_uniexec_adapter,
        run_skill_script,
    )

    skill_name = args.get("skill_name", "")
    script_name = args.get("script_name", "")
    script_args = args.get("args", [])
    skill = get_skill(skill_name)
    skill_file = (
        skill.get("file_path")
        if isinstance(skill, dict)
        else getattr(skill, "path", None)
    )
    scripts_dir = str(Path(skill_file).parent / "scripts") if skill_file else None
    adapter = (
        create_bwrap_uniexec_adapter(
            actor_id="unigov-mcp", workspace_ro_dir=scripts_dir
        )
        or get_uniexec_adapter()
    )
    return run_skill_script(
        skill_name,
        script_name,
        args=script_args,
        timeout=10,
        adapter=adapter,
    )


def handle_uniskill_status(args: Dict[str, Any]) -> Dict[str, Any]:
    from uniskill.registry import get_catalog_stats
    from uniskill.sync import audit_triple_env_parity
    stats = get_catalog_stats()
    parity = audit_triple_env_parity()
    return {"catalog": stats, "parity": parity}


def handle_uniskill_extract(args: Dict[str, Any]) -> Dict[str, Any]:
    from uniskill.economizer import economize_skill
    skill_name = args.get("skill_name", "")
    blueprint_only = args.get("blueprint_only", False)
    invariants_only = args.get("invariants_only", False)
    return economize_skill(skill_name, blueprint_only=blueprint_only, invariants_only=invariants_only)


def handle_uniskill_compose(args: Dict[str, Any]) -> Dict[str, Any]:
    from uniskill.composer import compose_skills
    skills = args.get("skills", [])
    max_tokens = args.get("max_tokens", 2500)
    return compose_skills(skills, max_tokens=max_tokens)


def handle_unigov_screen_render(args: Dict[str, Any]) -> Dict[str, Any]:
    from .screen_renderer import render_screen_bundle
    return render_screen_bundle(
        screen_path=Path(args["screen_file"]),
        out_path=Path(args["out_path"]),
        theme=args.get("theme", "light"),
        device=args.get("device", "phone"),
        engine=args.get("engine", "auto"),
        write_audit=True,
    )


def handle_unigov_screen_diff(args: Dict[str, Any]) -> Dict[str, Any]:
    from .screen_renderer import diff_screen_images
    diff_out = Path(args["diff_out_path"]) if args.get("diff_out_path") else None
    return diff_screen_images(Path(args["reference_img"]), Path(args["actual_img"]), diff_out_path=diff_out)


def handle_unigov_screen_verify(args: Dict[str, Any]) -> Dict[str, Any]:
    from .screen_renderer import verify_screen_snapshots
    return verify_screen_snapshots(Path(args.get("target", ".")), engine=args.get("engine", "auto"))


def handle_unigov_claim_task(args: Dict[str, Any]) -> Dict[str, Any]:
    from .state_machine import claim_task

    conn, err = _get_project_db(args)
    if err:
        return err
    try:
        return claim_task(
            conn,
            args["task_id"],
            agent_id=args["agent_id"],
            lease_seconds=int(args.get("lease_seconds", 300)),
            expected_revision=args.get("expected_revision"),
        )
    finally:
        conn.close()


def handle_unigov_transition_task(args: Dict[str, Any]) -> Dict[str, Any]:
    from .state_machine import transition_task

    conn, err = _get_project_db(args)
    if err:
        return err
    try:
        return transition_task(
            conn,
            args["task_id"],
            args["to_status"],
            actor=args["actor"],
            reason=args.get("reason", "MCP lifecycle transition"),
            expected_revision=args.get("expected_revision"),
            evidence_run_id=args.get("evidence_run_id"),
            require_evidence=True,
        )
    finally:
        conn.close()


def handle_unigov_rollback_task(args: Dict[str, Any]) -> Dict[str, Any]:
    from .checkpoints import rollback_task_checkpoint

    project_path = args.get("project_path")
    if not project_path:
        raise ValueError("project_path is required for task rollback (fail-closed)")
    conn, err = _get_project_db(args)
    if err:
        return err
    try:
        return rollback_task_checkpoint(
            conn,
            args["task_id"],
            Path(project_path),
            checkpoint_id=args.get("checkpoint_id"),
            actor=args.get("actor", "mcp_rollback"),
        )
    finally:
        conn.close()


def handle_unigov_recover_state(args: Dict[str, Any]) -> Dict[str, Any]:
    from .reconciler import recover_workspace_state

    conn, err = _get_project_db(args)
    if err:
        return err
    try:
        return recover_workspace_state(conn, actor=args.get("actor", "mcp_recovery"))
    finally:
        conn.close()


def _run_u3(args: Dict[str, Any], fn: Any) -> Dict[str, Any]:
    from .mcp_lifecycle import MCPGovernanceError

    conn, err = _get_project_db(args)
    if err:
        return err
    try:
        return fn(conn)
    except MCPGovernanceError as exc:
        return exc.to_dict()
    finally:
        conn.close()


def handle_unigov_agent_register(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import register_agent

    return _run_u3(
        args,
        lambda c: register_agent(
            c,
            agent_id=args["agent_id"],
            agent_type=args["agent_type"],
            agent_version=args["agent_version"],
            protocol_version=args["protocol_version"],
            supported_capabilities=args["supported_capabilities"],
            registration_secret=args["registration_secret"],
        ),
    )


def handle_unigov_agent_revoke(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import revoke_agent

    return _run_u3(args, lambda c: revoke_agent(c, agent_id=args["agent_id"], reason=args.get("reason", "revoked")))


def handle_unigov_session_open(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import open_session

    return _run_u3(
        args,
        lambda c: open_session(
            c,
            agent_id=args["agent_id"],
            agent_secret=args["agent_secret"],
            protocol_version=args["protocol_version"],
            workspace_root=args["workspace_root"],
            requested_capabilities=args.get("requested_capabilities"),
            ttl_seconds=int(args.get("ttl_seconds", 1800)),
        ),
    )


def handle_unigov_session_close(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import close_session

    return _run_u3(
        args,
        lambda c: close_session(
            c,
            session_id=args["session_id"],
            agent_id=args["agent_id"],
            disconnect=bool(args.get("disconnect", False)),
        ),
    )


def handle_unigov_discover_tasks(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import discover_tasks

    return _run_u3(
        args,
        lambda c: discover_tasks(
            c,
            session_id=args["session_id"],
            agent_id=args["agent_id"],
            workspace_root=args.get("workspace_root"),
        ),
    )


def handle_unigov_claim_governed_task(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import claim_governed_task

    return _run_u3(
        args,
        lambda c: claim_governed_task(
            c,
            session_id=args["session_id"],
            agent_id=args["agent_id"],
            task_id=args["task_id"],
            lease_seconds=int(args.get("lease_seconds", 300)),
            expected_revision=args.get("expected_revision"),
            idempotency_key=args.get("idempotency_key"),
        ),
    )


def handle_unigov_execution_start(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import start_execution

    return _run_u3(
        args,
        lambda c: start_execution(
            c,
            session_id=args["session_id"],
            agent_id=args["agent_id"],
            task_id=args["task_id"],
            task_revision=args["task_revision"],
            capability=args["capability"],
            operation=args.get("operation"),
            operation_scope=args.get("operation_scope"),
            approval_id=args.get("approval_id"),
            idempotency_key=args.get("idempotency_key"),
        ),
    )


def handle_unigov_heartbeat(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import heartbeat

    return _run_u3(
        args,
        lambda c: heartbeat(
            c,
            session_id=args["session_id"],
            agent_id=args["agent_id"],
            task_id=args["task_id"],
            task_revision=args["task_revision"],
            lease_seconds=int(args.get("lease_seconds", 300)),
        ),
    )


def handle_unigov_report_progress(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import report_progress

    return _run_u3(
        args,
        lambda c: report_progress(
            c,
            session_id=args["session_id"],
            agent_id=args["agent_id"],
            task_id=args["task_id"],
            task_revision=args["task_revision"],
            message=args["message"],
            progress_pct=int(args.get("progress_pct", 50)),
            stage=args.get("stage", "EXECUTING"),
        ),
    )


def handle_unigov_submit_evidence(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import submit_evidence_and_verify

    return _run_u3(
        args,
        lambda c: submit_evidence_and_verify(
            c,
            session_id=args["session_id"],
            agent_id=args["agent_id"],
            task_id=args["task_id"],
            task_revision=args["task_revision"],
            changed_files=args["changed_files"],
            test_command=args["test_command"],
            workspace_root=args["workspace_root"],
            idempotency_key=args.get("idempotency_key"),
        ),
    )


def handle_unigov_cancel_task(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import cancel_execution

    return _run_u3(
        args,
        lambda c: cancel_execution(
            c,
            session_id=args["session_id"],
            agent_id=args["agent_id"],
            task_id=args["task_id"],
            task_revision=args["task_revision"],
            reason=args.get("reason", "Cancelled via MCP"),
            idempotency_key=args.get("idempotency_key"),
        ),
    )


def handle_unigov_recover_execution(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import recover_execution

    return _run_u3(
        args,
        lambda c: recover_execution(
            c,
            session_id=args["session_id"],
            agent_id=args["agent_id"],
            task_id=args["task_id"],
            expected_revision=args["expected_revision"],
        ),
    )


def handle_unigov_diagnostics(args: Dict[str, Any]) -> Dict[str, Any]:
    from .mcp_lifecycle import get_validated_session

    def _diag(c: sqlite3.Connection) -> Dict[str, Any]:
        sess = get_validated_session(c, session_id=args["session_id"], agent_id=args["agent_id"])
        return {
            "ok": True,
            "session_id": sess["session_id"],
            "agent_id": sess["agent_id"],
            "session_status": sess["session_status"],
            "workspace_root": sess["workspace_root"],
            "negotiated_capabilities": json.loads(sess["negotiated_capabilities_json"]),
            "expires_at": sess["expires_at"],
        }

    return _run_u3(args, _diag)


def handle_unigov_invoke(args: Dict[str, Any]) -> Dict[str, Any]:
    from .unified_invocation import MCPInvocationAdapter, build_default_dispatcher

    project_path = Path(str(args.get("project_path", "."))).resolve()
    capability_id = str(args.get("capability_id", "")).strip()
    if not capability_id:
        return {"status": "FAILED", "exit_code": 1, "error": {"code": "MISSING_CAPABILITY_ID", "message": "capability_id is required"}}
    dispatcher = build_default_dispatcher(project_path)
    adapter = MCPInvocationAdapter(dispatcher)
    forwarded_args = {k: v for k, v in args.items() if k not in ("project_path", "capability_id")}
    return adapter.invoke_tool(capability_id, forwarded_args)


TOOL_HANDLERS = {
    "unigov_status": handle_unigov_status,
    "unigov_get_ready_tasks": handle_unigov_get_ready_tasks,
    "unigov_get_invariants": handle_unigov_get_invariants,
    "unigov_check_drift": handle_unigov_check_drift,
    "unigov_claim_task": handle_unigov_claim_task,
    "unigov_transition_task": handle_unigov_transition_task,
    "unigov_rollback_task": handle_unigov_rollback_task,
    "unigov_recover_state": handle_unigov_recover_state,
    "uniskill_route": handle_uniskill_route,
    "uniskill_ensure": handle_uniskill_ensure,
    "uniskill_eval": handle_uniskill_eval,
    "uniskill_run_script": handle_uniskill_run_script,
    "uniskill_status": handle_uniskill_status,
    "uniskill_extract": handle_uniskill_extract,
    "uniskill_compose": handle_uniskill_compose,
    "unigov_screen_render": handle_unigov_screen_render,
    "unigov_screen_diff": handle_unigov_screen_diff,
    "unigov_screen_verify": handle_unigov_screen_verify,
    "unigov_agent_register": handle_unigov_agent_register,
    "unigov_agent_revoke": handle_unigov_agent_revoke,
    "unigov_session_open": handle_unigov_session_open,
    "unigov_session_close": handle_unigov_session_close,
    "unigov_discover_tasks": handle_unigov_discover_tasks,
    "unigov_claim_governed_task": handle_unigov_claim_governed_task,
    "unigov_execution_start": handle_unigov_execution_start,
    "unigov_heartbeat": handle_unigov_heartbeat,
    "unigov_report_progress": handle_unigov_report_progress,
    "unigov_submit_evidence": handle_unigov_submit_evidence,
    "unigov_cancel_task": handle_unigov_cancel_task,
    "unigov_recover_execution": handle_unigov_recover_execution,
    "unigov_diagnostics": handle_unigov_diagnostics,
    "unigov_invoke": handle_unigov_invoke,
}


def dispatch_mcp_request(*args: Any, **kwargs: Any) -> Optional[Dict[str, Any]]:
    """Handles an individual JSON-RPC 2.0 MCP request.
    Supports both legacy dispatch_mcp_request(conn, req) and modern dispatch_mcp_request(req).
    """
    if len(args) == 2:
        req = args[1]
    elif len(args) == 1:
        req = args[0]
    else:
        req = kwargs.get("req", {})
    method = req.get("method")
    req_id = req.get("id")

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "tools": {},
                    "resources": {},
                },
                "serverInfo": {
                    "name": "unigov-mcp-server",
                    "version": "0.8.0",
                },
            },
        }

    elif method == "resources/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "resources": [
                    {
                        "uri": "unigov://capabilities",
                        "name": "UniGov Permitted Agent Capabilities",
                        "mimeType": "application/json",
                    },
                    {
                        "uri": "unigov://protocol",
                        "name": "UniGov Antigravity MCP Lifecycle Contract",
                        "mimeType": "application/json",
                    },
                ]
            },
        }

    elif method == "resources/read":
        from .mcp_lifecycle import (
            HUMAN_APPROVAL_REQUIRED_OPERATIONS,
            PERMITTED_AGENT_CAPABILITIES,
            SUPPORTED_MCP_PROTOCOL_VERSION,
        )

        uri = req.get("params", {}).get("uri", "")
        if uri == "unigov://capabilities":
            body = {
                "permitted_capabilities": sorted(PERMITTED_AGENT_CAPABILITIES),
                "human_approval_required_operations": sorted(HUMAN_APPROVAL_REQUIRED_OPERATIONS),
            }
        elif uri == "unigov://protocol":
            body = {
                "protocol_version": SUPPORTED_MCP_PROTOCOL_VERSION,
                "lifecycle_stages": [
                    "DISCOVERED",
                    "CLAIMED",
                    "AUTHORIZED",
                    "EXECUTING",
                    "EVIDENCE_SUBMITTED",
                    "VERIFYING",
                    "COMPLETED",
                ],
            }
        else:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": f"Unknown resource URI: {uri}"},
            }
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "contents": [
                    {"uri": uri, "mimeType": "application/json", "text": json.dumps(body, indent=2)}
                ]
            },
        }

    elif method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "tools": TOOLS_MANIFEST,
            },
        }

    elif method == "tools/call":
        params = req.get("params", {})
        name = params.get("name")
        args = params.get("arguments", {})

        handler = TOOL_HANDLERS.get(name)
        if not handler:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {
                    "code": -32601,
                    "message": f"Method / tool '{name}' not found.",
                },
            }

        try:
            result_data = handler(args)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(result_data, indent=2),
                        }
                    ],
                },
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "isError": True,
                "result": {
                    "content": [{"type": "text", "text": f"Execution error: {exc}"}],
                },
            }

    elif req_id is not None:
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {
                "code": -32601,
                "message": f"Unsupported method: {method}",
            },
        }

    return None


def run_mcp_server() -> None:
    """Runs the MCP server over stdio, processing newline-delimited JSON-RPC messages."""
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            resp = dispatch_mcp_request(req)
            if resp:
                sys.stdout.write(json.dumps(resp) + "\n")
                sys.stdout.flush()
        except Exception as exc:
            err_resp = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            sys.stdout.write(json.dumps(err_resp) + "\n")
            sys.stdout.flush()
