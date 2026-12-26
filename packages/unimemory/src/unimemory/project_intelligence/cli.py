"""
UPIS Phase 6.4: Operational UPIS CLI (`uniforge upis ...` & `unimemory upis ...`).

Reuses existing Typer + Rich CLI architecture with strict input validation,
explicit human governance identity checks, `--json` support, read-only diagnostics
by default, and zero secret exposure.
"""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.panel import Panel

from unimemory.project_intelligence.cli_common import console, open_project as _open_project
from unimemory.project_intelligence.cli_doctor import run_upis_doctor
from unimemory.project_intelligence.cli_proposals import (
    proposal_app,
    proposal_approve_cmd,
    proposal_defer_cmd,
    proposal_integrate_cmd,
    proposal_list_cmd,
    proposal_reject_cmd,
    proposal_review_cmd,
    proposal_show_cmd,
    proposal_validate_cmd,
)
from unimemory.project_intelligence.registry import ProjectRegistry, validate_project_id

upis_app = typer.Typer(
    name="upis",
    help="UPIS: Governed Project Intelligence, Impact, Simulation, Traceability & Proposal CLI",
    no_args_is_help=True,
)
context_app = typer.Typer(name="context", help="ProjectContext retrieval commands", no_args_is_help=True)
upis_app.add_typer(context_app, name="context")
upis_app.add_typer(proposal_app, name="proposal")


@upis_app.command("register")
def register_cmd(
    project_id: str = typer.Argument(..., help="Canonical project identifier"),
    project_root: Path = typer.Argument(..., help="Project directory root"),
    name: str | None = typer.Option(None, "--name", "-n", help="Human-readable project name"),
    storage: Path = typer.Option(Path(".uniforge"), "--storage", "-s", help="UPIS storage directory"),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON"),
) -> None:
    """Register a project and bootstrap its isolated intelligence database."""
    pid = validate_project_id(project_id)
    reg = ProjectRegistry(storage_root=storage)
    res = reg.register_project(pid, project_root, project_name=name)
    if json_out:
        typer.echo(json.dumps(res, indent=2))
    else:
        console.print(f"[green]✔ Registered project '{pid}':[/green] {res['intelligence_db_path']}")


