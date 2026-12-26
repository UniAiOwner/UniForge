"""Standalone Typer CLI for UniTIE (`unitie past|present|future|recommend`)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel

from unitie.current_state import build_current_system_model
from unitie.direction import recommend_direction
from unitie.evolution import analyze_evolution_signals
from unitie.forecasting import forecast_metric_with_baseline
from unitie.history import ingest_git_history
from unitie.ledger import TemporalEvidenceLedger
from unitie.simulation import simulate_scenario
from unitie.contracts import ScenarioSpec

app = typer.Typer(help="UniTIE — Temporal Intelligence & Software Evolution CLI.")
_console = Console()


def _scope_name(repo: Path, scope: Optional[str]) -> str:
    return scope or repo.resolve().name


@app.command("past")
def past_cmd(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Repository root"),
    scope: Optional[str] = typer.Option(None, "--scope", "-s", help="Project scope"),
    max_commits: int = typer.Option(50, "--max-commits", "-n", help="Max commits to ingest"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON output"),
) -> None:
    """Ingest Git history incrementally and reconstruct the temporal snapshot."""
    root = repo.resolve()
    proj = _scope_name(root, scope)
    ledger = TemporalEvidenceLedger(root / ".uniforge" / "unitie.db")
    rep = ingest_git_history(root, ledger, project_scope=proj, max_commits=max_commits)
    snap = ledger.reconstruct_snapshot(proj)
    payload = {"ingest": rep.model_dump(mode="json"), "snapshot": snap.model_dump(mode="json")}
    if json_out:
        typer.echo(json.dumps(payload, indent=2))
        return
    _console.print(
        Panel(
            f"[bold]Scope:[/bold] {proj} | [bold]Commits Ingested:[/bold] {rep.commits_ingested}\n"
            f"[bold]Commit SHA:[/bold] {snap.commit_sha or 'none'} | [bold]Shallow:[/bold] {snap.partial_history}\n"
            f"[bold]Tracked Artifacts:[/bold] {len(snap.artifacts)} | [bold]Coverage:[/bold] {snap.coverage_ratio:.0%}",
            title="UniTIE — What Was It? (Past Reconstruction)",
            border_style="cyan",
        )
    )


@app.command("present")
def present_cmd(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Repository root"),
    scope: Optional[str] = typer.Option(None, "--scope", "-s", help="Project scope"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON output"),
) -> None:
    """Inspect current cross-domain model and documented-vs-actual drift."""
    root = repo.resolve()
    proj = _scope_name(root, scope)
    ledger = TemporalEvidenceLedger(root / ".uniforge" / "unitie.db")
    model = build_current_system_model(root, project_scope=proj, ledger=ledger)
    if json_out:
        typer.echo(model.model_dump_json(indent=2))
        return
    _console.print(
        Panel(
            f"[bold]Scope:[/bold] {proj} | [bold]Artifacts:[/bold] {len(model.artifacts)}\n"
            f"[bold]Coverage:[/bold] {model.domain_coverage}\n"
            f"[bold]Drift Findings:[/bold] {len(model.drift_findings)}",
            title="UniTIE — What Is It? (Current System Model)",
            border_style="green" if not model.drift_findings else "yellow",
        )
    )


@app.command("future")
def future_cmd(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Repository root"),
    scope: Optional[str] = typer.Option(None, "--scope", "-s", help="Project scope"),
    horizon_days: int = typer.Option(14, "--horizon", help="Forecast horizon in days"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON output"),
) -> None:
    """Project short-horizon evolution signals with persistence baseline & 80% band."""
    root = repo.resolve()
    proj = _scope_name(root, scope)
    ledger = TemporalEvidenceLedger(root / ".uniforge" / "unitie.db")
    ingest_git_history(root, ledger, project_scope=proj, max_commits=50)
    signals = analyze_evolution_signals(ledger, project_scope=proj)
    series = [s.magnitude for s in signals] or [1.0]
    fc = forecast_metric_with_baseline(series, project_scope=proj, target_metric="evolution_churn", horizon_days=horizon_days)
    payload = {"signals": [s.model_dump(mode="json") for s in signals], "forecast": fc.model_dump(mode="json")}
    if json_out:
        typer.echo(json.dumps(payload, indent=2))
        return
    _console.print(
        Panel(
            f"[bold]Forecast ({horizon_days}d):[/bold] {fc.predicted_value} "
            f"(80% band: {fc.uncertainty_interval[0]}..{fc.uncertainty_interval[1]})\n"
            f"[bold]Baseline ({fc.baseline_name}):[/bold] {fc.baseline_value} | [bold]Confidence:[/bold] {fc.confidence:.0%}",
            title="UniTIE — What Could It Become? (Calibrated Projection)",
            border_style="magenta",
        )
    )


@app.command("recommend")
def recommend_cmd(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Repository root"),
    scope: Optional[str] = typer.Option(None, "--scope", "-s", help="Project scope"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON output"),
) -> None:
    """Synthesize evidence-linked engineering direction (requires human/UniGov approval)."""
    root = repo.resolve()
    proj = _scope_name(root, scope)
    ledger = TemporalEvidenceLedger(root / ".uniforge" / "unitie.db")
    current = build_current_system_model(root, project_scope=proj, ledger=ledger)
    targets = [a.artifact_id for a in current.artifacts[:1]] or ["root"]
    sim = simulate_scenario(
        ScenarioSpec(
            scenario_id="incremental-evolution",
            project_scope=proj,
            description="Incremental evolution preserving existing contracts",
            target_artifacts=targets,
            proposed_changes=["preserve contract boundaries"],
            fidelity="static",
        ),
        current_model=current,
        edges=[],
    )
    rec = recommend_direction(
        project_scope=proj,
        current_model=current,
        forecasts=[],
        scenarios={"incremental-evolution": sim},
    )
    if json_out:
        typer.echo(rec.model_dump_json(indent=2))
        return
    _console.print(
        Panel(
            f"[bold]Recommendation:[/bold] {rec.title}\n"
            f"[bold]Requires Human Approval:[/bold] {rec.requires_human_approval}\n"
            f"[bold]Objective Scores:[/bold] {rec.objective_scores}",
            title="UniTIE — What Should It Become? (Engineering Direction)",
            border_style="cyan",
        )
    )
