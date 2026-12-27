"""UniForge CLI: Master entrypoint for the Sovereign Developer Suite.
"""

import json
import logging
import sys
import typer
from pathlib import Path
from typing import Optional
from rich.console import Console
from rich.panel import Panel
from unimemory.project_intelligence.cli import upis_app
from uniforge.ui_designer.cli import ui_app
from uniskill.cli import app as uniskill_app
from unitie.cli import app as tie_app
from uniforge.cli_subapps import (
    android_app,
    design_app,
    invent_app,
    rag_app,
    repo_app,
    spec_app,
    task_app,
    twin_app,
)

app = typer.Typer(
    help="UniForge: Sovereign Autonomous Developer Suite & Engineering Machine",
    no_args_is_help=True,
)
app.add_typer(repo_app, name="repo")
app.add_typer(spec_app, name="spec")
app.add_typer(task_app, name="task")
app.add_typer(android_app, name="android")
app.add_typer(design_app, name="design")
app.add_typer(ui_app, name="ui")
app.add_typer(invent_app, name="invent")
app.add_typer(upis_app, name="upis")
app.add_typer(rag_app, name="rag")
app.add_typer(uniskill_app, name="uniskill")
app.add_typer(tie_app, name="tie")
app.add_typer(twin_app, name="twin")
console = Console()
_BRIDGES_WIRED = False


@app.callback()
def _ensure_execution_bridges() -> None:
    """Wire UniExec <-> UniVerify / UniMemory bridges for all CLI entrypoints."""
    global _BRIDGES_WIRED
    if _BRIDGES_WIRED:
        return
    try:
        from uniforge.composition import (
            wire_execution_memory_bridge,
            wire_execution_verification_bridge,
        )

        wire_execution_verification_bridge()
        wire_execution_memory_bridge()
        _BRIDGES_WIRED = True
    except (ImportError, RuntimeError, OSError) as exc:
        logging.getLogger(__name__).warning("Execution bridge wiring skipped: %s", exc)


@app.command("help")
def help_cmd() -> None:
    """Show help and available commands."""
    import subprocess
    subprocess.run([sys.executable, "-m", "uniforge.cli", "--help"])


@app.command("activate")
def activate_cmd(
    project_path: Optional[str] = typer.Argument(
        ".", help="Target project root directory path (default: current directory)"
    ),
    timeout: float = typer.Option(5.0, "--timeout", help="Bounded timeout (seconds) for runtime pillar scans"),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON activation status"),
) -> None:
    """1-Phrase Autonomous Activation: Introspects workspace, activates UniGov, UniMemory, UniVerify, and UniWatch."""
    from uniforge.activator import activate_project
    target = Path(project_path or ".")
    res = activate_project(
        target,
        scan_timeout_seconds=timeout,
        sync_timeout_seconds=max(timeout * 2.0, 10.0),
    )

    if json_out:
        typer.echo(json.dumps(res, indent=2, default=str))
        if not res.get("ready"):
            raise typer.Exit(code=1)
        return

    constraints_text = "\n".join([f" • {c}" for c in res.get("constraints", [])])
    degraded = res.get("degraded_pillars", [])
    degraded_line = f"\n[yellow]Degraded Scans:[/yellow] {', '.join(degraded)}" if degraded else ""

    if res.get("ready"):
        status_line = "[bold green]STATUS: 100% OPERATIONAL & READY TO ENGINEER.[/bold green]"
    else:
        err_text = "; ".join(res.get("errors", [])) or "Mandatory governance initialization failed"
        status_line = f"[bold red]STATUS: FAILED ({err_text})[/bold red]"

    panel_content = (
        f"[bold cyan]{res['project_name']}[/bold cyan] [dim]({res['project_path']})[/dim]\n"
        f"[white]{res['objective']}[/white]\n"
        f"[yellow]Tech Stack:[/yellow] {res['stack']}\n\n"
        f"[bold green][✓] UniGov:[/bold green] Governance {res['gov_status']} | Pre-commit hook: {'Installed' if res['git_hook'] else 'Skipped'}\n"
        f"[bold green][✓] UniMemory:[/bold green] Living memory active ({res['memory_facts']} facts, ~{res['memory_symbols']} source files indexed)\n"
        f"[bold green][✓] UniVerify:[/bold green] Code gate active ({'Clean, 0 drift' if res['verify_clean'] else ', '.join(res['violations'])})\n"
        f"[bold green][✓] UniWatch:[/bold green] Real-time Inotify Sentinel {'Active' if res['watch_active'] else 'Inactive'}{degraded_line}\n\n"
        f"[bold magenta]Locked Constraints ({len(res['constraints'])}):[/bold magenta]\n{constraints_text}\n\n"
        f"[bold white]Tasks Ingested:[/bold white] [cyan]{res['task_count']} atomic tasks in DAG[/cyan]\n"
        f"{status_line}"
    )

    console.print(
        Panel.fit(
            panel_content,
            title="⬢ UniForge Sovereign Autonomous Activation",
            border_style="cyan" if res.get("ready") else "red"
        )
    )
    if not res.get("ready"):
        raise typer.Exit(code=1)


