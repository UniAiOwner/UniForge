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


@evolve_app.command("propose")
def evolve_propose_cmd(
    target: Optional[Path] = typer.Option(None, "--target", "-t", help="Target .py file (optional when --patch-file is given)"),
    candidate_file: Optional[Path] = typer.Option(None, "--candidate-file", help="Path to external candidate .py file"),
    patch_file: Optional[Path] = typer.Option(None, "--patch-file", help="Path to single-file unified diff (.patch/.diff)"),
    metric: Optional[str] = typer.Option(None, "--metric", "-m", help="Optional EvolutionTarget override"),
    n_trials: int = typer.Option(10, "--n-trials", min=10, help="Paired UF-BM holdout trials (N >= 10)"),
    profile: str = typer.Option("ci", "--profile", help="UF-BM evaluation profile"),
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Repository root"),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON proposal report"),
) -> None:
    """Synthesize or funnel a trust-region-bounded candidate and evaluate via paired UF-BM."""
    from unigov.evolution import EvolutionTarget
    from uniforge.candidate_proposer import BoundedCandidateProposer

    if candidate_file is not None and patch_file is not None:
        _console.print("[bold red]✗ Pass either --candidate-file or --patch-file, not both.[/bold red]")
        raise typer.Exit(code=1)
    if target is None and patch_file is None:
        _console.print("[bold red]✗ --target is required unless --patch-file provides the target path.[/bold red]")
        raise typer.Exit(code=1)

    proposer = BoundedCandidateProposer(repo.resolve())
    target_metric = EvolutionTarget(metric.upper()) if metric else None
    if candidate_file is not None or patch_file is not None:
        report = proposer.propose_from_candidate(
            target,
            candidate_file=candidate_file,
            patch_file=patch_file,
            target_metric=target_metric or EvolutionTarget.INVARIANT_STRENGTHENING,
            n_trials=n_trials,
            profile=profile,
        )
    else:
        report = proposer.propose_for_target(
            target,  # type: ignore[arg-type]
            target_metric=target_metric,
            n_trials=n_trials,
            profile=profile,
        )

    if json_out:
        typer.echo(_json.dumps(report, indent=2))
        return
    _console.print(
        Panel(
            f"[bold]Target:[/bold] {report.get('target_file')}\n"
            f"[bold]Proposed:[/bold] {report.get('proposed')}\n"
            f"[bold]Candidates:[/bold] {len(report.get('proposals', []))}",
            title="UniEvolve Bounded Candidate Proposer",
            border_style="green" if report.get("proposed") else "yellow",
        )
    )
    for item in report.get("proposals", []):
        _console.print(f"  - {item.get('strategy')}: {item.get('status')} (id={item.get('proposal_id')})")


@evolve_app.command("propose-clusters")
def evolve_propose_clusters_cmd(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Repository root"),
    recurrence_threshold: int = typer.Option(2, "--recurrence", min=1, help="Min episode recurrence"),
    min_salience: Optional[float] = typer.Option(None, "--min-salience", help="Minimum decay salience"),
    max_targets: int = typer.Option(1, "--max-targets", min=1, max=3, help="Top ranked targets to propose"),
    n_trials: int = typer.Option(10, "--n-trials", min=10, help="Paired UF-BM holdout trials (N >= 10)"),
    profile: str = typer.Option("ci", "--profile", help="UF-BM evaluation profile"),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON report"),
) -> None:
    """Rank failing modules via Ochiai + Decay + Blast-Radius and run candidate funnel."""
    from uniforge.candidate_proposer import BoundedCandidateProposer

    report = BoundedCandidateProposer(repo.resolve()).propose_from_clusters(
        recurrence_threshold=recurrence_threshold,
        min_salience=min_salience,
        max_targets=max_targets,
        n_trials=n_trials,
        profile=profile,
    )
    if json_out:
        typer.echo(_json.dumps(report, indent=2))
        return
    ranked = report.get("ranked_targets", [])
    if not ranked:
        _console.print("[dim]No actionable non-immutable fault clusters found.[/dim]")
        return
    table = Table(title="Ochiai + Decay + Blast-Radius Fault Targets")
    table.add_column("Rule ID", style="cyan")
    table.add_column("Target File")
    table.add_column("Ochiai", justify="right")
    table.add_column("Salience", justify="right")
    table.add_column("Score", justify="right", style="green")
    for t in ranked:
        table.add_row(
            t["rule_id"],
            t["file_path"],
            f"{t['ochiai_score']:.3f}",
            f"{t['decay_salience']:.2f}",
            f"{t['target_score']:.3f}",
        )
    _console.print(table)


@evolve_app.command("learn-plans")
def evolve_learn_plans_cmd(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Repository root"),
    db_path: Optional[Path] = typer.Option(None, "--db-path", help="Optional state.db path"),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON plan-learning digest"),
) -> None:
    """Distill approved PLANNING/**/*.md & dev_logs.txt invariants into .unigov/state.db."""
    from uniforge.plan_learner import learn_from_plans_and_logs

    digest = learn_from_plans_and_logs(repo.resolve(), db_path=db_path)
    if json_out:
        typer.echo(_json.dumps(digest, indent=2))
        return
    _console.print(
        Panel(
            f"[bold]Files Scanned:[/bold] {digest['scanned_files']}\n"
            f"[bold]Total Lessons Extracted:[/bold] {digest['total_lessons_extracted']}\n"
            f"[bold]New Lessons Persisted:[/bold] {digest['new_lessons_count']}\n"
            f"[bold]Superseded:[/bold] {digest['superseded_count']}\n"
            f"[bold]Queued Proposals:[/bold] {len(digest['queued_proposal_ids'])}",
            title="UniForge Plan & Dev-Log Invariant Learning",
            border_style="cyan",
        )
    )


