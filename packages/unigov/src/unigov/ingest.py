import hashlib
import json
import re
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel

from .constants import normalize_posix_path
from .db import get_db, resolve_gov_dir
from .llm import generate_structured
from .models import ExtractedTask, MultiDocAnalysis
from .vision_plan_sync import VISION_PLAN_DIR_NAME, sync_vision_and_plan

console = Console()

INGEST_IGNORE_DIRS = {
    VISION_PLAN_DIR_NAME,
    ".unigov",
    ".antigravity",
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
}


def detect_android_gradle_context(project_root: Path) -> dict:
    """Detect Android Gradle project layout, namespace, and canonical unit test task."""
    root = project_root.resolve()
    has_gradlew = (root / "gradlew").is_file()
    gradle_files = [root / "app" / "build.gradle.kts", root / "app" / "build.gradle", root / "build.gradle.kts"]
    is_android = False
    namespace: Optional[str] = None

    for gf in gradle_files:
        if not gf.is_file():
            continue
        text = gf.read_text(encoding="utf-8", errors="ignore")
        if any(tok in text for tok in ("com.android.application", "com.android.library", "android {")):
            is_android = True
        if namespace is None:
            m = re.search(r'(?:namespace|applicationId)\s*[= ]\s*["\']([a-zA-Z0-9_.]+)["\']', text)
            if m:
                namespace = m.group(1)

    return {
        "is_android_gradle": is_android and (has_gradlew or (root / "app").is_dir()),
        "has_gradlew": has_gradlew,
        "namespace": namespace,
        "unit_test_task": "testDebugUnitTest" if is_android else "test",
    }


def normalize_verify_cmd(verify_cmd: Optional[str], project_root: Path) -> Optional[str]:
    """Normalize Gradle verification commands for Android projects (e.g. test -> testDebugUnitTest)."""
    if not verify_cmd or not verify_cmd.strip():
        return verify_cmd
    ctx = detect_android_gradle_context(project_root)
    if not ctx["is_android_gradle"]:
        return verify_cmd
    # Replace generic `./gradlew test` or `gradle test` with `./gradlew testDebugUnitTest`
    normalized = re.sub(
        r"^(\./gradlew|gradlew|gradle)\s+test(?=\s|$)",
        r"\1 testDebugUnitTest",
        verify_cmd.strip(),
    )
    return normalized


def _collect_markdown_files(target: Path) -> list[Path]:
    if not target.is_dir():
        return [target] if target.suffix.lower() == ".md" else []
    files: list[Path] = []
    for f in sorted(target.rglob("*.md")):
        if any(part in INGEST_IGNORE_DIRS for part in f.parts):
            continue
        files.append(f)
    return files


def _parse_markdown_offline(md_files: list[Path]) -> MultiDocAnalysis:
    """Deterministic zero-LLM markdown parser for structured milestones, tasks, and constraints."""
    constraints: list[str] = []
    tasks: list[ExtractedTask] = []
    objectives: list[str] = []
    current_milestone: Optional[str] = None
    current_module: Optional[str] = None
    in_constraints = False
    task_counter = 0
    milestone_counter = 0
    module_counter = 0

    for f in md_files:
        text = f.read_text(encoding="utf-8", errors="ignore")
        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            lower = line.lower()
            if line.startswith("# "):
                objectives.append(line[2:].strip())
                in_constraints = False
                continue
            if line.startswith("## "):
                heading = line[3:].strip()
                if "constraint" in heading.lower() or "rule" in heading.lower() or "invariant" in heading.lower():
                    in_constraints = True
                    continue
                in_constraints = False
                milestone_counter += 1
                m_id = f"M{milestone_counter}"
                current_milestone = m_id
                current_module = None
                tasks.append(
                    ExtractedTask(
                        task_id=m_id,
                        parent_id=None,
                        level="MILESTONE",
                        title=heading,
                        description=f"Extracted from {f.name}",
                    )
                )
                continue
            if line.startswith("### "):
                heading = line[4:].strip()
                if "constraint" in heading.lower() or "rule" in heading.lower():
                    in_constraints = True
                    continue
                in_constraints = False
                module_counter += 1
                mod_id = f"MOD-{module_counter}"
                current_module = mod_id
                tasks.append(
                    ExtractedTask(
                        task_id=mod_id,
                        parent_id=current_milestone,
                        level="MODULE",
                        title=heading,
                        description=f"Extracted from {f.name}",
                    )
                )
                continue
            if in_constraints and line.startswith(("- ", "* ")):
                constraints.append(line[2:].strip())
                continue

            m_task = re.match(r"^[-*]\s+\[[ xX]\]\s+(?:\*\*([A-Za-z0-9_-]+)\*\*[:\s-]+)?(.+)$", line)
            if m_task:
                task_counter += 1
                tid = m_task.group(1) or f"TASK-{task_counter:03d}"
                title = m_task.group(2).strip()
                tasks.append(
                    ExtractedTask(
                        task_id=tid,
                        parent_id=current_module or current_milestone,
                        level="TASK",
                        title=title,
                        description=f"Extracted offline from {f.name}",
                    )
                )
            elif lower.startswith("constraint:"):
                constraints.append(line.split(":", 1)[1].strip())

    return MultiDocAnalysis(
        merged_objective=" | ".join(dict.fromkeys(objectives)) or "Project Vision & Plan",
        hard_constraints=list(dict.fromkeys(constraints)),
        conflicts=[],
        tasks=tasks,
    )