@app.command("invoke")
def invoke_cmd(
    capability_id: str = typer.Argument(..., help="Capability ID to invoke via MA-07 Unified Invocation Contract"),
    input_json: str = typer.Option("{}", "--input-json", help="JSON object of capability parameters"),
    project_path: Path = typer.Option(Path("."), "--project", help="Project root path"),
    actor_id: str = typer.Option("cli-operator", "--actor-id", help="Caller actor ID"),
    principal_type: str = typer.Option("SERVICE_AUTHENTICATED", "--principal-type", help="Claimed principal type"),
    task_id: Optional[str] = typer.Option(None, "--task-id", help="Optional task ID"),
    context_query: Optional[str] = typer.Option(None, "--context-query", help="Optional MA-05 context query"),
    idempotency_key: Optional[str] = typer.Option(None, "--idempotency-key", help="Optional idempotency key"),
    timeout: float = typer.Option(30.0, "--timeout", help="Execution timeout in seconds"),
    json_out: bool = typer.Option(False, "--json", help="Emit full InvocationResult JSON"),
) -> None:
    """Single-command governed invocation (Skill + Memory + MA-05 Context + UniGov + Ledger)."""
    from unigov.cli import invoke_cmd as unigov_invoke_cmd

    unigov_invoke_cmd(
        capability_id=capability_id,
        input_json=input_json,
        project_path=project_path,
        actor_id=actor_id,
        principal_type=principal_type,
        task_id=task_id,
        context_query=context_query,
        idempotency_key=idempotency_key,
        timeout=timeout,
        json_out=json_out,
    )


@app.command("doctor")
def doctor_cmd(
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON diagnostic report"),
) -> None:
    """Run full dynamic diagnostic audit across all sovereign pillars, packages, and core engines."""
    from uniforge.doctor import run_full_diagnosis
    passed = run_full_diagnosis(json_output=json_out)
    if not passed:
        raise typer.Exit(1)


