"""UniForge Autonomous Project Activator.

1-phrase zero-prompt activator that automatically introspects target workspace,
initializes UniGov, indexes UniMemory, runs UniVerify baseline scan,
binds UniWatch inotify sentinel, and presents a sovereign executive report.
"""

import os
import json
import logging
import sqlite3
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from rich.console import Console

from uniforge.sqlite_utils import connect_sqlite
from uniforge.workspace import init_workspace, get_workspace_status, install_git_hooks

console = Console()
logger = logging.getLogger(__name__)


def _detect_project_name(abs_root: Path) -> str:
    """Detect canonical project name from package.json, Cargo.toml, or Gradle settings."""
    project_name = abs_root.name
    pkg_json = abs_root / "package.json"
    if pkg_json.exists():
        try:
            data = json.loads(pkg_json.read_text(encoding="utf-8"))
            if data.get("name"):
                return str(data["name"])
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Failed to parse package.json at %s: %s", pkg_json, exc)

    cargo_toml = abs_root / "Cargo.toml"
    if cargo_toml.exists():
        try:
            for line in cargo_toml.read_text(encoding="utf-8").splitlines():
                if line.strip().startswith("name ="):
                    return line.split("=")[1].strip().strip('"').strip("'")
        except (OSError, IndexError) as exc:
            logger.warning("Failed to parse Cargo.toml at %s: %s", cargo_toml, exc)

    for s_file in ["settings.gradle.kts", "settings.gradle"]:
        settings_path = abs_root / s_file
        if not settings_path.exists():
            continue
        try:
            for line in settings_path.read_text(encoding="utf-8").splitlines():
                if "rootProject.name" in line and "=" in line:
                    return line.split("=")[1].strip().strip('"').strip("'")
        except (OSError, IndexError) as exc:
            logger.warning("Failed to parse %s: %s", settings_path, exc)
    return project_name


def _detect_project_objective(abs_root: Path, project_name: str) -> str:
    """Detect project objective from README.md or fall back to standard description."""
    objective = f"Sovereign Engineering & Autonomous Production OS for {project_name}"
    readme = abs_root / "README.md"
    if not readme.exists():
        return objective
    try:
        lines = [ln.strip() for ln in readme.read_text(encoding="utf-8").splitlines() if ln.strip()]
        for ln in lines:
            if not ln.startswith("#") and len(ln) > 10:
                return ln
    except OSError as exc:
        logger.warning("Failed to read README.md at %s: %s", readme, exc)
    return objective


def _detect_stack_desc(abs_root: Path) -> str:
    """Detect technology stack tags from workspace manifest files."""
    stack_tags: List[str] = []
    if (abs_root / "build.gradle.kts").exists() or (abs_root / "build.gradle").exists() or any(abs_root.glob("*/build.gradle*")):
        stack_tags.append("Android / Kotlin / Gradle")
    if (abs_root / "package.json").exists():
        stack_tags.append("Node.js / TypeScript")
    if (abs_root / "pyproject.toml").exists() or (abs_root / "requirements.txt").exists():
        stack_tags.append("Python")
    if (abs_root / "Cargo.toml").exists():
        stack_tags.append("Rust / Cargo")
    return " + ".join(stack_tags) if stack_tags else "Universal Software Project"


def introspect_project_metadata(root_path: Path) -> Dict[str, Any]:
    """Automatically introspects project name, objective, stack, and domain invariants."""
    abs_root = root_path.resolve()
    project_name = _detect_project_name(abs_root)
    objective = _detect_project_objective(abs_root, project_name)
    stack_desc = _detect_stack_desc(abs_root)

    constraints = [
        "Constitutional Law-000: Zero Shortcuts, Zero @Suppress allowed.",
        "Universal Portability: Zero hardcoded project paths; dynamic relative workspace resolution.",
    ]
    text_corpus = (project_name + " " + objective).lower()
    if any(k in text_corpus for k in ["pos", "retail", "bill", "invoice", "ledger", "finance", "emi", "guard", "payment", "bank"]):
        constraints.append("Law ACC-001: 64-Bit Integer Paise Math using Long (Zero floating point math).")
    if "Android" in stack_desc:
        constraints.append("WCAG 2.2 AA/AAA: 48x48dp minimum touch target bounding boxes.")
        constraints.append("Android 15+ System Bar Insets & Edge-to-Edge mandatory compliance.")

    return {
        "project_name": project_name,
        "objective": objective,
        "stack": stack_desc,
        "constraints": constraints,
    }