@upis_app.command("impact")
def impact_cmd(
    project_id: str = typer.Argument(..., help="Project ID"),
    input_type: str = typer.Argument(..., help="entity|requirement|proposal_id|plan_text|document|interface_change"),
    input_reference: str = typer.Argument(..., help="Entity/requirement/proposal ID or file reference"),
    raw_text: str | None = typer.Option(None, "--raw-text", help="Optional plan/document content"),
    max_depth: int = typer.Option(4, "--max-depth", min=1, max=12, help="Max graph traversal hops"),
    storage: Path = typer.Option(Path(".uniforge"), "--storage", "-s", help="UPIS storage directory"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON output"),
) -> None:
    """Analyze bounded deterministic change impact across 10 canonical UPIS dimensions."""
    pid, _, eng = _open_project(project_id, storage)
    try:
        report = eng.analyze_change_impact(
            project_scope=pid,
            input_type=input_type,
            input_reference=input_reference,
            raw_content=raw_text,
            max_depth=max_depth,
        )
        if json_out:
            typer.echo(report.model_dump_json(indent=2))
            return
        console.print(
            Panel(
                f"Severity: [bold]{report.severity}[/bold] | Completeness: {report.analysis_completeness}\n"
                f"Direct: {len(report.direct_impacts)} | Indirect: {len(report.indirect_impacts)} | Paths: {len(report.dependency_paths)}\n"
                f"Missing Relationships: {len(report.missing_relationships)} | Reasons: {', '.join(report.severity_reasons)}",
                title=f"UPIS Change Impact ({pid}: {input_reference})",
                border_style="cyan",
            )
        )
        for d in report.impact_dimensions:
            console.print(f"  • {d.dimension}: {d.status} ({d.severity_contribution}) [{d.evidence_count}]")
    finally:
        eng.close()


@upis_app.command("simulate")
def simulate_cmd(
    project_id: str = typer.Argument(..., help="Project ID"),
    simulation_input: str = typer.Argument(..., help="JSON string or path to JSON simulation payload"),
    storage: Path = typer.Option(Path(".uniforge"), "--storage", "-s", help="UPIS storage directory"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON output"),
) -> None:
    """Run non-mutating DRY_RUN architecture compatibility simulation."""
    raw = simulation_input.strip()
    cand_path = Path(raw)
    try:
        if raw.startswith("{"):
            proposed = json.loads(raw)
        elif cand_path.is_file():
            proposed = json.loads(cand_path.read_text(encoding="utf-8"))
        else:
            raise ValueError("simulation_input must be a JSON object string or readable JSON file path.")
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        typer.echo(json.dumps({"error": f"Invalid simulation input: {exc}"}))
        raise typer.Exit(code=2) from exc

    pid, _, eng = _open_project(project_id, storage)
    try:
        sim = eng.simulate_architecture_change(project_scope=pid, proposed_changes=proposed)
        if json_out:
            typer.echo(sim.model_dump_json(indent=2))
            return
        console.print(
            Panel(
                f"Result: [bold]{sim.result_classification}[/bold]\n"
                f"Mode: {sim.simulation_mode} | persistent_mutation={sim.persistent_mutation}\n"
                f"Cycles: {len(sim.detected_cycles)} | Boundary Violations: {len(sim.boundary_violations)} | "
                f"Invariant Violations: {len(sim.invariant_violations)} | Missing Evidence: {len(sim.missing_evidence)}\n"
                f"{sim.explanation}",
                title=f"UPIS Dry-Run Simulation ({pid})",
                border_style="yellow",
            )
        )
    finally:
        eng.close()


@upis_app.command("trace")
def trace_cmd(
    project_id: str = typer.Argument(..., help="Project ID"),
    project_root: Path | None = typer.Option(None, "--project-root", "-r", help="Optional repo root for live hash drift check"),
    state: str | None = typer.Option(None, "--state", help="Filter items by traceability_state"),
    storage: Path = typer.Option(Path(".uniforge"), "--storage", "-s", help="UPIS storage directory"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON output"),
) -> None:
    """Inspect requirement-to-architecture-to-code-to-test-to-verification traceability."""
    pid, _, eng = _open_project(project_id, storage)
    try:
        report = eng.analyze_requirement_traceability(project_scope=pid, project_root=project_root)
        if state:
            norm_s = state.strip().upper()
            filtered = [i for i in report.items if i.traceability_state == norm_s]
            report = report.model_copy(update={"items": filtered})
        if json_out:
            typer.echo(report.model_dump_json(indent=2))
            return
        console.print(
            f"[bold cyan]UPIS Traceability ({pid})[/bold cyan] — Total: {report.total_requirements} | States: {report.state_counts}"
        )
        for it in report.items:
            console.print(
                f"  • {it.requirement_id} [{it.traceability_state}] impl={len(it.implementation_files)} "
                f"tests={len(it.tests)} missing={it.missing_links}"
            )
        if report.orphan_implementations or report.orphan_tests:
            console.print(
                f"Orphans: impl={len(report.orphan_implementations)}, tests={len(report.orphan_tests)}"
            )
    finally:
        eng.close()


@context_app.command("recall")
def context_recall_cmd(
    project_id: str = typer.Argument(..., help="Project ID"),
    query: str = typer.Argument(..., help="Query text"),
    top_k: int = typer.Option(10, "--top-k", "-k", min=1, max=50),
    as_of_valid: str | None = typer.Option(None, "--as-of-valid", help="Bitemporal valid_at ISO filter"),
    as_of_tx: str | None = typer.Option(None, "--as-of-tx", help="Bitemporal tx_at ISO filter"),
    storage: Path = typer.Option(Path(".uniforge"), "--storage", "-s", help="UPIS storage directory"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON output"),
) -> None:
    """Recall project-scoped structured ProjectContext using 7 deterministic layers."""
    pid, _, eng = _open_project(project_id, storage)
    try:
        ctx = eng.recall_project_context(
            project_scope=pid,
            query=query,
            top_k=top_k,
            as_of_valid_at=as_of_valid,
            as_of_tx_at=as_of_tx,
        )
        if json_out:
            typer.echo(ctx.model_dump_json(indent=2))
            return
        console.print(
            f"[bold cyan]ProjectContext ({pid})[/bold cyan] — items={len(ctx.selected_entities)}, conflicts={len(ctx.unresolved_conflicts)}, paths={len(ctx.dependency_paths)}"
        )
        for item in ctx.selected_entities:
            console.print(
                f"  • [{item.entity_type}] {item.canonical_name} (score={item.retrieval_score:.2f} | "
                f"Plan={item.plan_status} Impl={item.implementation_status} Ver={item.verification_status})"
            )
    finally:
        eng.close()


@upis_app.command("doctor")
def doctor_cmd(
    project_id: str = typer.Argument(..., help="Project ID"),
    storage: Path = typer.Option(Path(".uniforge"), "--storage", "-s", help="UPIS storage directory"),
    bus_db: Path | None = typer.Option(None, "--bus-db", help="Optional UniBus SQLite path"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Include key metadata, dead-letter queue details, adapters, and DAG status"),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON diagnostic report"),
) -> None:
    """Strictly read-only UPIS health diagnostics covering DB, UM-PIE, engines, keys, dead-letter, adapters, and Global layer."""
    run_upis_doctor(
        project_id=project_id,
        storage=storage,
        bus_db=bus_db,
        verbose=verbose,
        json_out=json_out,
    )


__all__ = [
    "console",
    "context_app",
    "context_recall_cmd",
    "doctor_cmd",
    "impact_cmd",
    "proposal_app",
    "proposal_approve_cmd",
    "proposal_defer_cmd",
    "proposal_integrate_cmd",
    "proposal_list_cmd",
    "proposal_reject_cmd",
    "proposal_review_cmd",
    "proposal_show_cmd",
    "proposal_validate_cmd",
    "register_cmd",
    "simulate_cmd",
    "trace_cmd",
    "upis_app",
]