@app.command("auto-build")
def auto_build_cmd(
    vision: str = typer.Argument(..., help="High-level product vision prompt"),
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Target repository directory"),
    name: str = typer.Option("UniApp", "--name", "-n", help="Project name"),
    stack: str = typer.Option("python_cli", "--stack", "-s", help="Target stack (python_cli, kotlin_android, nextjs_postgres)"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Plan and audit without writing scaffold files"),
    from_stage: int = typer.Option(1, "--from-stage", min=1, max=4, help="Resume pipeline from stage 1..4"),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON summary"),
) -> None:
    """Resumable Master Pipeline: Genesis -> SpecArchitect -> TaskEngine -> Verification."""
    import json as _json
    from uniforge.genesis import VisionGenesisArchitect
    from uniforge.spec_architect import FileGraphBlueprint, SpecArchitect
    from uniforge.task_engine import TaskEngine
    from uniforge.repo_manager import GitHubRepoManager

    repo_root = repo.resolve()
    repo_root.mkdir(parents=True, exist_ok=True)
    state_file = repo_root / ".unigov" / "auto_build_state.json"
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state: dict = _json.loads(state_file.read_text(encoding="utf-8")) if state_file.is_file() else {}
    state["vision"] = vision
    state["project_name"] = name
    state["stack"] = stack

    architect = SpecArchitect()
    graph_file = repo_root / "file_graph.json"

    if from_stage <= 1:
        genesis = VisionGenesisArchitect()
        bp = genesis.generate_blueprint(vision=vision, project_name=name)
        if not dry_run:
            genesis.export_blueprint_markdown(bp, repo_root / "PLANNING" / "GENESIS_BLUEPRINT.md")
        state["last_completed_stage"] = 1
        state_file.write_text(_json.dumps(state, indent=2), encoding="utf-8")

    if from_stage <= 2:
        if "android" in stack.lower() or "kotlin" in stack.lower():
            graph = architect.build_android_clean_graph(name)
        elif "next" in stack.lower():
            graph = architect.build_nextjs_graph(name)
        else:
            graph = architect.build_python_cli_graph(name)
        graph_audit = architect.audit_file_graph(graph)
        if not graph_audit.passed:
            raise typer.Exit(code=1)
        if not dry_run:
            graph_file.write_text(graph.model_dump_json(indent=2), encoding="utf-8")
        state["last_completed_stage"] = 2
        state["planned_files"] = len(graph.nodes)
        state_file.write_text(_json.dumps(state, indent=2), encoding="utf-8")
    else:
        graph = FileGraphBlueprint.model_validate_json(graph_file.read_text(encoding="utf-8"))

    engine = TaskEngine(repo_root)
    if from_stage <= 3:
        if not dry_run:
            plan_res = engine.plan_from_graph(graph, include_verification_wave=True)
            state["tasks_planned"] = plan_res["tasks_planned"]
        state["last_completed_stage"] = 3
        state_file.write_text(_json.dumps(state, indent=2), encoding="utf-8")

    if from_stage <= 4:
        if not dry_run:
            import subprocess as _subprocess
            import sys as _sys

            architect.scaffold_graph_stubs(graph, repo_root, runnable=True)
            wiring = architect.verify_wiring(graph, repo_root)
            state["wiring_passed"] = wiring.passed
            mgr = GitHubRepoManager(repo_root)
            mgr.harden(fix_tracked=False)
            if (repo_root / ".git").exists():
                state["repo_audit_passed"] = mgr.audit().passed
            if graph.stack == "python_cli" and (repo_root / "tests").is_dir():
                test_proc = _subprocess.run(
                    [_sys.executable, "-m", "pytest", "-q"],
                    cwd=str(repo_root),
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                state["tests_passed"] = test_proc.returncode == 0
                lines = [ln.strip() for ln in test_proc.stdout.splitlines() if ln.strip()]
                state["tests_summary"] = lines[-1] if lines else f"exit={test_proc.returncode}"
            if state.get("wiring_passed") and (graph.stack != "python_cli" or state.get("tests_passed")):
                completed = 0
                for node in graph.nodes:
                    if engine.complete_task(f"FILE-{node.file_id}"):
                        completed += 1
                if state.get("tests_passed") and engine.complete_task("VERIFY-INTEGRATION-SUITE"):
                    completed += 1
                state["tasks_completed"] = completed
        state["last_completed_stage"] = 4
        state["dry_run"] = dry_run
        state_file.write_text(_json.dumps(state, indent=2), encoding="utf-8")

    if json_out:
        typer.echo(_json.dumps(state, indent=2))
    else:
        console.print(f"[bold green]✓ Auto-Build Stage {state.get('last_completed_stage')}/4 complete[/bold green] (dry_run={dry_run})")


@app.command("status")
def status_cmd(
    project_path: Optional[str] = typer.Argument(
        ".", help="Target project root directory path (default: current directory)"
    )
) -> None:
    """View sovereign governance and task DAG status for any target workspace."""
    from uniforge.workspace import get_workspace_status
    target = Path(project_path)
    res = get_workspace_status(target)
    
    if res["status"] == "UNINITIALIZED":
        console.print(f"[bold yellow]Notice:[/bold yellow] {res.get('message', 'Workspace uninitialized')}")
        raise typer.Exit(1)
        
    constraints_text = "\n".join([f" • {c}" for c in res.get("hard_constraints", [])]) or " None"
    task_counts = res.get("task_counts", {})
    counts_text = " | ".join([f"[bold]{k}:[/bold] {v}" for k, v in task_counts.items()]) or "No tasks ingested yet"

    console.print(
        Panel.fit(
            f"[bold cyan]{res['project_name']}[/bold cyan]\n"
            f"[white]{res['core_objective']}[/white]\n\n"
            f"[bold magenta]Locked Constraints:[/bold magenta]\n{constraints_text}\n\n"
            f"[bold green]Tasks Status:[/bold green] {counts_text}\n"
            f"[dim]Root: {res['project_path']}[/dim]",
            title="⬢ UniForge Workspace Status",
            border_style="cyan"
        )
    )


@app.command("init")
def init_cmd(
    project_path: str = typer.Argument(
        ..., help="Target project root directory to initialize"
    ),
    project_name: str = typer.Option(
        ..., "--project-name", "-n", help="Name of the project"
    ),
    objective: str = typer.Option(
        ..., "--objective", "-o", help="Core mission / objective of the project"
    ),
) -> None:
    """Initialize a sovereign UniForge / UniGov workspace in the target project."""
    from uniforge.workspace import init_workspace
    target = Path(project_path)
    res = init_workspace(target, project_name, objective)
    
    console.print(
        Panel.fit(
            f"[bold green]✓ Initialized Sovereign Workspace for '{res['project_name']}'[/bold green]\n"
            f"[white]Objective: {objective}[/white]\n\n"
            f"[dim]Root: {res['project_path']}[/dim]\n"
            f"[dim]Governance Directory: {res['gov_dir']}[/dim]\n"
            f"[dim]Git Pre-Commit Hook: {'Installed' if res['git_hook_installed'] else 'Skipped (no .git)'}[/dim]",
            title="⬢ UniForge Workspace Initialized",
            border_style="green"
        )
    )


@app.command("test")
def test_cmd(
    package: Optional[str] = typer.Option(
        None, "--package", "-p", help="Specific package to test (e.g. unigov, triad, deliberation)"
    )
) -> None:
    """Run automated verification test suites across UniForge packages."""
    import os
    import subprocess
    home_root = Path(os.environ.get("UNIFORGE_HOME", str(Path(__file__).resolve().parents[2])))
    suite_root = home_root / "packages"
    python_bin = sys.executable

    targets = (
        [package]
        if package
        else sorted(
            p.name
            for p in suite_root.iterdir()
            if p.is_dir() and (p / "tests").is_dir()
        )
    )

    all_passed = True
    for pkg in targets:
        pkg_dir = suite_root / pkg
        if not pkg_dir.is_dir():
            console.print(f"[dim]Skipping '{pkg}' (not a directory on this host)[/dim]")
            continue

        console.print(f"\n[bold cyan]=== Testing {pkg} ===[/bold cyan]")
        cmd = [python_bin, "-m", "pytest", str(pkg_dir)]
        if sys.platform == "win32":
            import tempfile
            win_tmp_root = Path(tempfile.gettempdir()) / "uniforge_pytest" / pkg
            win_cache = win_tmp_root / "cache"
            win_basetemp = win_tmp_root / "tmp"
            win_cache.mkdir(parents=True, exist_ok=True)
            win_tmp_root.mkdir(parents=True, exist_ok=True)
            cmd.extend(["-o", f"cache_dir={win_cache}", f"--basetemp={win_basetemp}"])
        res = subprocess.run(cmd, cwd=str(pkg_dir), timeout=300)
        if res.returncode != 0:
            all_passed = False

    if package is None:
        root_tests = home_root / "tests"
        if root_tests.is_dir():
            console.print("\n[bold cyan]=== Testing uniforge root suite ===[/bold cyan]")
            res = subprocess.run([python_bin, "-m", "pytest", str(root_tests)], cwd=str(home_root), timeout=300)
            if res.returncode != 0:
                all_passed = False

    if all_passed:
        console.print("\n[bold green]ALL TARGET TEST SUITES PASSED.[/bold green]")
    else:
        console.print("\n[bold red]SOME TESTS FAILED.[/bold red]")
        raise typer.Exit(1)


@app.command("version")
def version_cmd() -> None:
    """Show UniForge suite version and dynamically discovered module manifest."""
    from uniforge import __version__, __suite_name__
    from uniforge.doctor import SUITE_ROOT, check_flagship_engines, discover_core_modules, discover_packages

    pkgs = discover_packages(SUITE_ROOT)
    core_mods = discover_core_modules(SUITE_ROOT)
    cap_res = check_flagship_engines(SUITE_ROOT)
    console.print(f"[bold cyan]{__suite_name__}[/bold cyan] version [bold green]v{__version__}[/bold green]")
    console.print(f"[bold magenta]Capabilities:[/bold magenta] {cap_res['details']}")
    console.print(f"[dim]Sub-Packages ({len(pkgs)}):[/dim]")
    for name, desc in pkgs:
        console.print(f"  • [bold white]{name:<18}[/bold white] - [cyan]{desc}[/cyan]")
    console.print("[dim]Flagship Core Engines (2):[/dim]")
    console.print("  • [bold white]unireview         [/bold white] - [cyan]Code Intelligence, Quality Scoring (1-10) & UQI Engine[/cyan]")
    console.print("  • [bold white]ui_designer       [/bold white] - [cyan]Auto-Adaptive Display & Android/Web UI Compiler[/cyan]")
    console.print(f"[dim]All Core Engine Modules ({len(core_mods)}):[/dim]")
    for name, desc in core_mods:
        console.print(f"  • [bold white]{name:<18}[/bold white] - [cyan]{desc}[/cyan]")


def _wire_modular_commands() -> None:
    from uniforge.cli_subapps.evolve import evolve_app
    from uniforge.cli_subapps.planning_and_runtime import register_planning_and_runtime
    from uniforge.cli_subapps.review_and_screen import register_review_and_screen

    register_planning_and_runtime(app, console)
    register_review_and_screen(app, console)
    app.add_typer(evolve_app, name="evolve")


_wire_modular_commands()


@app.command(name="mcp-serve")
def mcp_serve_cmd() -> None:
    """Start the UniForge stdio MCP & SEP-1865 MCP App server for Antigravity App."""
    from uniforge.mcp_server import run_mcp_server

    run_mcp_server()


@app.command(name="watch-active")
def watch_active_cmd(
    interval: int = typer.Option(30, "--interval", help="Watcher scan interval in seconds"),
) -> None:
    """Run continuous governance watcher following ~/.uniforge/active_workspace."""
    from uniforge.daemon import run_active_watcher

    run_active_watcher(interval=interval)


if __name__ == "__main__":
    app()