def _run_with_timeout(
    fn: Any, timeout_seconds: float, label: str, *, on_timeout: Any = None
) -> Tuple[bool, Any, Optional[str]]:
    """Execute a potentially blocking pillar scan in a daemon thread with bounded timeout.

    Using a daemon thread instead of ThreadPoolExecutor ensures Python's atexit
    handler never hangs waiting on timed-out background scans.
    """
    import threading

    state: Dict[str, Any] = {"done": False, "result": None, "error": None}

    def _runner() -> None:
        try:
            state["result"] = fn()
        except Exception as exc:
            state["error"] = f"{label} failed: {exc}"
        finally:
            state["done"] = True

    t = threading.Thread(target=_runner, name=f"uniforge-{label}", daemon=True)
    t.start()
    t.join(timeout=timeout_seconds)
    if not state["done"]:
        if on_timeout is not None:
            on_timeout()
            t.join(timeout=0.5)
        return False, None, f"{label} timed out after {timeout_seconds:.1f}s"
    if state["error"] is not None:
        return False, None, str(state["error"])
    return True, state["result"], None


def _iter_code_files_pruned(abs_root: Path, ignores: set) -> List[str]:
    """Walk workspace while pruning ignored and heavy build directories early."""
    from unigov.baseline import should_ignore_path
    from unigov.constants import is_code_file, normalize_posix_path

    prune_dirs = {
        ".git",
        ".gradle",
        "build",
        "node_modules",
        "__pycache__",
        ".venv",
        "venv",
        "dist",
        "target",
        ".idea",
        ".cxx",
    } | set(ignores)
    unmapped: List[str] = []
    for dirpath, dirnames, filenames in os.walk(abs_root):
        rel_dir = Path(dirpath).relative_to(abs_root)
        dirnames[:] = [
            d for d in dirnames
            if d not in prune_dirs and not should_ignore_path(rel_dir / d, ignores)
        ]
        for fname in filenames:
            p = Path(dirpath) / fname
            rel_p = p.relative_to(abs_root)
            if is_code_file(p) and not should_ignore_path(rel_p, ignores):
                unmapped.append(normalize_posix_path(rel_p))
    return unmapped


def _sync_unigov_tasks(abs_root: Path, *, timeout_seconds: float = 10.0) -> Dict[str, Any]:
    """Ingest AGENTS.md if DAG is empty and safely sync unmapped workspace files into BASELINE-AUTO-SYNC."""
    def _do_sync() -> int:
        from unigov.baseline import load_unigovernor_ignores
        from unigov.constants import normalize_posix_path
        from unigov.db import resolve_gov_dir

        gov_dir = resolve_gov_dir(abs_root)
        c = connect_sqlite(gov_dir / "state.db", timeout=min(timeout_seconds, 5.0))
        try:
            task_count = c.execute("SELECT count(*) FROM tasks").fetchone()[0]
            if task_count == 0 and (abs_root / "AGENTS.md").exists():
                from unigov.ingest import ingest_path

                c.close()
                try:
                    ingest_path(abs_root / "AGENTS.md", auto_approve=True, offline=True)
                except SystemExit:
                    pass
                c = connect_sqlite(gov_dir / "state.db", timeout=min(timeout_seconds, 5.0))
                task_count = c.execute("SELECT count(*) FROM tasks").fetchone()[0]

            ignores = load_unigovernor_ignores(abs_root)
            tracked = set()
            for row in c.execute("SELECT target_files_json FROM tasks").fetchall():
                raw_json = (row[0] or "").strip()
                if not raw_json:
                    continue
                try:
                    parsed = json.loads(raw_json)
                    if isinstance(parsed, list):
                        for tf in parsed:
                            if tf:
                                tracked.add(normalize_posix_path(tf))
                    elif isinstance(parsed, str) and parsed:
                        tracked.add(normalize_posix_path(parsed))
                except json.JSONDecodeError as row_exc:
                    if not raw_json.startswith(("[", "{")):
                        tracked.add(normalize_posix_path(raw_json))
                    else:
                        logger.warning("Ignoring malformed target_files_json row in state.db: %s", row_exc)

            unmapped = [norm for norm in _iter_code_files_pruned(abs_root, ignores) if norm not in tracked]
            if unmapped:
                existing_base = c.execute("SELECT target_files_json FROM tasks WHERE task_id = 'BASELINE-AUTO-SYNC'").fetchone()
                if existing_base:
                    base_raw = (existing_base[0] or "").strip() or "[]"
                    try:
                        base_list = json.loads(base_raw)
                    except json.JSONDecodeError:
                        base_list = []
                    merged = sorted(set(base_list) | set(unmapped))
                    c.execute("UPDATE tasks SET target_files_json = ? WHERE task_id = 'BASELINE-AUTO-SYNC'", (json.dumps(merged),))
                else:
                    c.execute(
                        "INSERT INTO tasks (task_id, level, layer, title, description, status, target_files_json, is_baseline) "
                        "VALUES ('BASELINE-AUTO-SYNC', 'MILESTONE', 'CORE', 'Auto-Synced Codebase Baseline', 'Auto-registered workspace files', 'COMPLETED', ?, 1)",
                        (json.dumps(sorted(unmapped)),),
                    )
                c.commit()
                task_count = c.execute("SELECT count(*) FROM tasks").fetchone()[0]
            return int(task_count)
        finally:
            c.close()

    ok, result, err = _run_with_timeout(_do_sync, timeout_seconds, "unigov-baseline-sync")
    if not ok:
        logger.error("UniGov baseline sync failed for %s: %s", abs_root, err)
        return {"ok": False, "task_count": 0, "error": err}
    return {"ok": True, "task_count": int(result), "error": None}


