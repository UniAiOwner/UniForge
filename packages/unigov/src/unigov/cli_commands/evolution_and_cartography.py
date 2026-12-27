from __future__ import annotations

import logging
import os
import sys
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from ..db import resolve_gov_dir
from ..drift import run_drift_check

logger = logging.getLogger(__name__)

sub = typer.Typer()
console = Console()


@sub.command("evolution-list")
def evolution_list_cmd(
    status: Optional[str] = typer.Option(None, "--status", "-s", help="Filter by status (PROPOSED, PENDING_APPROVAL, APPLIED, REJECTED, ROLLED_BACK)"),
):
    """List all UniEvolve self-improvement proposals and their status."""
    from ..evolution import SandboxEvolutionEngine, EvolutionStatus
    gov_dir = resolve_gov_dir()
    repo_root = gov_dir.parent if gov_dir else Path(".").resolve()
    engine = SandboxEvolutionEngine(repo_root)

    status_filter = EvolutionStatus(status.upper()) if status else None
    proposals = engine.ledger.list_proposals(status=status_filter)

    if not proposals:
        console.print("[dim]No evolution proposals found in ledger.[/dim]")
        return

    table = Table(title="⬢ UniEvolve: Self-Improvement & Anti-Rogue Proposals")
    table.add_column("Proposal ID", style="bold cyan", width=16)
    table.add_column("Status", style="bold", width=18)
    table.add_column("Target Metric", style="yellow", width=16)
    table.add_column("Target File", style="white")
    table.add_column("Created At", style="dim", width=22)

    for p in proposals:
        color = "green" if p.status == EvolutionStatus.APPLIED else ("yellow" if p.status == EvolutionStatus.PENDING_APPROVAL else ("red" if p.status == EvolutionStatus.REJECTED else "white"))
        table.add_row(
            p.proposal_id,
            f"[{color}]{p.status.value}[/{color}]",
            p.target_metric.value,
            p.target_file,
            p.created_at[:19],
        )

    console.print(table)


@sub.command("evolution-show")
def evolution_show_cmd(
    proposal_id: str = typer.Argument(..., help="Proposal ID to inspect"),
):
    """Inspect full diff, benchmarks, and safety checks for an evolution proposal."""
    from ..evolution import SandboxEvolutionEngine
    gov_dir = resolve_gov_dir()
    repo_root = gov_dir.parent if gov_dir else Path(".").resolve()
    engine = SandboxEvolutionEngine(repo_root)

    p = engine.ledger.get_proposal(proposal_id)
    if not p:
        console.print(f"[bold red]Proposal '{proposal_id}' not found.[/bold red]")
        sys.exit(1)

    console.print(Panel(
        f"[bold]Target File:[/bold] {p.target_file}\n"
        f"[bold]Target Metric:[/bold] {p.target_metric.value}\n"
        f"[bold]Status:[/bold] {p.status.value}\n"
        f"[bold]Original SHA:[/bold] {p.original_sha256[:12]}\n"
        f"[bold]Candidate SHA:[/bold] {p.candidate_sha256[:12]}\n"
        f"[bold]Rejection Reason:[/bold] {p.rejection_reason or 'None (Passed All Gates)'}",
        title=f"Evolution Proposal Details: {p.proposal_id}",
        border_style="cyan"
    ))

    if p.diff_content:
        console.print("\n[bold cyan]Unified Diff:[/bold cyan]")
        console.print(p.diff_content)


@sub.command("evolution-approve")
def evolution_approve_cmd(
    proposal_id: str = typer.Argument(..., help="Proposal ID to approve and apply to live codebase"),
    actor: str = typer.Option(..., "--actor", "-a", help="Non-placeholder human reviewer identity"),
    evidence_id: Optional[str] = typer.Option(None, "--evidence-id", help="Persisted assurance evidence ID"),
):
    """Phase 2 Explicit Ratification: Apply a verified PENDING_APPROVAL proposal to live code."""
    from ..evolution import SandboxEvolutionEngine, is_valid_human_actor

    if not is_valid_human_actor(actor):
        console.print(f"[bold red]✗ Invalid or placeholder actor '{actor}'.[/bold red]")
        sys.exit(1)

    gov_dir = resolve_gov_dir()
    repo_root = gov_dir.parent if gov_dir else Path(".").resolve()
    engine = SandboxEvolutionEngine(repo_root)
    prop = engine.ledger.get_proposal(proposal_id)
    ev_id = evidence_id or (prop.assurance_evidence_id if prop else None) or ""

    success, msg = engine.approve_and_apply(
        proposal_id,
        human_approved_by=actor,
        assurance_evidence_id=ev_id,
    )
    if success:
        console.print(f"[bold green]✔ {msg}[/bold green]")
    else:
        console.print(f"[bold red]✗ Failed to approve: {msg}[/bold red]")
        sys.exit(1)


