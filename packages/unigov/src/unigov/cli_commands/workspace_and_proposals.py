from __future__ import annotations

import json
import logging
import subprocess
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table


logger = logging.getLogger(__name__)

sub = typer.Typer()
console = Console()


@sub.command(name="worktree-create")
def worktree_create_cmd(
    task_id: str = typer.Argument(..., help="Task ID to isolate in ephemeral worktree"),
) -> None:
    """Create an isolated ephemeral Git worktree for executing a task."""
    from ..worktree import create_task_worktree
    try:
        wt = create_task_worktree(Path("."), task_id)
        console.print(f"[bold green]Ephemeral worktree created:[/bold green] {wt}")
    except Exception as exc:
        console.print(f"[bold red]Worktree error:[/bold red] {exc}")
        raise typer.Exit(1)


@sub.command(name="worktree-merge")
def worktree_merge_cmd(
    task_id: str = typer.Argument(..., help="Task ID worktree to merge into current branch"),
) -> None:
    """Merge an isolated task worktree into current branch after verification."""
    from ..worktree import merge_task_worktree
    success = merge_task_worktree(Path("."), task_id)
    if success:
        console.print(f"[bold green]Successfully merged worktree for task {task_id}![/bold green]")
    else:
        console.print(f"[bold red]Failed to merge worktree for task {task_id}.[/bold red]")
        raise typer.Exit(1)


@sub.command(name="worktree-cleanup")
def worktree_cleanup_cmd(
    task_id: str = typer.Argument(..., help="Task ID worktree to clean up"),
) -> None:
    """Clean up and remove an ephemeral task worktree."""
    from ..worktree import cleanup_task_worktree
    cleanup_task_worktree(Path("."), task_id)
    console.print(f"[yellow]Cleaned up worktree for task {task_id}.[/yellow]")


@sub.command(name="project")
def project_cmd(
    switch_to: Optional[str] = typer.Argument(None, help="Project name or path to switch active context to"),
) -> None:
    """Show or switch the active project remembered by UniGov across all sessions."""
    from ..db import get_registry_data, save_registry_data
    reg = get_registry_data()
    if switch_to:
        target_path = None
        target_name = switch_to
        if switch_to in reg.get("projects", {}):
            target_path = Path(reg["projects"][switch_to])
        else:
            p = Path(switch_to).resolve()
            if (p / ".unigov").exists() or (p / ".antigravity").exists():
                target_path = p
                target_name = p.name
        if not target_path or not target_path.exists():
            console.print(f"[bold red]Error:[/bold red] Project '{switch_to}' not found or not initialized.")
            raise typer.Exit(1)
        reg["active_project"] = target_name
        reg["active_path"] = str(target_path)
        if "projects" not in reg:
            reg["projects"] = {}
        reg["projects"][target_name] = str(target_path)
        save_registry_data(reg)
        console.print(f"[bold green]Switched active project to:[/bold green] [bold cyan]{target_name}[/bold cyan] ({target_path})")
        return

    active = reg.get("active_project", "None")
    active_path = reg.get("active_path", "None")
    console.print(f"[bold]Active Project:[/bold] [bold cyan]{active}[/bold cyan] ({active_path})")
    if reg.get("projects"):
        console.print("\n[bold]Known Ecosystem Projects:[/bold]")
        for name, path in reg["projects"].items():
            marker = "[green]● ACTIVE[/green]" if name == active else "[dim]○[/dim]"
            console.print(f"  {marker} [bold]{name}[/bold] -> {path}")


@sub.command(name="install-service")
def install_service_cmd(
    interval: int = typer.Option(30, "--interval", "-i", help="Watch cycle interval in seconds"),
) -> None:
    """Install and enable UniGov Continuous Watcher as a persistent Linux systemd user daemon."""
    import sys
    systemd_user_dir = Path.home() / ".config" / "systemd" / "user"
    systemd_user_dir.mkdir(parents=True, exist_ok=True)
    service_file = systemd_user_dir / "unigov-watcher.service"

    python_bin = sys.executable
    service_content = f"""[Unit]
Description=UniGov Continuous Sovereign Project Governance & Drift Sentinel
After=default.target

[Service]
Type=simple
ExecStart={python_bin} -m unigov.cli watch --daemon --interval {interval}
Restart=always
RestartSec=5s
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=default.target
"""
    service_file.write_text(service_content, encoding="utf-8")
    console.print(f"[bold green]Wrote systemd service unit:[/bold green] {service_file}")

    try:
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
        subprocess.run(["systemctl", "--user", "enable", "--now", "unigov-watcher.service"], check=True)
        console.print("[bold green]UniGov Continuous Watcher service enabled and started via systemd![/bold green]")
        console.print("[cyan]Check status anytime:[/cyan] systemctl --user status unigov-watcher.service")
    except Exception as exc:
        console.print(f"[yellow]Warning enabling systemd service:[/yellow] {exc}")