def _scan_runtime_pillars(abs_root: Path, *, timeout_seconds: float = 5.0) -> Dict[str, Any]:
    """Run UniMemory, UniVerify git diff, and UniWatch health checks with bounded timeouts."""
    memory_facts, symbols_indexed = 0, 0
    degraded_pillars: List[str] = []

    import threading

    cancel_flag = threading.Event()
    eng_ref: List[Any] = []

    def _mem_scan() -> Tuple[int, int]:
        from uniforge.memory_routing import open_project_memory_engine, sanitize_project_id

        if cancel_flag.is_set():
            return 0, 0
        eng = open_project_memory_engine(abs_root, register_if_missing=True)
        eng_ref.append(eng)
        eng.conn.set_progress_handler(lambda: 1 if cancel_flag.is_set() else 0, 500)
        try:
            key_docs = [
                p.name
                for p in (abs_root / "README.md", abs_root / "pyproject.toml")
                if p.is_file()
            ]
            sync_res: Dict[str, Any] = {"discovered": 0}
            if key_docs:
                sync_res = eng.sync_project_knowledge(
                    abs_root,
                    project_scope=sanitize_project_id(abs_root.name),
                    target_files=key_docs,
                )
            doc = eng.doctor()
            if not cancel_flag.is_set():
                try:
                    from uniforge.unimemory_prompt_sync import sync_fast_project_artifacts

                    sync_fast_project_artifacts(abs_root)
                except (ImportError, OSError, sqlite3.Error, RuntimeError, ValueError) as exc:
                    logger.debug("Fast Tier 2 prompt artifact sync skipped for %s: %s", abs_root.name, exc)
            return int(doc.get("active_semantic_facts_count", 0)), int(sync_res.get("discovered", 0))
        finally:
            eng.close()

    def _abort_mem_scan() -> None:
        cancel_flag.set()
        for eng in eng_ref:
            try:
                eng.conn.interrupt()
            except sqlite3.Error as exc:
                logger.debug("UniMemory interrupt skipped: %s", exc)

    from concurrent.futures import ThreadPoolExecutor

    mem_timeout = max(float(timeout_seconds), 1.0)

    def _run_mem() -> Tuple[Optional[Tuple[int, int]], Optional[str]]:
        ok, res, err = _run_with_timeout(
            _mem_scan, mem_timeout, "unimemory-sync", on_timeout=_abort_mem_scan
        )
        return (res if ok else None), err

    def _run_verify() -> Tuple[bool, List[str]]:
        v_clean, v_list = True, []
        try:
            if (abs_root / ".git").exists():
                proc = subprocess.run(
                    ["git", "-C", str(abs_root), "diff", "--cached"],
                    capture_output=True,
                    text=True,
                    timeout=min(timeout_seconds, 5.0),
                )
                for sc in ["@Suppress", "@ts-ignore", "eslint-disable"]:
                    if sc in proc.stdout:
                        v_list.append(f"Shortcut detected: {sc}")
                        v_clean = False
        except (OSError, subprocess.SubprocessError) as exc:
            logger.warning("UniVerify baseline scan skipped for %s: %s", abs_root, exc)
        return v_clean, v_list

    def _run_watch() -> bool:
        try:
            from uniwatch.engine import UniWatchEngine

            return UniWatchEngine.doctor().get("status") == "HEALTHY"
        except (ImportError, OSError, RuntimeError) as exc:
            logger.warning("UniWatch doctor check failed: %s", exc)
            return False

    def _chg_scan() -> int:
        res = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=str(abs_root),
            capture_output=True,
            text=True,
            timeout=5,
        )
        if res.returncode != 0:
            return 0
        return len([ln for ln in res.stdout.splitlines() if ln.strip()])

    def _run_chg() -> int:
        ok, res, err = _run_with_timeout(_chg_scan, timeout_seconds, "change-tracker")
        if ok and res is not None:
            return int(res)
        if err:
            logger.debug("Uncommitted change scan degraded: %s", err)
        return 0

    def _run_kotlin() -> Dict[str, Any]:
        if "Kotlin" not in _detect_stack_desc(abs_root):
            return {}

        def _kotlin_scan() -> Dict[str, Any]:
            from uniforge.kotlin_wiring import build_kotlin_wiring_graph

            return build_kotlin_wiring_graph(abs_root).get("counts", {})

        kt_ok, kt_res, kt_err = _run_with_timeout(_kotlin_scan, timeout_seconds, "kotlin-wiring")
        if kt_ok and kt_res is not None:
            return kt_res
        if kt_err:
            logger.debug("Kotlin wiring graph degraded: %s", kt_err)
        return {}

    with ThreadPoolExecutor(max_workers=5) as pool:
        f_mem = pool.submit(_run_mem)
        f_ver = pool.submit(_run_verify)
        f_watch = pool.submit(_run_watch)
        f_chg = pool.submit(_run_chg)
        f_kt = pool.submit(_run_kotlin)

        mem_res, mem_err = f_mem.result()
        if mem_res is not None:
            memory_facts, symbols_indexed = mem_res
        elif mem_err:
            logger.warning("UniMemory scan degraded for %s: %s", abs_root, mem_err)
            degraded_pillars.append(f"UniMemory: {mem_err}")

        verify_clean, violations = f_ver.result()
        watch_active = f_watch.result()
        uncommitted_count = f_chg.result()
        wiring_counts = f_kt.result()

    return {
        "memory_symbols": symbols_indexed,
        "memory_facts": memory_facts,
        "verify_clean": verify_clean,
        "violations": violations,
        "watch_active": watch_active,
        "uncommitted_changes_logged": uncommitted_count,
        "wiring_counts": wiring_counts,
        "degraded_pillars": degraded_pillars,
    }


