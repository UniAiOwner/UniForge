"""UniForge Workspace Manager.

Provides 1-click sovereign workspace initialization, status aggregation,
and drift detection for any target project.
"""

import json
import logging
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional
from rich.console import Console
from unigov.db import init_workspace_folders, get_db, resolve_gov_dir
from uniforge.sqlite_utils import connect_sqlite

console = Console()
logger = logging.getLogger(__name__)


def init_workspace(
    project_path: Path,
    project_name: str,
    objective: str,
    constraints: Optional[List[str]] = None
) -> Dict[str, Any]:
    """Initializes a target directory as a sovereign UniForge / UniGov workspace."""
    abs_path = project_path.resolve()
    abs_path.mkdir(parents=True, exist_ok=True)
    
    # 1. Initialize .unigov governance folders
    gov_dir = init_workspace_folders(abs_path)
    
    # 2. Initialize state.db and project_vision table
    conn = get_db(abs_path, require_init=False)
    
    hard_constraints = constraints or [
        "Constitutional Law-000: Zero Shortcuts, Zero @Suppress allowed.",
        "Law ACC-001: 64-Bit Integer Paise Math using Long (Zero floating point math).",
        "Universal Portability: Zero hardcoded project paths; dynamic relative workspace resolution.",
    ]
    
    conn.execute(
        "INSERT OR REPLACE INTO project_vision (id, project_name, core_objective, hard_constraints_json) VALUES (1, ?, ?, ?)",
        (project_name, objective, json.dumps(hard_constraints))
    )
    conn.commit()
    conn.close()
    
    # 3. Install git pre-commit and post-commit hooks if git repo exists
    hook_installed = install_git_hooks(abs_path)

    return {
        "status": "INITIALIZED",
        "project_name": project_name,
        "project_path": str(abs_path),
        "gov_dir": str(gov_dir),
        "hard_constraints": hard_constraints,
        "git_hook_installed": hook_installed,
    }


def install_git_hooks(project_path: Path) -> bool:
    """Install sovereign UniGov pre-commit and post-commit change-tracking hooks."""
    abs_path = Path(project_path).resolve()
    git_dir = abs_path / ".git"
    if not git_dir.exists():
        return False
    try:
        hooks_dir = git_dir / "hooks"
        hooks_dir.mkdir(parents=True, exist_ok=True)

        pre_hook = hooks_dir / "pre-commit"
        pre_script = """#!/bin/sh
# ⬢ UniGov & UniSkill Sovereign Dual Invariant Pre-Commit Gate
set -e

# 1. UniGov Deterministic Drift Check (fast, no LLM stall on local commits)
if command -v unigov >/dev/null 2>&1; then
    unigov check-drift --staged --skip-llm
fi

# 2. UniSkill Constitutional Invariants Audit (only when skill files are staged)
if command -v uniskill >/dev/null 2>&1; then
    if git diff --cached --name-only | grep -qE '(^|/)(packages/uniskill|skills)/'; then
        uniskill audit
    fi
fi

# 3. Hierarchical README Coverage & Relative-Link Gate (when enforced in AGENTS.md)
if command -v uniforge >/dev/null 2>&1 && [ -f AGENTS.md ] && grep -q "evolve docs --strict" AGENTS.md; then
    uniforge evolve docs --strict >/dev/null
fi

echo "✔ Pre-commit Gate Passed: Clean Architecture & 0-Suppress Invariants."
"""
        pre_hook.write_text(pre_script, encoding="utf-8")
        pre_hook.chmod(0o755)

        post_hook = hooks_dir / "post-commit"
        post_script = """#!/bin/sh
# ⬢ UniForge Sovereign Post-Commit Change-Reason & Memory Sync Hook
if command -v uniforge >/dev/null 2>&1; then
    uniforge record-commit --root . >/dev/null 2>&1 || true
fi
"""
        post_hook.write_text(post_script, encoding="utf-8")
        post_hook.chmod(0o755)
        return True
    except OSError as exc:
        logger.warning("Failed to install git hooks at %s: %s", git_dir, exc)
        return False


def get_workspace_status(project_path: Path) -> Dict[str, Any]:
    """Aggregates status from UniGov, UniMemory, and UniWatch for the target project."""
    abs_path = project_path.resolve()
    gov_dir = resolve_gov_dir(abs_path)
    db_file = gov_dir / "state.db"
    
    if not db_file.exists():
        return {
            "status": "UNINITIALIZED",
            "project_path": str(abs_path),
            "message": f"Workspace not initialized at {abs_path}. Run 'uniforge init' first.",
        }
    
    conn = connect_sqlite(db_file, row_factory=sqlite3.Row)
    try:
        vision_row = conn.execute("SELECT project_name, core_objective, hard_constraints_json FROM project_vision WHERE id = 1").fetchone()
        if not vision_row:
            return {"status": "UNINITIALIZED", "project_path": str(abs_path)}
        
        task_rows = conn.execute("SELECT status, count(*) as cnt FROM tasks GROUP BY status").fetchall()
        counts = {r["status"]: r["cnt"] for r in task_rows}
        
        return {
            "status": "INITIALIZED",
            "project_name": vision_row["project_name"],
            "core_objective": vision_row["core_objective"],
            "hard_constraints": json.loads(vision_row["hard_constraints_json"] or "[]"),
            "task_counts": counts,
            "project_path": str(abs_path),
        }
    except (sqlite3.OperationalError, sqlite3.DatabaseError):
        return {"status": "UNINITIALIZED", "project_path": str(abs_path)}
    finally:
        conn.close()

