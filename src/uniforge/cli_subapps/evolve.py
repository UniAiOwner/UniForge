"""UniForge `evolve` CLI subapp: Deep Self-Awareness, Upgrade Suggestions & UniEvolve Gates."""

from __future__ import annotations

import json as _json
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

evolve_app = typer.Typer(
    help="Deep Self-Awareness, Tarjan-SCC Architecture Map, Self-Upgrade Suggestions & UniEvolve Gates."
)
_console = Console()


@evolve_app.command("awareness")
def evolve_awareness_cmd(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Repository root to introspect"),
    no_persist: bool = typer.Option(False, "--no-persist", help="Do not write .unigov/self_awareness.json"),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON self-awareness snapshot"),
) -> None:
    """Inspect every module deeply (AST, Tarjan-SCC cycles, blast radius, tests, delta)."""
    from uniforge.self_awareness import inspect_self_architecture

    snap = inspect_self_architecture(repo, persist=not no_persist)
    if json_out:
        typer.echo(snap.model_dump_json(indent=2))
        return

    _console.print(
        Panel(
            f"[bold]Repo:[/bold] {snap.repo_root}\n"
            f"[bold]Modules:[/bold] {snap.total_modules} | [bold]Test Files:[/bold] {snap.total_test_files} | "
            f"[bold]Total LOC:[/bold] {snap.total_lines}\n"
            f"[bold]Tarjan SCC Cycles:[/bold] {len(snap.dependency_cycles)} | "
            f"[bold]Untested High-Blast (>=3):[/bold] {snap.untested_high_blast_count}\n"
            f"[bold]Delta:[/bold] +{len(snap.delta.added)} added, "
            f"~{len(snap.delta.modified)} modified, -{len(snap.delta.removed)} removed",
            title="UniForge Deep Self-Awareness",
            border_style="cyan",
        )
    )

    table = Table(title="Top Modules by Transitive Blast Radius")
    table.add_column("Module", style="bold cyan")
    table.add_column("Pkg", style="dim")
    table.add_column("LOC", justify="right")
    table.add_column("Blast", justify="right", style="yellow")
    table.add_column("Tests", justify="center")
    table.add_column("Kernel Lock", justify="center")

    top_mods = sorted(snap.modules, key=lambda m: (-m.transitive_blast_radius, -m.lines))[:20]
    for m in top_mods:
        table.add_row(
            m.module_name,
            m.package,
            str(m.lines),
            str(m.transitive_blast_radius),
            f"[green]{len(m.matching_tests)}[/green]" if m.has_tests else "[red]0[/red]",
            "LOCKED" if m.is_immutable_kernel else "-",
        )
    _console.print(table)


@evolve_app.command("suggest")
def evolve_suggest_cmd(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Repository root to analyze"),
    limit: int = typer.Option(15, "--limit", "-n", help="Max suggestions to display"),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON suggestions"),
) -> None:
    """Synthesize ranked, evidence-backed self-upgrade suggestions."""
    from uniforge.self_awareness import generate_upgrade_suggestions, inspect_self_architecture

    snap = inspect_self_architecture(repo, persist=True)
    suggestions = generate_upgrade_suggestions(repo, snapshot=snap)
    if json_out:
        typer.echo(
            _json.dumps(
                {
                    "repo_root": snap.repo_root,
                    "total_suggestions": len(suggestions),
                    "suggestions": [s.model_dump() for s in suggestions[:limit]],
                },
                indent=2,
            )
        )
        return

    if not suggestions:
        _console.print("[bold green]No architectural or hygiene upgrades needed right now.[/bold green]")
        return

    table = Table(title=f"UniForge Self-Upgrade Suggestions ({min(limit, len(suggestions))}/{len(suggestions)})")
    table.add_column("ID", style="bold cyan", width=8)
    table.add_column("Priority", width=10)
    table.add_column("Category", style="yellow", width=24)
    table.add_column("Target", style="white")
    table.add_column("Rationale", style="dim")

    for s in suggestions[:limit]:
        color = "red" if s.priority in {"CRITICAL", "HIGH"} else ("yellow" if s.priority == "MEDIUM" else "dim")
        table.add_row(s.suggestion_id, f"[{color}]{s.priority}[/{color}]", s.category, s.target_module, s.rationale)
    _console.print(table)