def activate_project(
    root_path: Path = Path("."),
    *,
    scan_timeout_seconds: float = 5.0,
    sync_timeout_seconds: float = 10.0,
) -> Dict[str, Any]:
    """Orchestrates the 5-Stage Autonomous Activation Pipeline with fail-closed governance."""
    abs_root = root_path.resolve()
    meta = introspect_project_metadata(abs_root)
    status = get_workspace_status(abs_root)
    errors: List[str] = []

    if status["status"] == "UNINITIALIZED":
        init_res = init_workspace(
            project_path=abs_root,
            project_name=meta["project_name"],
            objective=meta["objective"],
            constraints=meta["constraints"],
        )
        gov_status = "INITIALIZED"
        hook_status = init_res["git_hook_installed"]
        constraints = init_res["hard_constraints"]
    else:
        gov_status = "ACTIVE"
        hook_status = install_git_hooks(abs_root)
        constraints = status["hard_constraints"]
        meta["project_name"] = status["project_name"]
        meta["objective"] = status["core_objective"]

    sync_res = _sync_unigov_tasks(abs_root, timeout_seconds=sync_timeout_seconds)
    if not sync_res["ok"]:
        gov_status = "FAILED"
        errors.append(str(sync_res["error"]))

    pillars = _scan_runtime_pillars(abs_root, timeout_seconds=scan_timeout_seconds)
    ready = bool(sync_res["ok"] and gov_status in ("INITIALIZED", "ACTIVE"))

    memory_handoff: Dict[str, Any] = {}
    project_mem_db = abs_root / ".unigov" / "project_memory.db"
    if project_mem_db.is_file():
        try:
            from uniforge.unimemory_prompt_sync import recall_two_tier

            recalled = recall_two_tier(meta["objective"], abs_root, limit_per_tier=3)
            if isinstance(recalled, dict):
                memory_handoff = recalled
        except (ImportError, OSError, sqlite3.Error, RuntimeError, ValueError) as exc:
            logger.debug("activate_project memory_handoff skipped for %s: %s", abs_root.name, exc)

    result: Dict[str, Any] = {
        "ready": ready,
        "project_name": meta["project_name"],
        "project_path": str(abs_root),
        "objective": meta["objective"],
        "stack": meta["stack"],
        "gov_status": gov_status,
        "git_hook": hook_status,
        "task_count": sync_res["task_count"],
        "constraints": constraints,
        "errors": errors,
        **pillars,
    }
    if memory_handoff:
        result["memory_handoff"] = memory_handoff
    return result