@sub.command(name="stress-test")
def stress_test_cmd(
    task_id: str = typer.Argument(..., help="Task ID to attack with adversarial tests"),
    model: Optional[str] = typer.Option(None, "--model", "-m", help="LLM model override"),
    provider: Optional[str] = typer.Option(None, "--provider", "-p", help="Provider override (gemini|ollama)"),
) -> None:
    """Execute Adversarial Invariant Breaker on a task to detect edge-case flaws before release."""
    from ..stress import execute_stress_test
    success = execute_stress_test(task_id, model=model, provider=provider)
    if not success:
        raise typer.Exit(1)


@sub.command(name="audit-migration")
def audit_migration_cmd(
    migration_file: Path = typer.Argument(..., help="Path to Room or SQL migration file to audit"),
) -> None:
    """Audit Room or SQL migration for zero-downtime safety, missing defaults, and schema traps."""
    from ..migration_guard import execute_migration_audit
    is_safe = execute_migration_audit(migration_file)
    if not is_safe:
        raise typer.Exit(1)


@sub.command(name="init-ci")
def init_ci_cmd(
    target_path: Path = typer.Option(Path(".github/workflows/unigov-gate.yml"), "--path", "-p", help="Workflow path"),
    force: bool = typer.Option(False, "--force", "-f", help="Overwrite existing workflow file"),
) -> None:
    """Generate GitHub Actions Sovereign Governance Gate workflow to enforce constitutional rules on PRs."""
    if target_path.exists() and not force:
        console.print(f"[yellow]Workflow already exists at '{target_path}'. Use --force to overwrite.[/yellow]")
        return

    target_path.parent.mkdir(parents=True, exist_ok=True)
    workflow_yaml = """name: UniGov Sovereign Governance Gate

on:
  pull_request:
    branches: [ main, master ]
  push:
    branches: [ main, master ]

jobs:
  governance-gate:
    name: Constitutional Architecture & Drift Gate
    runs-on: ubuntu-latest
    steps:
      - name: Checkout Code
        uses: actions/checkout@v4
        with:
          fetch-depth: 0

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install UniGov Engine
        run: |
          python -m pip install --upgrade pip
          pip install .

      - name: 1. Drift & Secret Firewall
        run: |
          unigov check-drift --skip-llm

      - name: 2. Specification & Invariants Verification
        run: |
          unigov verify-spec

      - name: 3. Offline Health & Orphan File Audit
        run: |
          unigov audit
"""
    target_path.write_text(workflow_yaml, encoding="utf-8")
    console.print(f"[bold green]Generated GitHub Actions Sovereign Gate:[/bold green] `{target_path}`")


@sub.command(name="analyze")
def analyze_cmd(
    strict: bool = typer.Option(False, "--strict", "-s", help="Fail with exit code 1 if consistency score is under 90% or ghost tasks exist"),
    dir: Path = typer.Option(Path("."), "--dir", "-d", help="Project workspace root directory"),
) -> None:
    """Run Spec-Kit Cross-Artifact Consistency Analysis (Specs vs Invariants vs WBS Tasks)."""
    from ..analyzer import run_artifact_analysis, print_analysis_report
    result = run_artifact_analysis(dir)
    print_analysis_report(result, console)
    if strict and (result["consistency_score"] < 90.0 or result["ghost_tasks"]):
        console.print("[bold red]CI Gate Failure: Cross-artifact consistency under threshold![/bold red]")
        raise typer.Exit(code=1)


@sub.command(name="budget")
def budget_cmd(
    file_path: Optional[Path] = typer.Argument(None, help="Optional file or prompt to calculate token budget for"),
    window: int = typer.Option(200_000, "--window", "-w", help="Context window limit of target LLM"),
    dir: Path = typer.Option(Path("."), "--dir", "-d", help="Project root"),
) -> None:
    """Calculate GSD Context-Rot Token Budget and verify 0-30% cognitive sweet spot."""
    from ..context_bundler import calculate_token_budget
    from ..companion import get_companion_state

    if file_path and file_path.is_file():
        text = file_path.read_text(encoding="utf-8", errors="ignore")
        source = f"File: {file_path.name}"
    else:
        # Measure active task context payload
        state = get_companion_state(dir)
        text = json.dumps(state, indent=2, default=str)
        source = "Active Companion & Task State"

    budget = calculate_token_budget(text, context_window=window)
    tokens = budget["estimated_tokens"]
    pct = budget["utilization_pct"]
    zone = budget["zone"]
    color = "green" if zone == "SWEET_SPOT" else ("yellow" if zone == "CAUTION" else "red")

    table = Table(title=f"🧠 Context-Rot Token Budget Meter ({source})", box=None)
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="bold white")
    table.add_column("Interpretation", style="dim")

    table.add_row("Estimated Tokens", f"{tokens:,}", f"~{tokens * 3.85:.0f} characters")
    table.add_row("Context Window", f"{window:,}", "Max token ceiling")
    table.add_row("Utilization", f"[{color}]{pct}%[/{color}]", "Sweet spot target: <= 30.0%")
    table.add_row("Zone Status", f"[{color}]{budget['status_label']}[/{color}]", budget["recommendation"])

    console.print(Panel(table, border_style=color))