def detect_dag_cycles(tasks: list) -> list[list[str]]:
    """Detects circular dependency paths in WBS tasks.

    Returns a list of cycle paths, e.g. [['T1', 'T2', 'T1']].
    """
    adj: dict[str, list[str]] = {t.task_id: list(t.depends_on) for t in tasks}
    cycles: list[list[str]] = []
    visited: dict[str, int] = {}  # 0: unvisited, 1: visiting (stack), 2: visited
    path_stack: list[str] = []

    def dfs(node: str):
        visited[node] = 1
        path_stack.append(node)

        for dep in adj.get(node, []):
            if visited.get(dep, 0) == 0:
                dfs(dep)
            elif visited.get(dep, 0) == 1:
                # Cycle found
                if dep in path_stack:
                    cycle_start = path_stack.index(dep)
                    cycle_path = path_stack[cycle_start:] + [dep]
                    cycles.append(cycle_path)

        path_stack.pop()
        visited[node] = 2

    for t in tasks:
        if visited.get(t.task_id, 0) == 0:
            dfs(t.task_id)

    return cycles


def ingest_path(
    target: Path,
    model: Optional[str] = None,
    provider: Optional[str] = None,
    auto_approve: bool = False,
    auto_reconcile: bool = False,
    offline: bool = False,
) -> None:
    if not target.exists():
        console.print(f"[bold red]Error:[/bold red] Path not found: {target}")
        raise typer.Exit(1)

    md_files = _collect_markdown_files(target)
    if not md_files:
        console.print("[yellow]No markdown (.md) files found to ingest.[/yellow]")
        return

    conn = get_db()
    changed_corpus = []
    unchanged_paths = []
    changed_files = []
    current_paths = {f.as_posix() for f in md_files}

    for f in md_files:
        text = f.read_text(encoding="utf-8")
        f_hash = hashlib.sha256(text.encode()).hexdigest()
        row = conn.execute("SELECT file_hash FROM ingested_docs WHERE file_path = ?", (f.as_posix(),)).fetchone()
        if not row or row["file_hash"] != f_hash:
            changed_files.append((f, f_hash))
            changed_corpus.append(f"=== CHANGED FILE: {f.as_posix()} ===\n{text}\n")
        else:
            unchanged_paths.append(f.as_posix())

    # Prune deleted docs from ingested_docs
    existing_doc_rows = conn.execute("SELECT file_path FROM ingested_docs").fetchall()
    deleted_docs = [r["file_path"] for r in existing_doc_rows if r["file_path"] not in current_paths]
    if deleted_docs:
        with conn:
            conn.executemany("DELETE FROM ingested_docs WHERE file_path = ?", [(p,) for p in deleted_docs])

    if not changed_files and not deleted_docs:
        console.print("[green]All documentation is up to date. Zero changes detected.[/green]")
        return

    try:
        project_root = resolve_gov_dir(target if target.is_dir() else target.parent).parent
    except Exception:
        project_root = (target if target.is_dir() else target.parent).resolve()

    android_ctx = detect_android_gradle_context(project_root)
    stack_hint = ""
    if android_ctx["is_android_gradle"]:
        ns_note = f", namespace={android_ctx['namespace']}" if android_ctx["namespace"] else ""
        stack_hint = (
            f"\n    PROJECT STACK: Android Gradle{ns_note}. "
            "Use `./gradlew testDebugUnitTest --tests ...` (NEVER `./gradlew test`) for unit test verify_cmd.\n"
        )

    console.print(f"[cyan]Auditing {len(md_files)} doc(s) ({len(changed_files)} changed)...[/cyan]")
    if offline:
        analysis = _parse_markdown_offline(md_files)
    else:
        existing_ids = [r["task_id"] for r in conn.execute("SELECT task_id FROM tasks ORDER BY rowid ASC").fetchall()]
        prompt = f"""
    You are a Principal Software Architect analyzing project documentation.
    1. Cross-reference changed documents below and detect any CONTRADICTIONS between files.
    2. Extract non-negotiable architectural hard constraints.
    3. Decompose the plan into a deduplicated hierarchical Work Breakdown Structure (MILESTONE -> MODULE -> TASK).
    4. Leaf TASK items must be atomic (1-3 files) with clear target_files and shell verify_cmd where applicable.
{stack_hint}
    EXISTING TASK IDS (preserve IDs where applicable): {', '.join(existing_ids[:100]) or 'None'}
    UNCHANGED DOCS (already indexed): {', '.join(unchanged_paths) or 'None'}

    CHANGED DOCUMENTATION SUITE:
    {''.join(changed_corpus)}
    """
        try:
            analysis = generate_structured(
                conn,
                "ingest",
                prompt,
                MultiDocAnalysis,
                complexity="fast",
                model=model,
                provider=provider,
            )
        except Exception as exc:
            console.print(f"[yellow]LLM ingest unavailable ({exc}); falling back to deterministic offline markdown parser.[/yellow]")
            analysis = _parse_markdown_offline(md_files)

    if analysis.conflicts:
        console.print(Panel("[bold red]CROSS-DOCUMENT CONFLICTS DETECTED[/bold red]", border_style="red"))
        for idx, c in enumerate(analysis.conflicts, 1):
            console.print(f"\n[bold yellow]{idx}. {c.topic}[/bold yellow]")
            console.print(f"   • [cyan]{c.doc_a}[/cyan]: {c.claim_a}")
            console.print(f"   • [cyan]{c.doc_b}[/cyan]: {c.claim_b}")
            console.print(f"   • [green]Recommended Resolution[/green]: {c.recommended_resolution}")

        if not auto_approve and not typer.confirm("\nAccept recommended resolutions and continue?"):
            console.print("[yellow]Aborted. Update your docs manually and re-run ingest.[/yellow]")
            raise typer.Exit(1)

    cycles = detect_dag_cycles(analysis.tasks)
    if cycles:
        console.print(Panel("[bold red]DAG DEPENDENCY CYCLE DETECTED[/bold red]", border_style="red"))
        for idx, c in enumerate(cycles, 1):
            cycle_str = " -> ".join(c)
            console.print(f"[bold yellow]{idx}. Cycle detected:[/bold yellow] [red]{cycle_str}[/red]")

        console.print("\n[yellow]Circular dependencies will cause a permanent deadlock in the execution state machine.[/yellow]")
        if auto_approve or typer.confirm("Automatically break circular dependency back-edges?", default=True):
            for c in cycles:
                if len(c) >= 2:
                    from_task, to_task = c[-2], c[-1]
                    for t in analysis.tasks:
                        if t.task_id == from_task and to_task in t.depends_on:
                            t.depends_on.remove(to_task)
                            console.print(f"[green]Auto-Resolved:[/green] Removed circular back-edge: {from_task} -> {to_task}")
        else:
            console.print("[yellow]Aborted. Please resolve circular dependencies in documentation.[/yellow]")
            raise typer.Exit(1)

    console.print(Panel(
        "[bold]Extracted Hard Constraints:[/bold]\n" +
        ("\n".join(f"• {c}" for c in analysis.hard_constraints) or "None") +
        f"\n\n[bold]Extracted WBS Nodes:[/bold] {len(analysis.tasks)}",
        title="Plan Preview (Human Always Decides)",
        border_style="cyan",
    ))

    if not auto_approve and not typer.confirm("Commit these constraints and DAG tasks to .antigravity/state.db?"):
        console.print("[yellow]Aborted by user.[/yellow]")
        return

    with conn:
        old_row = conn.execute("SELECT hard_constraints_json FROM project_vision WHERE id = 1").fetchone()
        merged_constraints = sorted(list(set(json.loads(old_row["hard_constraints_json"]) + analysis.hard_constraints)))
        conn.execute(
            "UPDATE project_vision SET hard_constraints_json = ?, updated_at = CURRENT_TIMESTAMP WHERE id = 1",
            (json.dumps(merged_constraints),),
        )

        new_task_ids = {t.task_id for t in analysis.tasks}
        stale_pending = [
            r["task_id"]
            for r in conn.execute("SELECT task_id FROM tasks WHERE status = 'PENDING'").fetchall()
            if r["task_id"] not in new_task_ids
        ]
        if stale_pending:
            protected_ids: set[str] = {
                r[0]
                for r in conn.execute(
                    "SELECT DISTINCT parent_id FROM tasks WHERE parent_id IS NOT NULL"
                ).fetchall()
            }
            for ref_table in ("audit_logs", "git_checkpoints", "task_leases"):
                exists = conn.execute(
                    "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
                    (ref_table,),
                ).fetchone()
                if exists:
                    protected_ids.update(
                        r[0]
                        for r in conn.execute(
                            f"SELECT DISTINCT task_id FROM {ref_table} WHERE task_id IS NOT NULL"
                        ).fetchall()
                    )
            deletable_pending = [tid for tid in stale_pending if tid not in protected_ids]
            if deletable_pending:
                conn.executemany(
                    "DELETE FROM task_dependencies WHERE task_id = ? OR depends_on_task_id = ?",
                    [(tid, tid) for tid in deletable_pending],
                )
                conn.executemany(
                    "DELETE FROM tasks WHERE task_id = ? AND status = 'PENDING'",
                    [(tid,) for tid in deletable_pending],
                )

        for t in analysis.tasks:
            existing = conn.execute("SELECT status FROM tasks WHERE task_id = ?", (t.task_id,)).fetchone()
            if existing and existing["status"] == "COMPLETED":
                continue

            # Preserve explicit LLM/markdown layer; only use keyword fallback when default/unset
            layer = getattr(t, "layer", "LAYER_1_DOMAIN") or "LAYER_1_DOMAIN"
            if layer == "LAYER_1_DOMAIN":
                text_desc = f"{t.title} {t.description} {' '.join(t.target_files)}".lower()
                if any(k in text_desc for k in ["ui", "screen", "modal", "view", "scanner", "printer", "camera", "compose", "css", "theme"]):
                    layer = "LAYER_3_SURFACES"
                elif any(k in text_desc for k in ["dao", "room", "table", "schema", "db", "database", "migration", "sync", "idempotenc"]):
                    layer = "LAYER_2_DATA"
                elif any(k in text_desc for k in ["keystore", "secret", "rbac", "auth", "security", "encryption", "sla", "perf"]):
                    layer = "LAYER_4_SECURITY"
                elif any(k in text_desc for k in ["slm", "ai", "cortex", "merkle", "disaster", "swap", "chaos", "self-heal"]):
                    layer = "LAYER_5_INTELLIGENCE"

            status = "READY" if (t.level == "TASK" and not t.depends_on) else "PENDING"
            norm_targets = sorted({normalize_posix_path(f) for f in t.target_files if normalize_posix_path(f)})
            norm_verify_cmd = normalize_verify_cmd(t.verify_cmd, project_root)
            conn.execute("""
                INSERT INTO tasks (task_id, parent_id, level, layer, title, description, target_files_json, verify_cmd, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(task_id) DO UPDATE SET
                    parent_id = excluded.parent_id,
                    level = excluded.level,
                    layer = excluded.layer,
                    title = excluded.title,
                    description = excluded.description,
                    target_files_json = excluded.target_files_json,
                    verify_cmd = COALESCE(NULLIF(excluded.verify_cmd, ''), tasks.verify_cmd),
                    status = CASE
                        WHEN tasks.status IN ('COMPLETED', 'BLOCKED') THEN tasks.status
                        ELSE excluded.status
                    END
            """, (t.task_id, t.parent_id, t.level, layer, t.title, t.description, json.dumps(norm_targets), norm_verify_cmd, status))

        for t in analysis.tasks:
            conn.execute("DELETE FROM task_dependencies WHERE task_id = ?", (t.task_id,))
            for dep in t.depends_on:
                conn.execute("INSERT OR IGNORE INTO task_dependencies (task_id, depends_on_task_id) VALUES (?, ?)", (t.task_id, dep))

        for f, f_hash in changed_files:
            conn.execute(
                "INSERT OR REPLACE INTO ingested_docs (file_path, file_hash, last_ingested_at) VALUES (?, ?, CURRENT_TIMESTAMP)",
                (f.as_posix(), f_hash),
            )

        # 1. Parse and compile machine-executable invariants
        from .invariants import (
            apply_topological_phase_locks,
            extract_invariants_from_text,
            sync_invariants_to_db,
        )
        all_invs = []
        for f, _ in changed_files:
            text = f.read_text(encoding="utf-8", errors="ignore")
            all_invs.extend(extract_invariants_from_text(text, source_doc=f.as_posix()))
        if all_invs:
            sync_invariants_to_db(conn, all_invs)
            console.print(f"[cyan]Compiled {len(all_invs)} active machine-executable invariant(s) into database.[/cyan]")

        # 2. Enforce Constitutional Layer Gating
        blocked, _unlocked = apply_topological_phase_locks(conn)
        if blocked > 0:
            console.print(f"[yellow]Phase Lock Active:[/yellow] {blocked} Surface task(s) held in BLOCKED until Domain/Data layers are completed.")

    try:
        sync_root = resolve_gov_dir(target if target.is_dir() else target.parent).parent
    except Exception:
        sync_root = (target if target.is_dir() else target.parent).resolve()
    sync_vision_and_plan(conn, sync_root)

    console.print("[bold green]Success:[/bold green] Project Knowledge & DAG synchronized.")

    if auto_reconcile:
        from .reconciler import reconcile_project
        reconcile_project(conn, root_dir=sync_root, model=model, provider=provider, auto_apply=auto_approve)
