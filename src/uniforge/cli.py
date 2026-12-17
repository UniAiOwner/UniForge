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

app = typer.Typer(
    help="UniForge: Sovereign Autonomous Developer Suite & Engineering Machine",
    no_args_is_help=True,
)
repo_app = typer.Typer(
    name="repo",
    help="GitHub Repo Manager: Pre-push secret guard, .gitignore hardener & safe push",
    no_args_is_help=True,
)
spec_app = typer.Typer(
    name="spec",
    help="SpecArchitect Persona: Deep engineering document designer & spec depth auditor",
    no_args_is_help=True,
)
task_app = typer.Typer(
    name="task",
    help="TaskEngine: Graph-driven Task Planner, DAG Manager & Wave Implementor",
    no_args_is_help=True,
)
android_app = typer.Typer(
    name="android",
    help="AndroidEngine: Toolchain check, Android 15/16 compliance, Gradle build/test & ADB QA",
    no_args_is_help=True,
)
design_app = typer.Typer(
    name="design",
    help="DesignEngine & Learning Engine: Context-driven UI/UX compiler, WCAG audit & online learner",
    no_args_is_help=True,
)
invent_app = typer.Typer(
    name="invent",
    help="Research & Invention Engine: Live arXiv/OpenAlex research & feasibility-gated invention specs",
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
rag_app = typer.Typer(help="UF-RAG-01: Unified Evidence Intelligence & Live Code RAG", no_args_is_help=True)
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
    suite_root = Path(os.environ.get("UNIFORGE_HOME", str(Path(__file__).resolve().parents[2]))) / "packages"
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
        # For packages without top-level tests, check subfolder
        res = subprocess.run(cmd, cwd=str(pkg_dir))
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


@repo_app.command("audit")
def repo_audit_cmd(
    path: Path = typer.Argument(Path("."), help="Git repository path to audit"),
    history: bool = typer.Option(False, "--history", help="Also scan git commit history for past bloat/secrets"),
    json_output: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """Audit tracked/staged files for secret leaks, build bloat, and Windows path hazards."""
    from uniforge.repo_manager import GitHubRepoManager

    report = GitHubRepoManager(path).audit(scan_history=history)
    if json_output:
        typer.echo(report.model_dump_json())
        if not report.passed:
            raise typer.Exit(code=1)
        return

    if report.passed and not report.issues:
        console.print(f"[bold green]✓ CLEAN:[/bold green] {report.tracked_files_count} tracked files audited with zero issues.")
        return

    for issue in report.issues:
        color = "red" if issue.severity == "CRITICAL" else "yellow"
        console.print(f"[{color}][{issue.severity}] {issue.category}[/{color}] {issue.path} — {issue.message}")
    if not report.passed:
        raise typer.Exit(code=1)


@repo_app.command("harden")
def repo_harden_cmd(
    path: Path = typer.Argument(Path("."), help="Git repository path to harden"),
    fix: bool = typer.Option(False, "--fix", help="Untrack (git rm --cached) flagged secret/build files while keeping local copies"),
) -> None:
    """Harden .gitignore, enable core.longpaths, and optionally untrack leaked files."""
    from uniforge.repo_manager import GitHubRepoManager

    res = GitHubRepoManager(path).harden(fix_tracked=fix)
    console.print(
        f"[bold green]✓ Hardened:[/bold green] .gitignore updated={res['gitignore_updated']}, "
        f"untracked={res['untracked_count']} file(s)."
    )


@repo_app.command("push")
def repo_push_cmd(
    path: Path = typer.Argument(Path("."), help="Git repository path to push"),
    remote: str = typer.Option("origin", "--remote", "-r", help="Git remote name"),
    branch: Optional[str] = typer.Option(None, "--branch", "-b", help="Branch name (defaults to current HEAD)"),
    force_unsafe: bool = typer.Option(False, "--force-unsafe", help="Bypass pre-push secret & bloat gate"),
) -> None:
    """Run pre-push secret/bloat gate and push cleanly to GitHub."""
    from uniforge.repo_manager import GitHubRepoManager

    res = GitHubRepoManager(path).safe_push(remote=remote, branch=branch, force_unsafe=force_unsafe)
    if res.get("blocked"):
        console.print(f"[bold red]✘ PUSH BLOCKED:[/bold red] {res['reason']}")
        raise typer.Exit(code=1)
    if not res.get("pushed"):
        console.print(f"[bold red]✘ Push Failed:[/bold red] {res.get('stderr') or res.get('stdout')}")
        raise typer.Exit(code=1)
    console.print(f"[bold green]✓ Pushed cleanly:[/bold green] {res['remote']}/{res['branch']}")


@repo_app.command("install-hooks")
def repo_install_hooks_cmd(
    path: Path = typer.Argument(Path("."), help="Git repository path"),
) -> None:
    """Install .git/hooks/pre-push running uniforge repo audit."""
    from uniforge.repo_manager import GitHubRepoManager

    hook = GitHubRepoManager(path).install_hooks()
    console.print(f"[bold green]✓ Installed pre-push hook:[/bold green] {hook}")


@spec_app.command("audit")
def spec_audit_cmd(
    path: Path = typer.Argument(Path("Project Plan"), help="Plan directory or markdown file to audit"),
    min_kb: int = typer.Option(4, "--min-kb", help="Minimum KB required per Principal-grade spec doc"),
    json_output: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """Audit engineering docs for depth, concrete contracts, edge cases, and acceptance criteria."""
    from uniforge.spec_architect import SpecArchitect

    architect = SpecArchitect()
    min_bytes = max(512, min_kb * 1024)
    p = path.resolve()

    if p.is_file():
        item = architect.audit_spec_file(p, min_bytes=min_bytes)
        if json_output:
            typer.echo(item.model_dump_json())
            if not item.passed:
                raise typer.Exit(code=1)
            return
        status_lbl = "[green]PASS[/green]" if item.passed else "[red]FAIL[/red]"
        console.print(f"{status_lbl} {p.name} ({item.size_bytes} bytes, {item.word_count} words)")
        for g in item.gaps:
            console.print(f"  • [yellow]{g}[/yellow]")
        if not item.passed:
            raise typer.Exit(code=1)
        return

    report = architect.audit_spec_dir(p, min_bytes=min_bytes)
    if json_output:
        typer.echo(report.model_dump_json())
        if not report.passed:
            raise typer.Exit(code=1)
        return

    console.print(
        f"[bold cyan]SpecArchitect Audit:[/bold cyan] {report.passed_docs}/{report.total_docs} docs passed (min {min_kb} KB)"
    )
    for item in report.items:
        name = Path(item.file_path).name
        if item.passed:
            console.print(f"  [green]✓ PASS[/green] {name} ({item.size_bytes}B, {item.word_count}w)")
        else:
            console.print(f"  [red]✘ FAIL[/red] {name} ({item.size_bytes}B, {item.word_count}w)")
            for g in item.gaps:
                console.print(f"      - [yellow]{g}[/yellow]")
    if not report.passed:
        raise typer.Exit(code=1)


@spec_app.command("scaffold")
def spec_scaffold_cmd(
    title: str = typer.Argument(..., help="Document step title (e.g. '15. Development Architecture')"),
    project: str = typer.Option(..., "--project", "-p", help="Project name"),
    domain: str = typer.Option("android_fintech", "--domain", "-d", help="Domain tags (e.g. android_ledger)"),
    vision: str = typer.Option("Offline-first reliable application", "--vision", "-v", help="Core vision summary"),
    out: Path = typer.Option(..., "--out", "-o", help="Output markdown file path"),
) -> None:
    """Scaffold a SpecArchitect zero-guesswork engineering blueprint template."""
    from uniforge.spec_architect import SpecArchitect

    content = SpecArchitect().scaffold_step_blueprint(
        step_title=title,
        project_name=project,
        domain=domain,
        vision=vision,
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(content, encoding="utf-8")
    console.print(f"[bold green]✓ SpecArchitect blueprint created:[/bold green] {out}")


@spec_app.command("plan-graph")
def spec_plan_graph_cmd(
    project: str = typer.Argument(..., help="Project name (e.g. UniLedger)"),
    stack: str = typer.Option("android_compose_room", "--stack", "-s", help="Stack: android_compose_room, python_cli, or nextjs_postgres"),
    out_dir: Path = typer.Option(Path("Project Plan"), "--out-dir", "-o", help="Output directory for file_graph.json & ARCHITECTURE_FILE_GRAPH.md"),
) -> None:
    """Pre-decide complete module/file structure, wiring diagram, and verify zero cycles/layer violations."""
    from uniforge.spec_architect import SpecArchitect

    architect = SpecArchitect()
    if stack == "python_cli":
        graph = architect.build_python_cli_graph(project)
    elif stack == "nextjs_postgres":
        graph = architect.build_nextjs_graph(project)
    else:
        graph = architect.build_android_clean_graph(project)
    audit = architect.audit_file_graph(graph)
    md_text = architect.export_file_graph_markdown(graph, audit)

    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / "file_graph.json"
    md_path = out_dir / "ARCHITECTURE_FILE_GRAPH.md"
    json_path.write_text(graph.model_dump_json(indent=2), encoding="utf-8")
    md_path.write_text(md_text, encoding="utf-8")

    console.print(
        f"[bold green]✓ File-Graph Blueprint Generated:[/bold green] {audit.total_files} files | "
        f"DAG Audit: {'PASS' if audit.passed else 'FAIL'}\n"
        f"  • {md_path}\n  • {json_path}"
    )
    if not audit.passed:
        raise typer.Exit(code=1)


@spec_app.command("graph-audit")
def spec_graph_audit_cmd(
    graph_json: Path = typer.Argument(..., help="Path to file_graph.json"),
    json_output: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """Audit a file_graph.json for circular dependencies, layer boundary violations, and dangling refs."""
    from uniforge.spec_architect import FileGraphBlueprint, SpecArchitect

    graph = FileGraphBlueprint.model_validate_json(graph_json.read_text(encoding="utf-8"))
    report = SpecArchitect().audit_file_graph(graph)
    if json_output:
        typer.echo(report.model_dump_json())
        if not report.passed:
            raise typer.Exit(code=1)
        return

    if report.passed:
        console.print(f"[bold green]✓ DAG CLEAN:[/bold green] {report.total_files} files verified (0 cycles, 0 layer violations).")
        return

    for err in report.cycles + report.layer_violations + report.dangling_deps + report.orphan_files:
        console.print(f"[red]✘ {err}[/red]")
    raise typer.Exit(code=1)


@spec_app.command("verify-wiring")
def spec_verify_wiring_cmd(
    graph_json: Path = typer.Argument(..., help="Path to file_graph.json"),
    repo_root: Path = typer.Option(Path("."), "--repo", "-r", help="Repository root containing source files"),
    strict_ast: bool = typer.Option(False, "--strict-ast", help="Enforce AST import, export, and entrypoint wiring checks"),
    json_output: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """Verify live source files against file_graph.json (missing files & forbidden layer imports)."""
    from uniforge.spec_architect import FileGraphBlueprint, SpecArchitect

    graph = FileGraphBlueprint.model_validate_json(graph_json.read_text(encoding="utf-8"))
    report = SpecArchitect().verify_wiring(graph, repo_root, strict_ast=strict_ast)
    if json_output:
        typer.echo(report.model_dump_json())
        if not report.passed:
            raise typer.Exit(code=1)
        return

    console.print(
        f"[bold cyan]Wiring Verification:[/bold cyan] {report.existing_count}/{report.total_planned} planned files present"
    )
    for m in report.missing_files:
        console.print(f"  [yellow]• MISSING:[/yellow] {m}")
    for v in report.layer_import_violations:
        console.print(f"  [red]✘ LAYER VIOLATION:[/red] {v}")
    for u in report.unwired_entrypoints:
        console.print(f"  [red]✘ UNWIRED ENTRYPOINT:[/red] {u}")
    for e in report.missing_exports:
        console.print(f"  [red]✘ MISSING EXPORT:[/red] {e}")
    if not report.passed:
        raise typer.Exit(code=1)
    console.print("[bold green]✓ WIRING VERIFIED: All planned files exist with zero layer violations.[/bold green]")


@spec_app.command("scaffold-graph")
def spec_scaffold_graph_cmd(
    graph_json: Path = typer.Argument(..., help="Path to file_graph.json"),
    repo_root: Path = typer.Option(Path("."), "--repo", "-r", help="Target repository root"),
    force: bool = typer.Option(False, "--force", "-f", help="Overwrite existing files"),
) -> None:
    """Create clean package/docstring stubs for all missing files in file_graph.json."""
    from uniforge.spec_architect import FileGraphBlueprint, SpecArchitect

    graph = FileGraphBlueprint.model_validate_json(graph_json.read_text(encoding="utf-8"))
    created = SpecArchitect().scaffold_graph_stubs(graph, repo_root, force=force)
    console.print(f"[bold green]✓ Scaffolded {len(created)} file stub(s) from {graph_json.name}.[/bold green]")


@task_app.command("plan")
def task_plan_cmd(
    graph_json: Path = typer.Argument(Path("Project Plan/file_graph.json"), help="Path to file_graph.json"),
    repo_root: Path = typer.Option(Path("."), "--repo", "-r", help="Target repository root"),
) -> None:
    """Compile file_graph.json waves into executable DAG tasks inside .unigov/state.db."""
    from uniforge.spec_architect import FileGraphBlueprint
    from uniforge.task_engine import TaskEngine

    graph = FileGraphBlueprint.model_validate_json(graph_json.read_text(encoding="utf-8"))
    res = TaskEngine(repo_root).plan_from_graph(graph)
    console.print(
        f"[bold green]✓ Task DAG Planned:[/bold green] {res['tasks_planned']} tasks across {res['waves']} waves "
        f"({res['dependencies_locked']} dependencies locked)."
    )


@task_app.command("status")
def task_status_cmd(
    repo_root: Path = typer.Option(Path("."), "--repo", "-r", help="Target repository root"),
    json_output: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """Show task board counts and next READY tasks."""
    from uniforge.task_engine import TaskEngine

    board = TaskEngine(repo_root).get_board()
    if json_output:
        typer.echo(board.model_dump_json())
        return
    console.print(
        f"[bold cyan]TaskEngine Board:[/bold cyan] {board.completed}/{board.total_tasks} COMPLETED | "
        f"[green]{board.ready} READY[/green] | [yellow]{board.pending} PENDING[/yellow]"
    )
    for t in board.next_ready_tasks[:12]:
        console.print(f"  • [bold]{t.task_id}[/bold]: {t.title} — {t.description}")


@task_app.command("complete")
def task_complete_cmd(
    task_id: str = typer.Argument(..., help="Task ID (e.g. FILE-domain_repo_ledger)"),
    repo_root: Path = typer.Option(Path("."), "--repo", "-r", help="Target repository root"),
) -> None:
    """Mark a task COMPLETED and unlock downstream dependent tasks."""
    from uniforge.task_engine import TaskEngine

    ok = TaskEngine(repo_root).complete_task(task_id)
    if not ok:
        console.print(f"[red]✘ Task not found:[/red] {task_id}")
        raise typer.Exit(code=1)
    console.print(f"[bold green]✓ Completed:[/bold green] {task_id}")


@task_app.command("implement")
def task_implement_cmd(
    graph_json: Path = typer.Argument(Path("Project Plan/file_graph.json"), help="Path to file_graph.json"),
    repo_root: Path = typer.Option(Path("."), "--repo", "-r", help="Target repository root"),
    all_waves: bool = typer.Option(False, "--all", help="Implement all remaining waves sequentially"),
) -> None:
    """Implement next READY wave (or all waves) from file_graph.json and update state.db."""
    from uniforge.spec_architect import FileGraphBlueprint
    from uniforge.task_engine import TaskEngine

    graph = FileGraphBlueprint.model_validate_json(graph_json.read_text(encoding="utf-8"))
    engine = TaskEngine(repo_root)
    total_impl = 0
    while True:
        res = engine.implement_next_wave(graph, scaffold_missing=True)
        total_impl += res["implemented_count"]
        if not all_waves or res["implemented_count"] == 0:
            break
    board = engine.get_board()
    console.print(
        f"[bold green]✓ Wave Implementation Complete:[/bold green] {total_impl} task(s) implemented | "
        f"Progress: {board.completed}/{board.total_tasks} COMPLETED ({board.ready} READY)"
    )


@task_app.command("schedule")
def task_schedule(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Target repository path"),
    max_workers: int = typer.Option(4, "--max-workers", "-w", help="Max READY tasks to schedule"),
    agent: str = typer.Option("worker", "--agent", "-a", help="Owner agent name for task leases"),
    json_out: bool = typer.Option(False, "--json", help="Output scheduled batch as JSON"),
) -> None:
    """Schedule the next priority batch of READY tasks (domain -> data -> di -> presentation -> app -> test)."""
    from uniforge.task_engine import TaskEngine

    engine = TaskEngine(repo.resolve())
    batch = engine.schedule_next_batch(max_workers=max_workers, owner_agent=agent)
    if json_out:
        typer.echo(json.dumps([item.model_dump() for item in batch], indent=2))
        return

    if not batch:
        console.print("[dim]No READY tasks available to schedule.[/dim]")
        return

    console.print(f"[bold cyan]Scheduled {len(batch)} task(s) for '{agent}':[/bold cyan]")
    for item in batch:
        files_str = ", ".join(item.target_files) if item.target_files else ""
        console.print(f"  -> [bold]{item.task_id}[/bold] {item.title} ({files_str})")


@task_app.command("fail")
def task_fail(
    task_id: str = typer.Argument(..., help="Task ID to mark failed / retry"),
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Target repository path"),
    reason: str = typer.Option("execution error", "--reason", help="Failure reason"),
    max_retries: int = typer.Option(2, "--max-retries", help="Max retries before dead-letter FAILED"),
) -> None:
    """Record a task failure; requeues to READY if within retry budget, else marks FAILED."""
    from uniforge.task_engine import TaskEngine

    engine = TaskEngine(repo.resolve())
    new_status = engine.fail_task(task_id=task_id, reason=reason, max_retries=max_retries)
    if new_status == "NOT_FOUND":
        console.print(f"[bold red]✗ Task not found:[/bold red] {task_id}")
        raise typer.Exit(code=1)
    color = "yellow" if new_status == "READY" else "red"
    console.print(f"[{color}]Task '{task_id}' -> {new_status}[/{color}] ({reason})")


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


@android_app.command("doctor")
def android_doctor(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Android project path"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Inspect JDK 21/17, Android SDK, ADB, and Gradle wrapper readiness."""
    from uniforge.android_engine import AndroidEngine

    info = AndroidEngine().detect_toolchain(repo.resolve())
    if json_out:
        typer.echo(info.model_dump_json(indent=2))
        if not info.ready:
            raise typer.Exit(code=1)
        return
    status = "[green]READY[/green]" if info.ready else "[red]MISSING_TOOLS[/red]"
    console.print(f"Android Toolchain: {status}")
    console.print(f"  JAVA_HOME:    {info.java_home} ({info.java_version})")
    console.print(f"  ANDROID_HOME: {info.android_home}")
    console.print(f"  ADB:          {info.adb_path}")
    console.print(f"  Gradlew:      {info.gradlew_path}")
    if not info.ready:
        raise typer.Exit(code=1)


@android_app.command("check")
def android_check(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Android project path"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Run static Android 15/16, Room migration, Law-000 & ACC-001 compliance gate."""
    from uniforge.android_engine import AndroidEngine

    report = AndroidEngine().check_compliance(repo.resolve())
    if json_out:
        typer.echo(report.model_dump_json(indent=2))
        if not report.passed:
            raise typer.Exit(code=1)
        return
    if report.passed:
        console.print(
            f"[bold green]✓ Android Compliance Passed[/bold green] "
            f"(compileSdk={report.compile_sdk}, targetSdk={report.target_sdk}, warnings={len(report.violations)})"
        )
    else:
        console.print(f"[bold red]✗ Android Compliance Failed ({len(report.violations)} issue(s)):[/bold red]")
        for v in report.violations:
            console.print(f"  [{v.severity}] {v.rule_id} {v.file_path}: {v.message}")
        raise typer.Exit(code=1)


@android_app.command("build")
def android_build(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Android project path"),
    task: str = typer.Option(":app:testDebugUnitTest", "--task", "-t", help="Gradle task (e.g. :app:assembleDebug)"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Run Gradle build/test with auto-detected JDK/SDK and structured error parsing."""
    from uniforge.android_engine import AndroidEngine

    report = AndroidEngine().run_gradle(repo.resolve(), task=task)
    if json_out:
        typer.echo(report.model_dump_json(indent=2))
        if not report.passed:
            raise typer.Exit(code=1)
        return
    if report.passed:
        console.print(f"[bold green]✓ Gradle {task} PASSED[/bold green] in {report.duration_sec}s")
        if report.apk_path:
            console.print(f"  APK: {report.apk_path}")
    else:
        console.print(f"[bold red]✗ Gradle {task} FAILED[/bold red] ({len(report.errors)} parsed error(s)):")
        for err in report.errors:
            console.print(f"  [{err.category}] {err.file_path or ''}:{err.line or ''} — {err.message}")
        raise typer.Exit(code=1)


@android_app.command("qa")
def android_qa(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Android project path"),
    package: str = typer.Option("com.uniledger.app", "--package", "-p", help="Android applicationId"),
    apk: Optional[Path] = typer.Option(None, "--apk", help="Path to APK (defaults to app/build/outputs/apk/debug/app-debug.apk)"),
    screenshot: Optional[Path] = typer.Option(None, "--screenshot", help="Save live screencap + run uiautomator bounds audit"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Install APK on connected ADB device, launch app, and scan logcat for crashes/ANRs."""
    from uniforge.android_engine import AndroidEngine

    apk_path = apk or (repo.resolve() / "app" / "build" / "outputs" / "apk" / "debug" / "app-debug.apk")
    report = AndroidEngine().adb_qa(apk_path, package_name=package, screenshot_out=screenshot)
    if json_out:
        typer.echo(report.model_dump_json(indent=2))
        if not report.passed:
            raise typer.Exit(code=1)
        return
    if report.passed:
        console.print(f"[bold green]✓ ADB QA Passed[/bold green] on {report.device_serial}: {report.message}")
    else:
        console.print(f"[bold yellow]! ADB QA:[/bold yellow] {report.message}")
        raise typer.Exit(code=1)


@android_app.command("screencap")
def android_screencap(
    out_png: Path = typer.Option(Path("screen_audit.png"), "--out", "-o", help="Output PNG path"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Capture live ADB screencap + uiautomator XML bounds audit."""
    from uniforge.android_engine import AndroidEngine

    report = AndroidEngine().screencap_and_uiautomator_audit(out_png)
    if json_out:
        typer.echo(report.model_dump_json(indent=2))
    else:
        console.print(f"[bold cyan]ADB UI Audit:[/bold cyan] {report.message} (clickable={report.clickable_count})")
    if not report.passed:
        raise typer.Exit(code=1)


@android_app.command("release-check")
def android_release_check(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Android project path"),
    bundle: bool = typer.Option(False, "--bundle", help="Run :app:bundleRelease and verify AAB size budget"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Audit R8 minification, secret hygiene, and optional release AAB bundle."""
    from uniforge.android_engine import AndroidEngine

    report = AndroidEngine().release_check(repo, run_bundle=bundle)
    if json_out:
        typer.echo(report.model_dump_json(indent=2))
    else:
        status = "[bold green]PASSED[/bold green]" if report.passed else "[bold red]FAILED[/bold red]"
        console.print(f"[bold cyan]Android Release Check:[/bold cyan] {status}")
        for v in report.violations:
            console.print(f"  [red]✘[/red] {v}")
    if not report.passed:
        raise typer.Exit(code=1)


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



@rag_app.command("status")
def rag_status_cmd(json_out: bool = typer.Option(False, "--json", help="Output JSON")) -> None:
    """Show UniMemory and UF-RAG-01 evidence ledger counts."""
    from uniforge.evidence_rag import EvidenceIntelligenceEngine

    eng = EvidenceIntelligenceEngine()
    try:
        res = eng.status_report()
        if json_out:
            typer.echo(json.dumps(res, indent=2))
        else:
            console.print(f"[bold cyan]UF-RAG-01 Status:[/bold cyan] {res['counts']}")
    finally:
        eng.close()


@rag_app.command("index")
def rag_index_cmd(
    repo: Path = typer.Argument(Path("."), help="Target repository root"),
    project_id: Optional[str] = typer.Option(None, "--project", help="Project scope override"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Idempotently ingest UniGov, campaign evidence, wiring graph, and change logs into UniMemory."""
    from uniforge.evidence_rag import EvidenceIntelligenceEngine

    eng = EvidenceIntelligenceEngine()
    try:
        res = eng.index_all(repo, project_id=project_id)
        if json_out:
            typer.echo(json.dumps(res, indent=2))
        else:
            console.print(f"[bold green]✓ UF-RAG-01 Indexed ({res['project_id']}):[/bold green] {res}")
    finally:
        eng.close()


@rag_app.command("query")
def rag_query_cmd(
    query: str = typer.Argument(..., help="Natural-language or symbol query"),
    project: Optional[str] = typer.Option(None, "--project", "-p", help="Filter by project scope"),
    repo: Optional[Path] = typer.Option(None, "--repo", "-r", help="Optional repo root for stale check"),
    top_k: int = typer.Option(8, "--top-k", "-k", help="Max items per tier"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Query Vision + Code + Wiring + Change + Verification Evidence with provenance."""
    from uniforge.evidence_rag import EvidenceIntelligenceEngine

    eng = EvidenceIntelligenceEngine()
    try:
        res = eng.query_intelligence(query, project_scope=project, repo_root=repo, top_k=top_k)
        if json_out:
            typer.echo(json.dumps(res, indent=2))
        else:
            console.print(
                f"[bold cyan]UF-RAG-01 Query ({res['intent']}):[/bold cyan] "
                f"evidence={res['evidence_count']}, memory={res['memory_candidates_count']}, statuses={res['verification_statuses']}"
            )
            for item in res["evidence"][:5]:
                console.print(f"  • [{item['status']}] {item['subject_id']} ({item['source_path']}): {item['summary'][:120]}")
    finally:
        eng.close()


@rag_app.command("verify")
def rag_verify_cmd(
    repo: Path = typer.Argument(Path("."), help="Repository root to check for stale indexes"),
    project: Optional[str] = typer.Option(None, "--project", "-p", help="Project scope override"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Detect stale VFS hashes and verify evidence ledger integrity."""
    from uniforge.evidence_rag import EvidenceIntelligenceEngine

    eng = EvidenceIntelligenceEngine()
    try:
        res = eng.detect_stale_files(repo, project_id=project)
        if json_out:
            typer.echo(json.dumps(res, indent=2))
        else:
            console.print(
                f"[bold cyan]UF-RAG-01 Stale Check ({res['project_id']}):[/bold cyan] "
                f"tracked={res['tracked_files']}, stale={len(res['stale_files'])}, missing={len(res['missing_files'])}"
            )
    finally:
        eng.close()


@design_app.command("generate")
def design_generate_cmd(
    vision: str = typer.Argument(..., help="App vision / domain context"),
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Target repository directory"),
    name: str = typer.Option("UniApp", "--name", "-n", help="Project name"),
    stack: str = typer.Option("kotlin_android", "--stack", "-s", help="kotlin_android | nextjs_postgres | python_cli"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Generate DTCG design tokens, WCAG-verified palettes, and stack-native starter UI."""
    from uniforge.design_engine import DesignEngine

    res = DesignEngine(repo).generate(vision=vision, project_name=name, stack=stack)
    if json_out:
        typer.echo(res.model_dump_json(indent=2))
    else:
        console.print(f"[bold green]✓ Design System Generated:[/bold green] {res.spec.archetype} ({len(res.generated_files)} file(s))")
    if not res.audit.passed:
        raise typer.Exit(code=1)


@design_app.command("audit")
def design_audit_cmd(
    vision: str = typer.Argument("General workspace", help="App vision context"),
    repo: Optional[Path] = typer.Option(None, "--repo", "-r", help="Audit generated UI files in repository"),
    stack: str = typer.Option("kotlin_android", "--stack", "-s", help="Target stack"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Audit generated design tokens and UI code for WCAG 2.2 contrast, 48dp bounds, and layout rules."""
    from uniforge.design_engine import DesignEngine

    eng = DesignEngine(repo)
    spec = eng.build_spec(vision=vision, stack=stack)
    rep = eng.audit_repo_ui(spec=spec) if repo is not None else eng.audit_spec(spec)
    if json_out:
        typer.echo(rep.model_dump_json(indent=2))
    else:
        console.print(f"[bold cyan]Design Audit:[/bold cyan] passed={rep.passed} ({len(rep.contrast_checks)} contrast checks, {len(rep.violations)} violations)")
        for v in rep.violations:
            console.print(f"  [red]✘[/red] {v}")
    if not rep.passed:
        raise typer.Exit(code=1)


@design_app.command("learn")
def design_learn_cmd(
    topic: Optional[str] = typer.Option(None, "--topic", "-t", help="Optional design topic filter"),
    url: Optional[str] = typer.Option(None, "--url", "-u", help="Optional public design doc URL"),
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Target repository directory"),
    offline_only: bool = typer.Option(False, "--offline-only", help="Seed verified 2026 baselines without network"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Learn verified UI/UX patterns from trusted online docs and sync to UniMemory."""
    import json as _json
    from uniforge.design_engine import DesignLearningEngine

    res = DesignLearningEngine(repo).learn_curated(topic=topic, custom_url=url, offline_seed_only=offline_only)
    if json_out:
        typer.echo(_json.dumps(res, indent=2))
    else:
        console.print(
            f"[bold green]✓ Design Knowledge Updated:[/bold green] online={res['online_fetched']}, "
            f"seeded={res['seeded_baselines']}, total={res['total_patterns']}"
        )


@design_app.command("knowledge")
def design_knowledge_cmd(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Target repository directory"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """List learned UI/UX design pattern cards."""
    import json as _json
    from uniforge.design_engine import DesignLearningEngine

    cards = DesignLearningEngine(repo).load_patterns()
    if json_out:
        typer.echo(_json.dumps([c.model_dump() for c in cards], indent=2))
    else:
        console.print(f"[bold cyan]Learned Design Patterns ({len(cards)}):[/bold cyan]")
        for c in cards:
            console.print(f"  • [bold]{c.pattern_id}[/bold] — {c.title} ({c.source_url})")


@invent_app.command("research")
def invent_research_cmd(
    query: str = typer.Argument(..., help="Research topic query"),
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Target repository directory"),
    limit: int = typer.Option(4, "--limit", "-l", help="Max findings"),
    offline_only: bool = typer.Option(False, "--offline-only", help="Use local stack + offline cache only"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Query OpenAlex, arXiv, and local stack context for engineering research signals."""
    import json as _json
    from uniforge.invention_engine import InventionEngine

    findings = InventionEngine(repo).research_topic(query, max_results=limit, offline_only=offline_only)
    if json_out:
        typer.echo(_json.dumps([f.model_dump() for f in findings], indent=2))
    else:
        console.print(f"[bold cyan]Research Findings ({len(findings)}):[/bold cyan]")
        for f in findings:
            console.print(f"  • [{f.source}] {f.title}")


@invent_app.command("propose")
def invent_propose_cmd(
    domain: str = typer.Argument(..., help="Problem domain (e.g. 'Retail POS', 'Pharmacy Sync')"),
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Target repository directory"),
    stack: str = typer.Option("kotlin_android", "--stack", "-s", help="Target stack"),
    export_specs: bool = typer.Option(False, "--export-specs", help="Write PLANNING/INV-*.md files for accepted proposals"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Synthesize feasibility-gated invention proposals from research & stack constraints."""
    import json as _json
    from uniforge.invention_engine import InventionEngine

    eng = InventionEngine(repo)
    proposals = eng.propose_inventions(problem_domain=domain, stack=stack)
    if export_specs:
        for p in proposals:
            if p.accepted:
                eng.export_invention_spec(p)
    if json_out:
        typer.echo(_json.dumps([p.model_dump() for p in proposals], indent=2))
    else:
        for p in proposals:
            tag = "[green]ACCEPTED[/green]" if p.accepted else "[red]REJECTED[/red]"
            console.print(f"  • {p.invention_id} {tag} ({p.overall_score}): {p.title}")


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