@sub.command("evolution-rollback")
def evolution_rollback_cmd(
    proposal_id: str = typer.Argument(..., help="Proposal ID to rollback to original SHA-256 state"),
    actor: str = typer.Option(..., "--actor", "-a", help="Non-placeholder human reviewer identity"),
):
    """1-Click Sovereign Rollback: Revert an applied evolution proposal cleanly."""
    from ..evolution import SandboxEvolutionEngine
    gov_dir = resolve_gov_dir()
    repo_root = gov_dir.parent if gov_dir else Path(".").resolve()
    engine = SandboxEvolutionEngine(repo_root)

    success, msg = engine.rollback(proposal_id, actor=actor)
    if success:
        console.print(f"[bold green]✔ {msg}[/bold green]")
    else:
        console.print(f"[bold red]✗ Failed to rollback: {msg}[/bold red]")
        sys.exit(1)


@sub.command("cartography")
def cartography_cmd(
    target_path: Optional[str] = typer.Argument(".", help="Directory or project path to map"),
):
    """UniGov 2.0 Organ 1: Detect project tech stack and map Clean Architecture layers."""
    from ..cartography import ArchitectureCartographer
    path = Path(target_path).resolve()
    console.print(f"[bold cyan]Mapping codebase architecture & layers for:[/bold cyan] {path}...\n")
    cartographer = ArchitectureCartographer(path)
    arch_map = cartographer.scan()

    console.print(f"[bold]Primary Stack:[/bold] [yellow]{arch_map.primary_stack.value}[/yellow]")
    if arch_map.secondary_stacks:
        sec_str = ", ".join([s.value for s in arch_map.secondary_stacks])
        console.print(f"[bold]Secondary Stacks:[/bold] {sec_str}")
    console.print(f"[bold]Total Files Scanned:[/bold] {arch_map.total_files_scanned}\n")

    table = Table(title="Clean Architecture Layer Distribution")
    table.add_column("Layer", style="bold cyan")
    table.add_column("File Count", style="white")

    for layer, count in arch_map.layer_counts.items():
        table.add_row(layer, str(count))
    console.print(table)

    if arch_map.layer_violations:
        console.print("\n[bold red]Layer Boundary Violations Detected:[/bold red]")
        for v in arch_map.layer_violations:
            console.print(f"  [red]✗ {v}[/red]")
    else:
        console.print("\n[bold green]✔ Zero Clean Architecture layer boundary leaks detected.[/bold green]")


@sub.command("screen-intel")
def screen_intel_cmd(
    target_path: Optional[str] = typer.Argument(".", help="Directory or project path to scan for screens"),
):
    """UniGov 2.0 Organ 2: Spatial UI Wireframe & Touch Bounds Layout Scanner."""
    from ..screen_intel import ScreenIntelligenceScanner
    path = Path(target_path).resolve()
    console.print(f"[bold cyan]Scanning UI screen wireframes & layout bounds in:[/bold cyan] {path}...\n")
    scanner = ScreenIntelligenceScanner(path)
    screens = scanner.scan_all_screens()

    if not screens:
        console.print("[dim]No Compose/TSX screens found in target directory.[/dim]")
        return

    table = Table(title=f"Discovered UI Screens ({len(screens)})")
    table.add_column("Screen Name", style="bold cyan")
    table.add_column("Scaffold", style="white")
    table.add_column("Top/Bottom Bars", style="white")
    table.add_column("Scrollable", style="white")
    table.add_column("Touch Violations", style="bold")

    for s in screens:
        bars = f"{'Top' if s.has_top_bar else ''}{'/' if s.has_top_bar and s.has_bottom_bar else ''}{'Bottom' if s.has_bottom_bar else ''}" or "None"
        v_str = f"[red]{len(s.touch_target_violations)} VIOLATIONS[/red]" if s.touch_target_violations else "[green]0 (Clean 48dp)[/green]"
        table.add_row(
            s.screen_name,
            "[green]Yes[/green]" if s.has_scaffold else "[dim]No[/dim]",
            bars,
            "[green]Yes[/green]" if s.has_scroll_container else "[dim]No[/dim]",
            v_str,
        )
    console.print(table)

    all_viols = [v for s in screens for v in s.touch_target_violations]
    if all_viols:
        console.print("\n[bold red]Touch Target Violations (Sub-48dp):[/bold red]")
        for v in all_viols:
            console.print(f"  [red]✗ {v}[/red]")


