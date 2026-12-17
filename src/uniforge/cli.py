"""UniForge CLI: Master entrypoint for the Sovereign Developer Suite.
"""

import json
import logging
import subprocess
import sys
import typer
from pathlib import Path
from typing import List, Optional
from rich.console import Console
from rich.panel import Panel
from unimemory.project_intelligence.cli import upis_app
from uniforge.ui_designer.cli import ui_app
from uniskill.cli import app as uniskill_app
from uniforge.cli_subapps import (
    android_app,
    design_app,
    invent_app,
    rag_app,
    repo_app,
    spec_app,
    task_app,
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
            graph = architect.build_android_graph(name)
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
            architect.scaffold_graph_stubs(graph, repo_root)
            wiring = architect.verify_wiring(graph, repo_root)
            state["wiring_passed"] = wiring.passed
            mgr = GitHubRepoManager(repo_root)
            mgr.harden(fix_tracked=False)
            if (repo_root / ".git").exists():
                state["repo_audit_passed"] = mgr.audit().passed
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

    targets = [package] if package else ["unigov", "uniskill", "unimemory", "univerify", "uniexec", "unibus", "uniwatch", "triad", "deliberation"]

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
        res = subprocess.run(cmd, cwd=str(pkg_dir))
        if res.returncode != 0:
            all_passed = False

    if package is None:
        root_tests = home_root / "tests"
        if root_tests.is_dir():
            console.print("\n[bold cyan]=== Testing uniforge root suite ===[/bold cyan]")
            res = subprocess.run([python_bin, "-m", "pytest", str(root_tests)], cwd=str(home_root))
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


@app.command("vision")
def vision_cmd() -> None:
    """Recall the anchored UniForge Master Vision & Anti-Drift North Star from Vision RAG."""
    import os
    import sqlite3
    from uniforge.doctor import SUITE_ROOT, check_vision_north_star

    status = check_vision_north_star(SUITE_ROOT)
    console.print(f"\n[bold cyan]UniForge North Star Vision RAG[/bold cyan] ([dim]{status['details']}[/dim])\n")
    db_path = Path(os.environ.get("UNICORTEX_BRAIN_MEMORY_DB") or str(Path.home() / ".unicortex" / "brain_memory.db"))
    if db_path.is_file():
        with sqlite3.connect(db_path) as conn:
            beacon = conn.execute(
                "SELECT mission_name, parent_goal, active_milestone FROM cognitive_beacons WHERE beacon_id='UNIFORGE_NORTH_STAR'"
            ).fetchone()
            if beacon:
                console.print(f"[bold green]Mission:[/bold green] {beacon[0]}")
                console.print(f"[bold white]North Star:[/bold white] {beacon[1]}")
                console.print(f"[bold yellow]Active Focus:[/bold yellow] {beacon[2]}\n")
            facts = conn.execute(
                "SELECT predicate, object FROM semantic_triplets WHERE fact_id LIKE 'fact_uf_vision_%' ORDER BY fact_id"
            ).fetchall()
            for pred, obj in facts:
                console.print(f"  • [cyan]{pred}[/cyan]: {obj}")
    console.print()


@app.command("synthesize")
def synthesize_cmd(
    target_workspace: str = typer.Option(
        ".", "--target", "-t", help="Target unified workspace directory"
    ),
    output_report: Optional[str] = typer.Option(
        None, "--output", "-o", help="Path to export forensic matrix JSON"
    ),
    repos_config: Optional[str] = typer.Option(
        None, "--repos-config", "-c", help="Optional JSON file mapping repo names to paths"
    ),
) -> None:
    """Pillar 10: Multi-Repo Cross-AST Forensic Audit, Deduplication & SOTA Quality Synthesis."""
    import json
    from uniforge.synthesizer import MultiRepoSynthesizer

    target_p = Path(target_workspace).resolve()
    repos: dict[str, str] = {}
    cfg_path = Path(repos_config).resolve() if repos_config else (target_p / ".uniforge" / "repos.json")
    if cfg_path.exists():
        repos = json.loads(cfg_path.read_text(encoding="utf-8"))
    else:
        # Auto-discover git repositories inside target workspace
        for child in sorted(target_p.iterdir()):
            if child.is_dir() and (child / ".git").exists():
                repos[child.name] = str(child)
        if not repos:
            repos[target_p.name] = str(target_p)

    synthesizer = MultiRepoSynthesizer(repos, str(target_p))
    summary = synthesizer.scan_and_analyze()
    synthesizer.print_report(summary)

    out_p = Path(output_report).resolve() if output_report else (target_p / "PLANNING" / "synthesis_matrix.json")
    out_p.parent.mkdir(parents=True, exist_ok=True)
    synthesizer.export_matrix(str(out_p))


@app.command("plan")
def plan_cmd(
    workspace: Optional[str] = typer.Argument(
        ".", help="Target project workspace directory (default: current directory)"
    ),
    topic: Optional[str] = typer.Option(
        None, "--topic", "-t", help="Generate a 10-section System Blueprint & DAG for a specific topic"
    ),
    scope: Optional[str] = typer.Option(
        None, "--scope", "-s", help="Optional target subdirectory for Stage 0 probe when --topic is set"
    ),
    markdown_output: Optional[str] = typer.Option(
        None, "--output-markdown", "-o", help="Path to export markdown plan"
    )
) -> None:
    """Pillar 11: Sovereign Architectural Roadmap & Task DAG Synthesis Engine."""
    target_p = Path(workspace).resolve()
    if topic:
        from unigov.system_blueprint import build_system_blueprint, publish_system_blueprint

        spec = build_system_blueprint(topic=topic, project_root=target_p, target_scope=scope)
        out_p = Path(markdown_output) if markdown_output else None
        res = publish_system_blueprint(spec, project_root=target_p, output_path=out_p, ingest_to_db=True)
        console.print(
            Panel.fit(
                f"[bold green]✓ System Blueprint & DAG Synthesized ({res['workstream_count']} Workstreams)[/bold green]\n"
                f"[dim]Blueprint:[/dim] [cyan]{res['blueprint_path']}[/cyan]\n"
                f"[dim]JSON Sidecar:[/dim] [dim]{res['json_path']}[/dim]",
                title=f"⬢ UniForge System Blueprint: {topic}",
                border_style="green",
            )
        )
        return

    from uniforge.planner import SovereignRoadmapPlanner
    planner = SovereignRoadmapPlanner(target_p)
    tasks = planner.synthesize_master_plan()
    inserted_tasks, inserted_deps = planner.compile_plan_to_unigov(tasks)
    
    md_out = Path(markdown_output) if markdown_output else (target_p / "PLANNING" / "antigravity_plan" / "sovereign_master_roadmap_2026_2030.md")
    planner.export_markdown_plan(tasks, md_out)
    planner.render_terminal_tree(tasks)
    
    console.print(
        Panel.fit(
            f"[bold green]✓ Synthesized & Ingested {inserted_tasks} Tasks across 4 Strategic Phases[/bold green]\n"
            f"[white]Dependencies Locked:[/white] [cyan]{inserted_deps} DAG edges[/cyan]\n"
            f"[dim]Governance DB:[/dim] [dim]{planner.db_path}[/dim]\n"
            f"[dim]Plan Document:[/dim] [dim]{md_out}[/dim]",
            title="⬢ UniForge Roadmap Synthesis Complete",
            border_style="green"
        )
    )


@app.command("genesis")
def genesis_cmd(
    vision: str = typer.Argument(..., help="Raw project vision or idea in plain language"),
    target_dir: str = typer.Option(".", "--dir", "-d", help="Target project directory"),
    project_name: Optional[str] = typer.Option(None, "--name", "-n", help="Explicit project name"),
    scaffold: bool = typer.Option(False, "--scaffold", "-s", help="Generate runnable starter folder & code skeleton"),
    force: bool = typer.Option(False, "--force", "-f", help="Overwrite existing scaffold files"),
    json_out: Optional[str] = typer.Option(None, "--json-out", help="Optional path to export JSON blueprint"),
) -> None:
    """Vision-to-Blueprint & Project Skeleton Architect: Categorizes vision, recommends stack, designs architecture/UI, and scaffolds starter code."""
    from uniforge.genesis import VisionGenesisArchitect

    root = Path(target_dir).resolve()
    root.mkdir(parents=True, exist_ok=True)

    architect = VisionGenesisArchitect()
    bp = architect.generate_blueprint(vision, project_name=project_name)
    architect.render_terminal_report(bp)

    md_path = architect.export_blueprint_markdown(bp, root / "PLANNING" / "MASTER_ARCHITECTURE_BLUEPRINT.md")
    task_count = architect.register_unigov_tasks(bp, root)
    scaffolded = architect.scaffold_skeleton(bp, root, force=force) if scaffold else []

    if json_out:
        jp = Path(json_out).resolve()
        jp.parent.mkdir(parents=True, exist_ok=True)
        jp.write_text(bp.model_dump_json(indent=2), encoding="utf-8")

    scaffold_msg = f"\n[bold green]✓ Scaffolded Files:[/bold green] {len(scaffolded)} files" if scaffold else "\n[dim]Tip: Pass --scaffold (-s) to generate starter folders & code.[/dim]"
    console.print(
        Panel.fit(
            f"[bold green]✓ Blueprint Exported:[/bold green] {md_path}\n"
            f"[bold green]✓ UniGov Tasks Registered:[/bold green] {task_count} tasks in {root / '.unigov' / 'state.db'}"
            f"{scaffold_msg}",
            title="⬢ UniForge Genesis Complete",
            border_style="green",
        )
    )


@app.command("research")
def research_cmd(
    path: Path = typer.Argument(Path("."), help="Target project directory to audit against latest standards."),
    topic: Optional[str] = typer.Option(None, "--topic", help="Optional focus topic for the research report."),
    online: bool = typer.Option(False, "--online", help="Query live PyPI/npm registries for latest versions."),
    no_report: bool = typer.Option(False, "--no-report", help="Do not write PLANNING/RESEARCH_LATEST_STANDARDS.md."),
) -> None:
    """Run UniForge Researcher to check project stack against latest 2026 standards."""
    from unigov.researcher import run_research

    res = run_research(project_root=path, topic=topic, online=online, write_report=not no_report)
    if res.get("report_path"):
        console.print(f"[bold green]✓ Research Report:[/bold green] {res['report_path']}")


@app.command("screen-render")
def screen_render_cmd(
    screen_file: Path = typer.Argument(..., help="Path to Jetpack Compose *Screen.kt file."),
    out: Optional[Path] = typer.Option(None, "--out", "-o", help="Output .png or .jpg path."),
    theme: str = typer.Option("light", "--theme", help="Theme: light or dark."),
    device: str = typer.Option("phone", "--device", help="Form factor: phone or tablet."),
    exact: bool = typer.Option(False, "--exact", help="Attempt pixel-exact Compose @Preview render via android CLI."),
    engine: str = typer.Option("auto", "--engine", help="Render engine: auto, roborazzi, paparazzi, or ast."),
    no_daemon: bool = typer.Option(False, "--no-daemon", help="Disable Gradle daemon for clean cold runs."),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON bundle + audit telemetry."),
) -> None:
    """Render a Jetpack Compose Screen.kt file into a PNG/JPEG visual mockup or real snapshot."""
    import json as _json
    from unigov.screen_renderer import render_screen_bundle

    target_out = out or (screen_file.parent / f"{screen_file.stem}_preview.png")
    bundle = render_screen_bundle(
        screen_file,
        target_out,
        theme=theme,
        device=device,
        exact=exact,
        engine=engine,
        no_daemon=no_daemon,
        write_audit=json_out,
    )
    if json_out:
        typer.echo(_json.dumps(bundle, indent=2))
    else:
        console.print(f"[bold green]✓ Screen Rendered:[/bold green] {bundle['output_path']} ({bundle['engine']})")


@app.command("screen-diff")
def screen_diff_cmd(
    reference_img: Path = typer.Argument(..., help="Reference mockup or golden PNG/JPEG."),
    actual_img: Path = typer.Argument(..., help="Actual rendered PNG/JPEG to compare."),
    out: Optional[Path] = typer.Option(None, "--out", "-o", help="Output diff heatmap PNG path."),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON diff telemetry."),
) -> None:
    """Compare a mockup/golden image against a rendered Compose PNG and emit a diff heatmap."""
    import json as _json
    from unigov.screen_renderer import diff_screen_images

    diff_target = out or (actual_img.parent / f"{actual_img.stem}_diff.png")
    res = diff_screen_images(reference_img, actual_img, diff_out_path=diff_target)
    if json_out:
        typer.echo(_json.dumps(res, indent=2))
    else:
        color = "green" if res["passed"] else "yellow"
        console.print(f"[bold {color}]✓ Visual Match:[/bold {color}] {res['match_percent']}% | Heatmap: {res['diff_image']}")


@app.command("screen-setup")
def screen_setup_cmd(
    project_root: Path = typer.Argument(Path("."), help="Path to Android Gradle project root."),
    engine: str = typer.Option("roborazzi", "--engine", help="Screenshot engine to configure: roborazzi or paparazzi."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview changes without modifying files."),
) -> None:
    """Configure Roborazzi or Paparazzi screenshot testing in an Android project."""
    from unigov.screen_renderer import setup_screenshot_engine

    res = setup_screenshot_engine(project_root, engine=engine, write=not dry_run)
    console.print(f"[bold green]✓ Screen Setup ({res['engine']}):[/bold green] {len(res['changed_files'])} file(s) {'planned' if dry_run else 'updated'}")
    for f in res["changed_files"]:
        console.print(f"  • {f}")


@app.command("screen-verify")
def screen_verify_cmd(
    target: Path = typer.Argument(Path("."), help="Android project root or *Screen.kt file."),
    engine: str = typer.Option("auto", "--engine", help="Verification engine: auto, roborazzi, or paparazzi."),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON verification output."),
) -> None:
    """Run Roborazzi or Paparazzi visual regression verification."""
    import json as _json
    from unigov.screen_renderer import verify_screen_snapshots

    res = verify_screen_snapshots(target, engine=engine)
    if json_out:
        typer.echo(_json.dumps(res, indent=2))
        if not res["ok"]:
            raise typer.Exit(code=1)
        return
    if res["ok"]:
        console.print(f"[bold green]✓ {res['engine'].title()} Verify Passed[/bold green] ({len(res['snapshots'])} snapshots)")
    else:
        console.print(f"[bold red]✗ {res['engine'].title()} Verify Failed:[/bold red] {res['message']}")
        raise typer.Exit(code=1)


@app.command("screen-live")
def screen_live_cmd(
    screen_file: Path = typer.Argument(..., help="Path to Jetpack Compose *Screen.kt file."),
    out: Optional[Path] = typer.Option(None, "--out", "-o", help="Output interactive HTML5 simulator path."),
    serve: bool = typer.Option(False, "--serve", help="Start hot-reload local preview server."),
    port: int = typer.Option(8765, "--port", help="Port for --serve hot-reload server."),
) -> None:
    """Generate an interactive HTML5 Phone/Tablet simulator for a Compose Screen.kt."""
    from unigov.screen_renderer import render_interactive_preview, serve_interactive_preview

    target_out = out or (screen_file.parent / f"{screen_file.stem}_studio.html")
    if serve:
        serve_interactive_preview(screen_file, target_out, port=port)
    else:
        saved = render_interactive_preview(screen_file, target_out, watch=False)
        console.print(f"[bold green]✓ Interactive Simulator Ready:[/bold green] {saved}")


@app.command("review")
def review_cmd(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Target repository to review & rate (1-10)"),
    target: float = typer.Option(9.5, "--target", "-t", help="Target quality rating (default: 9.5)"),
    max_iters: int = typer.Option(5, "--max-iters", "-m", help="Maximum review/fix loop iterations"),
    auto_fix: bool = typer.Option(True, "--auto-fix/--no-fix", help="Automatically fix detected issues in loop"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON review loop report"),
) -> None:
    """Self-review code (1-10 rating) and loop auto-fixes until 9.5-10 rating is achieved."""
    from uniforge.review_engine import QualityReviewEngine

    res = QualityReviewEngine().run_review_loop(
        repo_root=repo.resolve(),
        target_score=target,
        max_iterations=max_iters,
        auto_fix=auto_fix,
    )
    if json_out:
        typer.echo(res.model_dump_json(indent=2))
        if not res.achieved:
            raise typer.Exit(code=1)
        return

    color = "green" if res.achieved else "yellow"
    console.print(
        f"[bold {color}]UniForge Quality Review: {res.final_score}/10.0[/bold {color}] "
        f"(target >= {res.target_score}, iterations={res.iterations_run}, fixes={len(res.fixes_applied)})"
    )
    if res.fixes_applied:
        for fx in res.fixes_applied:
            console.print(f"  [cyan]• Fixed:[/cyan] {fx}")
    if res.history and res.history[-1].issues:
        console.print("[bold]Remaining Issues:[/bold]")
        for iss in res.history[-1].issues[:15]:
            console.print(f"  [{iss.rule_id}] (-{iss.penalty}) {iss.file_path}: {iss.message}")
    if not res.achieved:
        raise typer.Exit(code=1)


@app.command("unireview")
def unireview_cmd(
    targets: Optional[List[Path]] = typer.Argument(None, help="Source file(s) or repository root to review"),
    changed: bool = typer.Option(False, "--changed", help="Review git-modified and untracked files in current repo"),
    plan: bool = typer.Option(False, "--plan", help="Emit UR-04 remediation plan for a file without editing"),
    apply: bool = typer.Option(False, "--apply", help="Run UR-04 remediation + UR-05 certification on a file"),
    approve: bool = typer.Option(False, "--approve", help="Explicit approval required for --apply mutations"),
    test_cmd: Optional[str] = typer.Option(None, "--test-cmd", help="Optional test command for UR-05 certification"),
    fail_on_critical: bool = typer.Option(False, "--fail-on-critical", help="Exit 1 if any CRITICAL/HIGH findings exist"),
    min_uqi: Optional[float] = typer.Option(None, "--min-uqi", help="Exit 1 if score/UQI is below this threshold"),
    json_out: bool = typer.Option(False, "--json", help="Output structured JSON report"),
) -> None:
    """Run UniReview (UR-01..UR-05) 10-dimension quality, UQI, remediation & certification."""
    from uniforge.unireview import SUPPORTED_EXTENSIONS, UniReviewEngine
    from uniforge.unireview_remediate import build_remediation_plan, remediate_and_certify

    engine = UniReviewEngine()
    target_list: List[Path] = list(targets) if targets else []

    if changed:
        import subprocess

        root = (target_list[0].resolve() if target_list and target_list[0].is_dir() else Path.cwd().resolve())
        proc = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=str(root),
            capture_output=True,
            text=True,
            check=False,
        )
        changed_files: List[Path] = []
        for raw_line in proc.stdout.splitlines():
            if len(raw_line) < 4:
                continue
            rel = raw_line[3:].strip().split(" -> ")[-1].strip('"')
            cand = (root / rel).resolve()
            if cand.is_file() and cand.suffix.lower() in SUPPORTED_EXTENSIONS:
                changed_files.append(cand)
        if not changed_files:
            if json_out:
                typer.echo("[]")
            else:
                console.print("[bold yellow]UniReview:[/bold yellow] No git-changed supported files found.")
            return
        target_list = changed_files

    if not target_list:
        target_list = [Path(".")]

    if len(target_list) > 1 or (len(target_list) == 1 and target_list[0].resolve().is_file()):
        resolved_files = [p.resolve() for p in target_list]
        if len(resolved_files) == 1:
            resolved = resolved_files[0]
            if apply:
                cert = remediate_and_certify(resolved, approved=approve, test_cmd=test_cmd)
                if json_out:
                    typer.echo(cert.model_dump_json(indent=2))
                else:
                    console.print(
                        f"[bold cyan]UniReview UR-04/05:[/bold cyan] {cert.file_path} -> "
                        f"{cert.status} ({cert.initial_score} -> {cert.final_score}, certified={cert.certified})"
                    )
                return
            report = engine.review_file(resolved)
            if plan:
                rem_plan = build_remediation_plan(report)
                if json_out:
                    typer.echo(rem_plan.model_dump_json(indent=2))
                else:
                    console.print(f"[bold cyan]UR-04 Plan:[/bold cyan] {rem_plan.file_path} ({len(rem_plan.actions)} actions)")
                return
            if json_out:
                typer.echo(report.model_dump_json(indent=2))
            else:
                console.print(
                    f"[bold cyan]UniReview File:[/bold cyan] {report.file_path} -> "
                    f"[bold]{report.overall_score}/10.0[/bold] (confidence={report.review_confidence}, stop={report.stop_recommended})"
                )
                for f in report.findings[:10]:
                    console.print(f"  [{f.severity}] [{f.rule_id}] L{f.line or '-'}: {f.message}")
            has_crit = any(f.severity in {"CRITICAL", "HIGH"} for f in report.findings)
            if (fail_on_critical and has_crit) or (min_uqi is not None and report.overall_score < min_uqi):
                raise typer.Exit(code=1)
            return

        reports = [engine.review_file(f) for f in resolved_files if f.is_file()]
        if json_out:
            import json as _json

            typer.echo(_json.dumps([r.model_dump(mode="json") for r in reports], indent=2))
        else:
            for r in reports:
                console.print(
                    f"[bold cyan]UniReview File:[/bold cyan] {r.file_path} -> "
                    f"[bold]{r.overall_score}/10.0[/bold] (confidence={r.review_confidence}, stop={r.stop_recommended})"
                )
                for f in r.findings[:5]:
                    console.print(f"  [{f.severity}] [{f.rule_id}] L{f.line or '-'}: {f.message}")
        has_crit = any(f.severity in {"CRITICAL", "HIGH"} for r in reports for f in r.findings)
        below_min = min_uqi is not None and any(r.overall_score < min_uqi for r in reports)
        if (fail_on_critical and has_crit) or below_min:
            raise typer.Exit(code=1)
        return

    resolved = target_list[0].resolve()
    repo_report = engine.review_repo(resolved)
    if json_out:
        typer.echo(repo_report.model_dump_json(indent=2))
    else:
        console.print(
            f"[bold cyan]UniReview Repository UQI:[/bold cyan] {repo_report.repository_uqi}/10.0 "
            f"(files={repo_report.files_reviewed}, has_tests={repo_report.has_tests})"
        )
        for pkg in repo_report.package_uqi[:10]:
            console.print(f"  • {pkg.package_name}: UQI {pkg.uqi_score}/10.0 ({pkg.files_count} files)")
    if min_uqi is not None and repo_report.repository_uqi < min_uqi:
        raise typer.Exit(code=1)


@app.command("audit-firebase")
def audit_firebase_cmd(
    repo: Path = typer.Argument(Path("."), help="Firebase/Android/Web repository root"),
    live: bool = typer.Option(False, "--live", help="Verify live Firestore store ownerUid and active members"),
    store_id: str = typer.Option("UNIRETAIL-01", "--store-id", help="Store ID to check when --live is enabled"),
    json_out: bool = typer.Option(False, "--json", help="Output structured JSON report"),
) -> None:
    """Audit Firestore rules, indexes, project IDs, and source collection parity."""
    from uniforge.firebase_audit import audit_firebase_project

    report = audit_firebase_project(repo, check_live=live, store_id=store_id)
    if json_out:
        typer.echo(report.model_dump_json(indent=2))
    else:
        status_tag = "[bold green]PASS[/bold green]" if report.passed else "[bold red]FAIL[/bold red]"
        console.print(
            f"[bold cyan]UniForge Firebase Audit:[/bold cyan] {status_tag} "
            f"(projects={report.project_ids or ['none']}, rules_cols={len(report.rules_collections)}, "
            f"code_cols={len(report.code_collections)}, indexes={report.index_count})"
        )
        if report.live_checks:
            console.print(f"  Live Firestore Check: {report.live_checks}")
        for f in report.findings[:15]:
            console.print(f"  [{f.severity}] [{f.rule_id}] {f.file_path}:{f.line or '-'} -> {f.message}")
    if not report.passed:
        raise typer.Exit(code=1)


@app.command("record-commit")
def record_commit_cmd(
    root: Path = typer.Option(Path("."), "--root", "-r", help="Git repository root"),
    ref: str = typer.Option("HEAD", "--ref", help="Git commit reference"),
    reason: str = typer.Option("", "--reason", help="Optional explicit reason override"),
    json_out: bool = typer.Option(False, "--json", help="Output structured JSON"),
) -> None:
    """Record a git commit's changed files and reason into `.unigov/change_log.jsonl` and UniMemory."""
    from uniforge.change_tracker import record_git_commit

    res = record_git_commit(root, commit_ref=ref, reason_override=reason)
    if json_out:
        typer.echo(json.dumps(res, indent=2))
    else:
        console.print(f"[bold green]✓ Recorded Commit:[/bold green] {res.get('commit_sha', '')[:8]} ({res.get('files_count', 0)} files) — {res.get('reason', '')}")


@app.command("wiring-map")
def wiring_map_cmd(
    root: Path = typer.Option(Path("."), "--root", "-r", help="Kotlin/Android repository root"),
    json_out: bool = typer.Option(False, "--json", help="Output structured JSON"),
) -> None:
    """Extract Screen -> ViewModel -> Repository -> DAO -> Entity -> Firestore wiring graph."""
    from uniforge.kotlin_wiring import build_kotlin_wiring_graph

    graph = build_kotlin_wiring_graph(root, write_output=True)
    if json_out:
        typer.echo(json.dumps(graph, indent=2))
    else:
        c = graph["counts"]
        console.print(
            f"[bold cyan]UniForge Kotlin Wiring Map:[/bold cyan] "
            f"files={c['kotlin_files']}, screens={c['screens']}, viewmodels={c['viewmodels']}, "
            f"repos={c['repositories']}, daos={c['daos']}, entities={c['entities']} -> {graph.get('output_path', '')}"
        )



@app.command("handoff")
def antigravity_handoff_cmd(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Target repository directory"),
    task_id: Optional[str] = typer.Option(None, "--task-id", "-t", help="Specific task ID (defaults to next READY task)"),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON handoff packet"),
) -> None:
    """Generate a governed Antigravity task-handoff packet uniting all 9 UniForge pillars."""
    import json as _json
    from uniforge.task_engine import TaskEngine

    packet = TaskEngine(repo.resolve()).prepare_antigravity_handoff(task_id=task_id)
    if json_out:
        typer.echo(_json.dumps(packet, indent=2, default=str))
    elif packet.get("ok"):
        console.print(f"[bold green]✓ Antigravity Handoff Ready:[/bold green] {packet['task']['task_id']} ({packet['task']['title']})")
    else:
        console.print(f"[yellow]{packet.get('error', 'No task available')}[/yellow]")


@app.command("ingest-repo")
def ingest_repo_cmd(
    repo_source: str = typer.Argument(..., help="External Git URL or local repository directory path"),
    project_root: Path = typer.Option(Path("."), "--project", "-p", help="Active project root for PLANNING/REPO_ANATOMY & RAG sync"),
    no_rag_sync: bool = typer.Option(False, "--no-rag-sync", help="Skip UniMemory Planning RAG sync"),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON output"),
) -> None:
    """Dissect an external/local repository file-by-file and sync its complete anatomy into the project's Planning RAG."""
    from uniforge.repo_anatomy import ingest_repo_anatomy

    res = ingest_repo_anatomy(repo_source, project_root=project_root, sync_rag=not no_rag_sync)
    if json_out:
        typer.echo(json.dumps(res, indent=2, default=str))
        return
    console.print(
        f"[bold green]✓ Repo Anatomy Ingested:[/bold green] {res['repo_name']} "
        f"({res['total_files']} files, {res['total_lines']} lines)\n"
        f"  Anatomy: {res['markdown_path']}\n"
        f"  RAG Sync: {res['rag_sync']}"
    )


@app.command("resume")
def resume_cmd(
    project_root: Path = typer.Option(Path("."), "--project-root", "-r", help="Target project root"),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON resume packet"),
) -> None:
    """Analyze the last interrupted task checkpoint & workspace state to resume cleanly."""
    from uniforge.resume import analyze_and_resume

    packet = analyze_and_resume(project_root)
    if json_out:
        typer.echo(json.dumps(packet, indent=2, default=str))
    elif packet.get("ambiguous"):
        console.print(f"[bold red]⛔ Safe Stop ({packet['status']}):[/bold red] {packet.get('recommended_next_action')}")
    elif packet.get("has_active_checkpoint"):
        console.print(
            f"[bold cyan]⟳ Resume Target:[/bold cyan] {packet['task_id']} -> step [bold]{packet['resume_from_step']}[/bold]\n"
            f"  Completed: {len(packet.get('completed_steps', []))} | {packet['recommended_next_action']}"
        )
    else:
        console.print(f"[green]{packet.get('recommended_next_action')}[/green]")
    if packet.get("ambiguous"):
        raise typer.Exit(code=2)


@app.command(name="visual-audit")
def visual_audit(
    serial: Optional[str] = typer.Option(None, "--serial", "-s", help="ADB device serial"),
    component: Optional[str] = typer.Option(None, "--component", "-c", help="Optional Android component to launch"),
    out_dir: Path = typer.Option(Path(".uniforge_previews"), "--out-dir", "-o", help="Output directory for screenshot & XML"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON audit report"),
) -> None:
    """Capture live ADB screenshot + UIAutomator hierarchy and audit touch targets, clipping, and overlaps."""
    from uniforge.ui_designer.autonomous.visual_feedback import audit_live_device_screen

    try:
        report = audit_live_device_screen(out_dir, adb_serial=serial, component=component)
    except (RuntimeError, subprocess.SubprocessError, OSError) as exc:
        if json_out:
            console.print_json(data={"passed": False, "error": str(exc)})
        else:
            console.print(f"[red]Visual audit failed:[/red] {exc}")
        raise typer.Exit(code=1)

    if json_out:
        console.print_json(data=report)
    else:
        status = "[green]PASS[/green]" if report["passed"] else "[red]FAIL[/red]"
        console.print(
            f"Visual Audit ({report['device_serial']} @ {report['density_dpi']}dpi): {status} "
            f"| Clickables: {report['clickable_nodes_checked']} | Findings: {report['finding_count']}"
        )
        for item in report["findings"]:
            console.print(f"  [{item['severity']}] {item['code']} ({item['node']}): {item['detail']}")
        console.print(f"Screenshot: {report['screenshot_path']}")
    if not report["passed"]:
        raise typer.Exit(code=1)


@app.command(name="web-audit")
def web_audit(
    web_dir: Path = typer.Option(Path("web"), "--dir", "-d", help="Web project directory (with package.json)"),
    url: Optional[str] = typer.Option(None, "--url", "-u", help="Optional running base URL (e.g. http://localhost:3000)"),
    routes: Optional[str] = typer.Option(None, "--routes", "-r", help="Comma-separated routes (default: auto-discover)"),
    out_dir: Path = typer.Option(Path(".uniforge_previews/web"), "--out-dir", "-o", help="Screenshot output dir"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON audit report"),
) -> None:
    """Audit a Next.js/Web project via tsc/lint, SSR HTML checks, and headless browser viewports."""
    from uniforge.web_audit import run_web_project_audit

    route_list = [r.strip() for r in routes.split(",") if r.strip()] if routes else None
    report = run_web_project_audit(web_dir, url=url, routes=route_list, out_dir=out_dir)
    if json_out:
        console.print_json(data=report)
    else:
        status = "[green]PASS[/green]" if report["passed"] else "[red]FAIL[/red]"
        console.print(f"Web Audit ({report['web_dir']}): {status} | Routes: {report['routes_checked']}")
        console.print(f"  Static: tsc={report['static_checks']['tsc_passed']} lint={report['static_checks']['lint_passed']}")
        console.print(f"  Browser executed: {report['browser_audit'].get('browser_audit_executed')}")
    if not report["passed"]:
        raise typer.Exit(code=1)


@app.command(name="learn-capture")
def learn_capture(
    project: Path = typer.Option(Path("."), "--project", "-p", help="Project root directory"),
    skill_id: str = typer.Option("uniforge", "--skill", "-s", help="Target skill_id for dev_log proposal"),
    stale_days: int = typer.Option(90, "--stale-days", help="Stale threshold in days"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON digest"),
) -> None:
    """Capture latest dev_logs lesson into governed LearningProposalLedger and show hygiene/effectiveness digest."""
    from uniskill.learner import capture_post_task_proposals

    digest = capture_post_task_proposals(project, skill_id=skill_id, stale_days=stale_days)
    if json_out:
        console.print_json(data=digest)
        return
    console.print(
        f"[bold]Learn Capture ({digest['project']}):[/bold] {digest['capture_status']} "
        f"| Hygiene: dups={digest['hygiene_summary']['duplicate_pairs']}, "
        f"conflicts={digest['hygiene_summary']['conflict_pairs']}, "
        f"stale={digest['hygiene_summary']['stale_skills']} "
        f"| Demote={digest['demotion_candidates']}"
    )


@app.command(name="bridge-call")
def bridge_call(
    tool_name: str = typer.Argument(..., help="AiForge MCP tool name (e.g. aiforge_paradigm_recommend)"),
    args_json: str = typer.Option("{}", "--args", help="JSON object of tool arguments"),
    aiforge_root: Optional[Path] = typer.Option(
        None,
        "--aiforge-root",
        help="Path to AiForge repository (defaults to AIFORGE_REPO_ROOT or sibling AiForge)",
    ),
) -> None:
    """Invoke any AiForge MCP tool directly from UniForge."""
    import json
    from uniforge.mcp_bridge import DEFAULT_AIFORGE_ROOT, UniForgeMcpBridge

    bridge = UniForgeMcpBridge(aiforge_root=aiforge_root or DEFAULT_AIFORGE_ROOT)
    res = bridge.call_tool(tool_name, json.loads(args_json))
    console.print_json(data=res.to_dict())
    if not res.ok:
        raise typer.Exit(code=1)


@app.command(name="schedule-add")
def schedule_add(
    name: str = typer.Argument(..., help="Unique schedule name"),
    command: str = typer.Argument(..., help="Shell command to execute periodically"),
    interval_minutes: int = typer.Option(120, "--interval", help="Interval in minutes"),
    project: Path = typer.Option(Path("."), "--project", "-p", help="Project root directory"),
) -> None:
    """Register a persistent periodic job for UniForge."""
    from uniforge.scheduler import AutonomousScheduleRunner

    job = AutonomousScheduleRunner(project).add_job(name, command, interval_minutes=interval_minutes)
    console.print(f"[green]Scheduled[/green] '{job.name}' every {job.interval_minutes}m -> {job.command}")


@app.command(name="schedule-run")
def schedule_run(
    project: Path = typer.Option(Path("."), "--project", "-p", help="Project root directory"),
    force: bool = typer.Option(False, "--force", help="Run all enabled jobs regardless of interval"),
) -> None:
    """Execute due UniForge scheduled jobs and record results."""
    from uniforge.scheduler import AutonomousScheduleRunner

    report = AutonomousScheduleRunner(project).run_due_jobs(force=force)
    console.print_json(data={"checked": report.checked, "executed": report.executed, "results": report.results})


@app.command(name="schedule-list")
def schedule_list(
    project: Path = typer.Option(Path("."), "--project", "-p", help="Project root directory"),
) -> None:
    """List persisted UniForge scheduled jobs."""
    from dataclasses import asdict
    from uniforge.scheduler import AutonomousScheduleRunner

    jobs = [asdict(j) for j in AutonomousScheduleRunner(project).list_jobs()]
    console.print_json(data=jobs)


@app.command(name="dialogue")
def dialogue_cmd(
    title: str = typer.Option(..., "--title", "-t", help="Invention or engineering goal title"),
    objective: str = typer.Option(..., "--objective", "-o", help="Goal objective"),
    project: Path = typer.Option(Path("."), "--project", "-p", help="Project root directory"),
    ram_mb: int = typer.Option(64, "--ram", help="RAM budget ceiling in MB"),
    max_turns: int = typer.Option(4, "--max-turns", help="Max dialogue turns (1..5)"),
) -> None:
    """Run a bounded Two-Key scientific dialogue between UniForge and AiForge."""
    from uniforge.dialogue_orchestrator import DialogueOrchestrator, VerificationCheck
    from uniforge.unireview import scan_repository

    def _verify(packet: dict, _turn: int) -> VerificationCheck:
        review = scan_repository(project)
        uqi = float(review.get("repo_uqi", 0.0))
        ok = bool(packet.get("formal_proven", False)) and uqi >= 9.0
        fk = "NONE" if ok else ("LOW_UQI" if uqi < 9.0 else "TEST_FAILURE")
        return VerificationCheck(passed=ok, uqi_score=uqi, failure_kind=fk, summary=f"Repo UQI={uqi}")

    summary = DialogueOrchestrator(project_root=project).run_dialogue(
        title=title,
        objective=objective,
        verifier=_verify,
        ram_budget_mb=ram_mb,
        max_turns=max_turns,
    )
    console.print_json(
        data={
            "conversation_id": summary.conversation_id,
            "final_act": summary.final_act,
            "accepted": summary.accepted,
            "turns_executed": summary.turns_executed,
            "transcript_path": summary.transcript_path,
            "uniacf_objective_id": summary.uniacf_objective_id,
            "uniacf_db_path": summary.uniacf_db_path,
        }
    )


@app.command(name="acf-status")
def acf_status_cmd(
    project: Path = typer.Option(Path("."), "--project", "-p", help="Project root directory"),
) -> None:
    """List UniACF v1.2 governed Objectives recorded for this project."""
    from uniforge.uniacf_bridge import list_uniacf_objectives

    console.print_json(data=list_uniacf_objectives(project))


if __name__ == "__main__":
    app()