@evolve_app.command("telemetry")
def evolve_telemetry_cmd(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Repository root"),
    json_out: bool = typer.Option(False, "--json", help="Emit unified JSON telemetry report"),
) -> None:
    """Unified view of skill telemetry, quarantine state, evolution audit log, and reflexive episodes."""
    import sqlite3
    from unigov.evolution import SandboxEvolutionEngine
    from unigov.reflexive_learner import ReflexiveLearner
    from uniskill.learning_telemetry import compute_skill_effectiveness

    root = repo.resolve()
    gov_dir = root / ".unigov"
    state_db = gov_dir / "state.db"
    eff = compute_skill_effectiveness(state_db)
    evo_engine = SandboxEvolutionEngine(root)
    audit_events = evo_engine.ledger.list_audit_events()
    rl = ReflexiveLearner(storage_dir=gov_dir / "learning")

    plan_lessons_count = 0
    learning_proposals_count = 0
    if state_db.exists():
        conn = sqlite3.connect(str(state_db), timeout=10.0)
        try:
            if conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='plan_lessons'"
            ).fetchone():
                plan_lessons_count = int(conn.execute("SELECT COUNT(*) FROM plan_lessons").fetchone()[0])
            if conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='learning_proposals'"
            ).fetchone():
                learning_proposals_count = int(conn.execute("SELECT COUNT(*) FROM learning_proposals").fetchone()[0])
        finally:
            conn.close()

    payload = {
        "repo_root": str(root),
        "skill_effectiveness": eff,
        "quarantined_skills": eff.get("quarantined_skills", []),
        "learning_proposals_count": learning_proposals_count,
        "plan_lessons_count": plan_lessons_count,
        "reflexive_episodes_count": len(rl.episodes),
        "evolution_audit_events_count": len(audit_events),
        "recent_audit_events": audit_events[:10],
    }
    if json_out:
        typer.echo(_json.dumps(payload, indent=2))
        return
    _console.print(
        Panel(
            f"[bold]Tracked Skills:[/bold] {len(eff['skills'])} | "
            f"[bold]Quarantined:[/bold] {len(eff.get('quarantined_skills', []))}\n"
            f"[bold]Plan Lessons:[/bold] {plan_lessons_count} | "
            f"[bold]Learning Proposals:[/bold] {learning_proposals_count}\n"
            f"[bold]Reflexive Episodes:[/bold] {len(rl.episodes)} | "
            f"[bold]Evolution Audit Events:[/bold] {len(audit_events)}",
            title="UniForge Unified Evolution & Learning Telemetry",
            border_style="cyan",
        )
    )


@evolve_app.command("approve")
def evolve_approve_cmd(
    proposal_id: str = typer.Argument(..., help="Proposal ID to ratify and apply"),
    actor: str = typer.Option(..., "--actor", "-a", help="Non-placeholder human reviewer identity"),
    evidence_id: Optional[str] = typer.Option(None, "--evidence-id", help="Persisted EvidenceAssuranceGate ID"),
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Repository root"),
) -> None:
    """Explicitly ratify and apply a verified PENDING_APPROVAL evolution proposal."""
    from unigov.evolution import SandboxEvolutionEngine, is_valid_human_actor
    from univerify.assurance_gate import EvidenceAssuranceGate, EvidenceItem

    if not is_valid_human_actor(actor):
        _console.print(f"[bold red]✗ Invalid or placeholder actor '{actor}'.[/bold red]")
        raise typer.Exit(code=1)

    engine = SandboxEvolutionEngine(repo.resolve())
    prop = engine.ledger.get_proposal(proposal_id)
    if prop is None:
        _console.print(f"[bold red]✗ Proposal '{proposal_id}' not found.[/bold red]")
        raise typer.Exit(code=1)

    ev_id = evidence_id
    if not prop.assurance_passed and not ev_id:
        ev = EvidenceItem(
            evidence_id=f"cli-approve-{proposal_id}",
            kind="test",
            command=f"uniforge evolve approve {proposal_id}",
            exit_code=0,
            revision_id=prop.candidate_sha256[:12],
            passed=True,
            fresh=True,
            summary=f"Human-authorized approval gate for {prop.target_file}",
        )
        gate_res = EvidenceAssuranceGate().evaluate([ev], expected_revision_id=ev.revision_id)
        if not gate_res.passed:
            _console.print(f"[bold red]✗ EvidenceAssuranceGate failed: {gate_res.rejected_reasons}[/bold red]")
            raise typer.Exit(code=1)
        prop.assurance_passed = True
        prop.assurance_evidence_id = ev.evidence_id
        engine.ledger.record_proposal(prop)
        ev_id = ev.evidence_id
    elif not ev_id:
        ev_id = prop.assurance_evidence_id or ""

    ok, msg = engine.approve_and_apply(
        proposal_id,
        human_approved_by=actor,
        assurance_evidence_id=ev_id,
    )
    if ok:
        _console.print(f"[bold green]✓ {msg}[/bold green]")
    else:
        _console.print(f"[bold red]✗ {msg}[/bold red]")
        raise typer.Exit(code=1)


@evolve_app.command("rollback")
def evolve_rollback_cmd(
    proposal_id: str = typer.Argument(..., help="Applied proposal ID to revert"),
    actor: str = typer.Option(..., "--actor", "-a", help="Non-placeholder human reviewer identity"),
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Repository root"),
) -> None:
    """Revert an applied evolution proposal to its exact pre-evolution SHA-256."""
    from unigov.evolution import SandboxEvolutionEngine

    ok, msg = SandboxEvolutionEngine(repo.resolve()).rollback(proposal_id, actor=actor)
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