@sub.command(name="propose")
def propose_cmd(
    slug: str = typer.Argument(..., help="Alphanumeric slug for the change proposal"),
    title: Optional[str] = typer.Option(None, "--title", "-t", help="Descriptive human-readable title"),
    dimension: str = typer.Option("02_DATA_AND_STORAGE", "--dimension", "-dim", help="Primary architectural dimension"),
    dir: Path = typer.Option(Path("."), "--dir", "-d", help="Project workspace root"),
) -> None:
    """Scaffold a change-centric delta proposal in .unigov/proposals/ (OpenSpec RFC workflow)."""
    from ..proposals import scaffold_proposal
    res = scaffold_proposal(dir, slug=slug, title=title, dimension=dimension)
    console.print(Panel(
        f"[bold green]Scaffolded Delta Proposal: {res['proposal_id']}[/bold green]\n"
        f"Slug: [cyan]{res['slug']}[/cyan]\n"
        f"Location: [cyan]{res['directory']}[/cyan]\n"
        f"Files: {', '.join(res['files_created'])}\n"
        f"Next: Review & edit [bold white]{res['directory']}/delta_spec.json[/bold white] then run [cyan]unigov apply-proposal {res['slug']}[/cyan]"
    ))


@sub.command(name="list-proposals")
def list_proposals_cmd(
    dir: Path = typer.Option(Path("."), "--dir", "-d", help="Project workspace root"),
) -> None:
    """List all registered change proposals in .unigov/proposals/."""
    from ..proposals import list_proposals
    proposals = list_proposals(dir)
    if not proposals:
        console.print("[yellow]No proposals found in .unigov/proposals/. Create one with `unigov propose <slug>`.[/yellow]")
        return

    table = Table(title="📜 Registered UniGov Change Proposals (OpenSpec RFC)", box=None)
    table.add_column("Slug", style="cyan")
    table.add_column("Proposal ID", style="bold white")
    table.add_column("Title", style="white")
    table.add_column("Target Dimension", style="dim")
    table.add_column("Invariants Added", style="magenta")
    table.add_column("Status", style="bold")

    for p in proposals:
        status_color = "green" if p["status"] == "APPLIED" else "yellow"
        table.add_row(
            p["slug"],
            p["proposal_id"],
            p["title"],
            p["target_dimension"],
            str(p["added_count"]),
            f"[{status_color}]{p['status']}[/{status_color}]"
        )
    console.print(table)


@sub.command(name="proposals")
def proposals_alias(
    dir: Path = typer.Option(Path("."), "--dir", "-d", help="Project workspace root"),
) -> None:
    """Alias for list-proposals."""
    list_proposals_cmd(dir=dir)


@sub.command(name="apply-proposal")
def apply_proposal_cmd(
    slug: str = typer.Argument(..., help="Slug of the proposal to apply"),
    dir: Path = typer.Option(Path("."), "--dir", "-d", help="Project workspace root"),
) -> None:
    """Apply and merge an approved delta proposal into master architecture & record ADR."""
    from ..proposals import apply_proposal
    res = apply_proposal(dir, slug=slug)
    if not res["success"]:
        console.print(f"[bold red]Failed to apply proposal:[/bold red] {res.get('error')}")
        raise typer.Exit(code=1)

    console.print(Panel(
        f"[bold green]Applied Change Proposal: {res['proposal_id']}[/bold green]\n"
        f"Status: [green]APPLIED[/green]\n"
        f"ADR Ledger Updated: [cyan]{res['adr_recorded']}[/cyan]"
    ))


@sub.command(name="repomap")
def repomap_cmd(
    dir: Path = typer.Option(Path("."), "--dir", "-d", help="Project workspace root"),
    tokens: int = typer.Option(2048, "--tokens", "-t", help="Max token budget for repomap"),
    top: int = typer.Option(50, "--top", "-n", help="Max symbols to display"),
) -> None:
    """Generate PageRank-centralized AST RepoMap fitting within context budget (inspired by Aider)."""
    from ..ast_graph import generate_repomap
    repomap_str = generate_repomap(project_root=dir, max_tokens=tokens, top_n=top)
    console.print(repomap_str)