@sub.command("vision-eval")
def vision_eval_cmd(
    target_path: Optional[str] = typer.Argument(".", help="Directory or project path to audit against Founder Vision"),
):
    """UniGov 2.0 Organ 3: Audit codebase against Founder Vision & Showroom Ground Realities."""
    from ..vision_anchor import VisionAnchorAuditor
    path = Path(target_path).resolve()
    console.print(f"[bold cyan]Auditing against Founder Vision & Showroom Invariants:[/bold cyan] {path}...\n")
    auditor = VisionAnchorAuditor(path)
    report = auditor.audit_project()

    console.print(f"[bold]Total Files Audited:[/bold] {report.total_files_audited}")
    console.print(f"[bold]Critical Blockers:[/bold] [red]{report.critical_count}[/red]")
    console.print(f"[bold]High Warnings:[/bold] [yellow]{report.high_count}[/yellow]\n")

    if report.violations:
        table = Table(title="Founder Vision & Invariant Violations")
        table.add_column("Rule ID", style="bold red", width=18)
        table.add_column("Severity", style="bold", width=18)
        table.add_column("File:Line", style="white")
        table.add_column("Remediation", style="yellow")

        for v in report.violations:
            table.add_row(
                v.rule_id,
                f"[red]{v.severity.value}[/red]",
                f"{v.file_path}:{v.line_number}",
                v.remediation,
            )
        console.print(table)
    else:
        console.print("[bold green]✔ Codebase 100% compliant with Founder Vision, Integer Paise, and Zero-Shortcut laws.[/bold green]")


@sub.command("auto-deliberate")
def auto_deliberate_cmd(
    target_file: str = typer.Argument(..., help="File being modified"),
    diff_file: Optional[str] = typer.Option(None, "--diff", "-d", help="Path to diff file"),
    affected_files: int = typer.Option(1, "--affected", "-a", help="Number of affected downstream files"),
):
    """UniGov 2.0 Organ 4: Context-Aware Autonomous Red Team & Devil's Advocate Trigger."""
    from ..auto_deliberation import AutoDeliberationOrchestrator
    diff_text = Path(diff_file).read_text(encoding="utf-8") if diff_file and Path(diff_file).exists() else ""
    orchestrator = AutoDeliberationOrchestrator()
    decision = orchestrator.evaluate_change_risk(
        file_path=target_file,
        diff_text=diff_text,
        affected_file_count=affected_files,
    )

    console.print(Panel(
        f"[bold]File Path:[/bold] {decision.file_path}\n"
        f"[bold]Risk Score:[/bold] {decision.risk_score}/100 ([yellow]{decision.risk_level.value}[/yellow])\n"
        f"[bold]Detected Categories:[/bold] {', '.join([c.value for c in decision.detected_categories])}\n"
        f"[bold]Auto-Triggered Councils:[/bold] {', '.join(decision.auto_triggered_councils) or 'None (Low Risk)'}\n"
        f"[bold]Ratification Verdict:[/bold] {'[green]RATIFIED[/green]' if decision.ratified else '[red]BLOCKED BY CRITIQUE[/red]'}\n\n"
        f"{decision.summary}",
        title="⬢ Autonomous Deliberation & Red Team Evaluation",
        border_style="cyan"
    ))

    if decision.adversarial_critiques:
        console.print("\n[bold red]Adversarial Critiques from Auto-Triggered Councils:[/bold red]")
        for c in decision.adversarial_critiques:
            console.print(f"  [red]✗ [{c.council_name}] {c.attack_vector}[/red]")
            console.print(f"    [dim]Scenario:[/dim] {c.failure_scenario}")
            console.print(f"    [yellow]Countermeasure:[/yellow] {c.countermeasure}\n")


