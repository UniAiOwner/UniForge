"""Modular UniForge CLI sub-apps extracted from uniforge.cli."""

import json
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

console = Console()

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


