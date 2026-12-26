"""Core UniGov, UniSkill, and Screen Renderer MCP tool handlers."""

from __future__ import annotations

import json
import sqlite3
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from .db import resolve_gov_dir
from .drift import SECRET_SIGNATURES

_uniskill_src = Path(__file__).resolve().parents[3] / "uniskill" / "src"
if _uniskill_src.exists() and str(_uniskill_src) not in sys.path:
    sys.path.insert(0, str(_uniskill_src))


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
    limit = args.get("limit", 5)
    if not isinstance(limit, int) or isinstance(limit, bool) or limit <= 0:
        return {
            "status": "ERROR",
            "error": "Invalid 'limit': must be a positive integer.",
        }
    conn, err = _get_project_db(args)
    if err:
        return err
    try:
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
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    except (subprocess.TimeoutExpired, OSError) as exc:
        return {
            "status": "ERROR",
            "checked_path": target_dir,
            "is_clean": False,
            "violations": [f"git diff failed: {exc}"],
        }
    if proc.returncode != 0:
        err_msg = (proc.stderr or "").strip() or f"exit code {proc.returncode}"
        return {
            "status": "ERROR",
            "checked_path": target_dir,
            "is_clean": False,
            "violations": [f"git diff returned non-zero ({proc.returncode}): {err_msg}"],
        }
    diff_text = proc.stdout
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
        profile=args.get("profile"),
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