@evolve_app.command("list")
def evolve_list_cmd(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Repository root"),
    status: Optional[str] = typer.Option(None, "--status", "-s", help="Filter by EvolutionStatus"),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON proposals"),
) -> None:
    """List UniEvolve proposals from .unigov/evolution.db."""
    from unigov.evolution import EvolutionStatus, SandboxEvolutionEngine

    engine = SandboxEvolutionEngine(repo.resolve())
    status_filter = EvolutionStatus(status.upper()) if status else None
    proposals = engine.ledger.list_proposals(status=status_filter)
    if json_out:
        typer.echo(_json.dumps([p.model_dump() for p in proposals], indent=2))
        return
    if not proposals:
        _console.print("[dim]No evolution proposals found in ledger.[/dim]")
        return

    table = Table(title="UniEvolve Sandbox Proposals")
    table.add_column("ID", style="bold cyan")
    table.add_column("Status")
    table.add_column("Metric")
    table.add_column("Target File")
    for p in proposals:
        table.add_row(p.proposal_id, p.status.value, p.target_metric.value, p.target_file)
    _console.print(table)


@evolve_app.command("show")
def evolve_show_cmd(
    proposal_id: str = typer.Argument(..., help="Proposal ID to inspect"),
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Repository root"),
) -> None:
    """Inspect diff and verification status for an evolution proposal."""
    from unigov.evolution import SandboxEvolutionEngine

    engine = SandboxEvolutionEngine(repo.resolve())
    p = engine.ledger.get_proposal(proposal_id)
    if not p:
        _console.print(f"[bold red]Proposal '{proposal_id}' not found.[/bold red]")
        raise typer.Exit(code=1)
    _console.print(
        Panel(
            f"[bold]File:[/bold] {p.target_file}\n[bold]Metric:[/bold] {p.target_metric.value}\n"
            f"[bold]Status:[/bold] {p.status.value}\n[bold]Rejection:[/bold] {p.rejection_reason or 'None'}",
            title=f"Proposal {p.proposal_id}",
        )
    )
    if p.diff_content:
        _console.print(p.diff_content)


@evolve_app.command("approve")
def evolve_approve_cmd(
    proposal_id: str = typer.Argument(..., help="Proposal ID to ratify and apply"),
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Repository root"),
) -> None:
    """Explicitly ratify and apply a verified PENDING_APPROVAL evolution proposal."""
    from unigov.evolution import SandboxEvolutionEngine

    ok, msg = SandboxEvolutionEngine(repo.resolve()).approve_and_apply(proposal_id)
    if ok:
        _console.print(f"[bold green]✓ {msg}[/bold green]")
    else:
        _console.print(f"[bold red]✗ {msg}[/bold red]")
        raise typer.Exit(code=1)


@evolve_app.command("rollback")
def evolve_rollback_cmd(
    proposal_id: str = typer.Argument(..., help="Applied proposal ID to revert"),
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Repository root"),
) -> None:
    """Revert an applied evolution proposal to its exact pre-evolution SHA-256."""
    from unigov.evolution import SandboxEvolutionEngine

    ok, msg = SandboxEvolutionEngine(repo.resolve()).rollback(proposal_id)
    if ok:
        _console.print(f"[bold green]✓ {msg}[/bold green]")
    else:
        _console.print(f"[bold red]✗ {msg}[/bold red]")
        raise typer.Exit(code=1)


@evolve_app.command("docs")
def evolve_docs_cmd(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Repository root to audit"),
    strict: bool = typer.Option(False, "--strict", help="Exit non-zero if any README or relative link is missing/broken"),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON docs audit report"),
) -> None:
    """Audit hierarchical README coverage and relative link integrity across pillars and sub-modules."""
    from uniforge.docs_audit import audit_repository_docs

    report = audit_repository_docs(repo)
    if json_out:
        typer.echo(report.model_dump_json(indent=2))
    else:
        status = "[bold green]PASS[/bold green]" if report.ok else "[bold red]FAIL[/bold red]"
        _console.print(
            Panel(
                f"[bold]Status:[/bold] {status}\n"
                f"[bold]Required Directories:[/bold] {report.checked_directories} | "
                f"[bold]READMEs Present:[/bold] {report.checked_readmes}\n"
                f"[bold]Missing READMEs:[/bold] {len(report.missing_readmes)} | "
                f"[bold]Broken Links:[/bold] {len(report.broken_links)}",
                title="UniForge Hierarchical README Audit",
                border_style="green" if report.ok else "red",
            )
        )
        if report.missing_readmes:
            _console.print("[bold yellow]Missing README.md directories:[/bold yellow]")
            for rel in report.missing_readmes:
                _console.print(f"  - {rel}")
        if report.broken_links:
            _console.print("[bold red]Broken relative Markdown links:[/bold red]")
            for item in report.broken_links:
                _console.print(f"  - {item.readme_path} -> {item.target}")

    if strict and not report.ok:
        raise typer.Exit(code=1)