@sub.command("learn-reflex")
def learn_reflex_cmd():
    """UniGov 2.0 Organ 5: Inspect episodic failure clusters & synthesize candidate invariant rules."""
    from ..reflexive_learner import ReflexiveLearner
    learner = ReflexiveLearner()
    rules = learner.cluster_and_synthesize_rules(recurrence_threshold=2)

    if not rules:
        console.print("[dim]No recurring failure clusters requiring rule synthesis at this time.[/dim]")
        return

    table = Table(title="⬢ Reflexive Learning: Candidate Invariant Rules")
    table.add_column("Rule ID", style="bold cyan", width=18)
    table.add_column("Category", style="yellow", width=22)
    table.add_column("Frequency", style="white", width=10)
    table.add_column("Status", style="bold green", width=18)
    table.add_column("Remediation Hint", style="dim")

    for r in rules:
        table.add_row(
            r.rule_id,
            r.target_category.value,
            str(r.frequency_count),
            r.status,
            r.remediation_hint,
        )
    console.print(table)


@sub.command("drift")
def drift_cmd(
    target_path: Optional[str] = typer.Argument(".", help="Target project root directory"),
    staged: bool = typer.Option(True, "--staged/--unstaged", help="Check staged git diff (default) or unstaged changes."),
    skip_llm: bool = typer.Option(False, "--skip-llm", help="Skip LLM-based semantic drift check."),
    model: Optional[str] = typer.Option(None, "--model", help="Override LLM model for drift check."),
    provider: Optional[str] = typer.Option(None, "--provider", help="Override LLM provider for drift check."),
):
    """Run semantic & constraint drift check against locked project vision."""
    prev_cwd = Path.cwd()
    target = Path(target_path or ".").resolve()
    try:
        if target != prev_cwd:
            os.chdir(target)
        run_drift_check(staged=staged, skip_llm=skip_llm, model=model, provider=provider)
    finally:
        if Path.cwd() != prev_cwd:
            os.chdir(prev_cwd)


@sub.command("errors")
def errors_cmd(
    status: Optional[str] = typer.Option(None, "--status", help="Filter by status: OPEN, FIXED, REGRESSION."),
    sync: bool = typer.Option(False, "--sync", help="Sync queued local errors to Firebase Firestore when configured."),
    resolve: Optional[str] = typer.Option(None, "--resolve", help="Mark an error fingerprint as FIXED."),
):
    """View local captured errors, mark resolved bugs, or sync queued events to Firebase."""
    from ..error_telemetry import list_errors, mark_error_status, sync_errors_to_firebase

    if resolve:
        ok = mark_error_status(resolve, "FIXED")
        console.print(f"[green]Marked {resolve} as FIXED.[/green]" if ok else f"[yellow]Fingerprint not found: {resolve}[/yellow]")
        return

    if sync:
        res = sync_errors_to_firebase()
        console.print(f"[cyan]Firebase Sync:[/cyan] {res}")

    events = list_errors(status_filter=status)
    if not events:
        console.print("[green]No captured error events found.[/green]")
        return

    table = Table(title="UniGov Error Telemetry", show_lines=True)
    table.add_column("Fingerprint", style="cyan")
    table.add_column("Status", style="bold")
    table.add_column("Count", justify="right")
    table.add_column("Type")
    table.add_column("Message")
    for ev in events:
        table.add_row(ev["fingerprint"], ev["status"], str(ev["occurrence_count"]), ev["error_type"], ev["message"][:80])
    console.print(table)


@sub.command("bug-bundle")
def bug_bundle_cmd(
    out: Optional[Path] = typer.Option(None, "--out", help="Output .zip path for shareable redacted bug bundle."),
):
    """Export a shareable, PII-redacted diagnostic .zip bundle from captured errors."""
    from ..error_telemetry import export_bug_bundle

    bundle = export_bug_bundle(out_path=out)
    console.print(f"[bold green]Bug Bundle Exported:[/bold green] {bundle}")



def register(app: typer.Typer, _console: Console | None = None) -> None:
    app.registered_commands.extend(sub.registered_commands)