@sub.command(name="blast-radius")
def blast_radius_cmd(
    file_path: str = typer.Argument(..., help="Target file path to analyze for impact"),
    symbol: Optional[str] = typer.Option(None, "--symbol", "-s", help="Specific target symbol inside the file"),
    depth: int = typer.Option(3, "--depth", help="Call propagation depth (1 to 3 steps)"),
    dir: Path = typer.Option(Path("."), "--dir", "-d", help="Project workspace root"),
) -> None:
    """Analyze 2-3 step upstream (callers) and downstream (callees) architectural blast radius."""
    from ..ast_graph import calculate_blast_radius
    report = calculate_blast_radius(project_root=dir, target_path=file_path, target_symbol=symbol, max_depth=depth)

    color = "red" if report.risk_level == "HIGH" else ("yellow" if report.risk_level == "MEDIUM" else "green")

    table = Table(title=f"Architectural Blast-Radius Analysis: {report.target_file}")
    table.add_column("Property", style="bold cyan")
    table.add_column("Details", style="white")

    table.add_row("Target File", report.target_file)
    table.add_row("Target Symbol", report.target_symbol or "[dim]All file symbols[/dim]")
    table.add_row("Risk Level", f"[{color}]{report.risk_level}[/{color}]")
    table.add_row("Risk Summary", report.risk_summary)
    table.add_row("Total Impacted Files", str(len(report.impacted_files)))
    table.add_row("Upstream Callers", str(len(report.upstream_callers)))
    table.add_row("Downstream Callees", str(len(report.downstream_callees)))

    console.print(table)

    if report.upstream_callers:
        up_table = Table(title="Upstream Dependents (Who will break if this changes?)")
        up_table.add_column("Caller Symbol", style="bold green")
        up_table.add_column("Caller File", style="white")
        up_table.add_column("Step Depth", style="magenta")
        up_table.add_column("Calls", style="cyan")
        for u in report.upstream_callers[:15]:
            up_table.add_row(u["symbol"], u["file_path"], str(u["depth"]), u["calls"])
        console.print(up_table)


@sub.command("version")
def version_cmd():
    """Display UniGov Sovereign Governance Engine version."""
    console.print("[bold cyan]UniGov Sovereign Autonomous Governance Engine[/bold cyan] [bold green]v1.1.0[/bold green]")
    console.print("[dim]Part of UniForge Sovereign Developer Suite (9 Integrated Pillars)[/dim]")


@sub.command("audit-self")
def audit_self_cmd():
    """Run holistic self-audit on UniGov itself and display upgrade recommendations."""
    from ..self_audit import run_self_audit, render_self_audit_report
    report = run_self_audit()
    render_self_audit_report(report)


@sub.command("dead-code")
def dead_code_cmd(
    target_path: Optional[str] = typer.Argument(".", help="Directory or project path to scan"),
    show_medium: bool = typer.Option(False, "--show-medium", "-m", help="Include medium-confidence (test-only referenced) symbols"),
    export_json: Optional[str] = typer.Option(None, "--export", "-e", help="Export audit results to a JSON file"),
):
    """Safe, Non-Destructive Dead Code & Orphan AST Analyzer for Kotlin, Python, JS/TS."""
    from ..dead_code import DeadCodeScanner, render_dead_code_report
    path = Path(target_path).resolve()
    console.print(f"[bold cyan]Scanning for unreferenced symbols & orphan files in:[/bold cyan] {path}...\n")
    scanner = DeadCodeScanner(path)
    report = scanner.scan()
    render_dead_code_report(report, show_medium=show_medium)

    if export_json:
        out = Path(export_json)
        data = {
            "project_root": str(report.project_root),
            "scanned_files": report.total_files_scanned,
            "total_dead_lines": report.total_dead_lines,
            "high_confidence_symbols": [
                {
                    "file": str(s.file_path),
                    "name": s.symbol_name,
                    "type": s.symbol_type,
                    "line": s.start_line,
                    "est_lines": s.line_count,
                    "reason": s.reason,
                }
                for s in report.dead_symbols if s.confidence == "HIGH"
            ],
            "dead_files": [str(f) for f in report.dead_files],
        }
        out.write_text(json.dumps(data, indent=2))
        console.print(f"\n[bold green]Report exported successfully to {out}[/bold green]")



def register(app: typer.Typer, _console: Console | None = None) -> None:
    app.registered_commands.extend(sub.registered_commands)
