"""
UPIS Phase 6.4: Operational UPIS CLI (`uniforge upis ...` & `unimemory upis ...`).

Reuses existing Typer + Rich CLI architecture with strict input validation,
explicit human governance identity checks, `--json` support, read-only diagnostics
by default, and zero secret exposure.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from unimemory.db import run_integrity_diagnostics
from unimemory.project_intelligence.proposals import (
    ApprovalGovernanceError,
    InvalidProposalTransitionError,
    ProposalIntegrationError,
)
from unimemory.project_intelligence.registry import ProjectRegistry, validate_project_id

upis_app = typer.Typer(
    name="upis",
    help="UPIS: Governed Project Intelligence, Impact, Simulation, Traceability & Proposal CLI",
    no_args_is_help=True,
)
context_app = typer.Typer(name="context", help="ProjectContext retrieval commands", no_args_is_help=True)
proposal_app = typer.Typer(name="proposal", help="Human-governed knowledge proposal workflows", no_args_is_help=True)
upis_app.add_typer(context_app, name="context")
upis_app.add_typer(proposal_app, name="proposal")

console = Console()


def _open_project(project_id: str, storage: Path):
    pid = validate_project_id(project_id)
    reg = ProjectRegistry(storage_root=storage)
    proj = reg.get_project(pid)
    if not proj:
        typer.echo(json.dumps({"error": f"Project '{pid}' is not registered in '{storage}'."}))
        raise typer.Exit(code=2)
    return pid, reg, reg.open_project_engine(pid)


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
        console.print(f"[bold cyan]UPIS Traceability ({pid})[/bold cyan] — Total: {report.total_requirements} | States: {report.state_counts}")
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


@proposal_app.command("list")
def proposal_list_cmd(
    project_id: str = typer.Argument(..., help="Project ID"),
    status: str | None = typer.Option(None, "--status", help="Filter lifecycle_status"),
    storage: Path = typer.Option(Path(".uniforge"), "--storage", "-s", help="UPIS storage directory"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON output"),
) -> None:
    """List knowledge proposals for a project."""
    pid, _, eng = _open_project(project_id, storage)
    try:
        sql = "SELECT proposal_id, proposal_type, lifecycle_status, impact_level, source_path, summary FROM knowledge_proposals WHERE project_scope = ?"
        params: list[Any] = [pid]
        if status:
            sql += " AND lifecycle_status = ?"
            params.append(status.strip().upper())
        sql += " ORDER BY created_at DESC"
        rows = [dict(r) for r in eng.conn.execute(sql, tuple(params)).fetchall()]
        if json_out:
            typer.echo(json.dumps(rows, indent=2))
            return
        for r in rows:
            console.print(f"  • {r['proposal_id']} [{r['lifecycle_status']}] ({r['impact_level']}) {r['source_path']}: {r['summary']}")
    finally:
        eng.close()


@proposal_app.command("show")
def proposal_show_cmd(
    project_id: str = typer.Argument(..., help="Project ID"),
    proposal_id: str = typer.Argument(..., help="Proposal ID"),
    storage: Path = typer.Option(Path(".uniforge"), "--storage", "-s", help="UPIS storage directory"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON output"),
) -> None:
    """Show full proposal inspection details, validation gate, and audit history."""
    pid, _, eng = _open_project(project_id, storage)
    try:
        prop = eng.project_intelligence.get_knowledge_proposal(proposal_id, project_scope=pid)
        if json_out:
            typer.echo(json.dumps(prop, indent=2, default=str))
            return
        console.print(
            Panel(
                f"Status: {prop['lifecycle_status']} | Type: {prop['proposal_type']} | Impact: {prop['impact_level']}\n"
                f"Source: {prop['source_path']}\nSummary: {prop['summary']}\nValidation: {prop.get('validation')}",
                title=f"Proposal {proposal_id}",
            )
        )
    except KeyError as exc:
        typer.echo(json.dumps({"error": str(exc)}))
        raise typer.Exit(code=2) from exc
    finally:
        eng.close()


@proposal_app.command("review")
def proposal_review_cmd(
    project_id: str = typer.Argument(..., help="Project ID"),
    proposal_id: str = typer.Argument(..., help="Proposal ID"),
    storage: Path = typer.Option(Path(".uniforge"), "--storage", "-s", help="UPIS storage directory"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON output"),
) -> None:
    """Read-only review view of proposal diff items, conflicts, and blockers."""
    proposal_show_cmd(project_id=project_id, proposal_id=proposal_id, storage=storage, json_out=json_out)


@proposal_app.command("validate")
def proposal_validate_cmd(
    project_id: str = typer.Argument(..., help="Project ID"),
    proposal_id: str = typer.Argument(..., help="Proposal ID"),
    storage: Path = typer.Option(Path(".uniforge"), "--storage", "-s", help="UPIS storage directory"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON output"),
) -> None:
    """Check whether a proposal satisfies validation gates for human approval & integration."""
    pid, _, eng = _open_project(project_id, storage)
    try:
        prop = eng.project_intelligence.get_knowledge_proposal(proposal_id, project_scope=pid)
        validation = prop.get("validation") or {}
        blockers = list(validation.get("blocking_reasons") or [])
        ok = bool(validation.get("valid")) and len(blockers) == 0
        payload = {"proposal_id": proposal_id, "valid_for_integration": ok, "blocking_reasons": blockers, "lifecycle_status": prop["lifecycle_status"]}
        if json_out:
            typer.echo(json.dumps(payload, indent=2))
        else:
            console.print(f"Proposal {proposal_id}: valid={ok}, blockers={blockers}")
        if not ok:
            raise typer.Exit(code=1)
    except KeyError as exc:
        typer.echo(json.dumps({"error": str(exc)}))
        raise typer.Exit(code=2) from exc
    finally:
        eng.close()


def _decide_proposal_cli(
    *,
    decision: str,
    project_id: str,
    proposal_id: str,
    actor_id: str,
    actor_type: str,
    rationale: str,
    yes: bool,
    storage: Path,
    json_out: bool,
) -> None:
    if not yes:
        typer.echo(json.dumps({"error": f"State-changing decision '{decision}' requires explicit --yes confirmation flag."}))
        raise typer.Exit(code=2)
    pid, _, eng = _open_project(project_id, storage)
    try:
        res = eng.decide_knowledge_proposal(
            proposal_id=proposal_id,
            project_scope=pid,
            decision=decision,
            actor_id=actor_id,
            actor_type=actor_type,
            rationale=rationale,
        )
        if json_out:
            typer.echo(json.dumps(res, indent=2, default=str))
        else:
            console.print(f"[green]✔ Proposal {proposal_id} -> {res['lifecycle_status']}[/green] (by {actor_id})")
    except (ApprovalGovernanceError, InvalidProposalTransitionError, KeyError, ValueError) as exc:
        typer.echo(json.dumps({"error": str(exc)}))
        raise typer.Exit(code=3) from exc
    finally:
        eng.close()


@proposal_app.command("approve")
def proposal_approve_cmd(
    project_id: str = typer.Argument(..., help="Project ID"),
    proposal_id: str = typer.Argument(..., help="Proposal ID"),
    actor_id: str = typer.Option(..., "--actor-id", help="Explicit human actor identity"),
    actor_type: str = typer.Option("human", "--actor-type", help="human|governor|founder"),
    rationale: str = typer.Option("", "--rationale", help="Approval rationale"),
    yes: bool = typer.Option(False, "--yes", help="Confirm state-changing transition"),
    storage: Path = typer.Option(Path(".uniforge"), "--storage", "-s", help="UPIS storage directory"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON output"),
) -> None:
    """Record explicit human approval for a PENDING_APPROVAL proposal."""
    _decide_proposal_cli(
        decision="APPROVED",
        project_id=project_id,
        proposal_id=proposal_id,
        actor_id=actor_id,
        actor_type=actor_type,
        rationale=rationale,
        yes=yes,
        storage=storage,
        json_out=json_out,
    )


@proposal_app.command("reject")
def proposal_reject_cmd(
    project_id: str = typer.Argument(..., help="Project ID"),
    proposal_id: str = typer.Argument(..., help="Proposal ID"),
    actor_id: str = typer.Option(..., "--actor-id", help="Explicit human actor identity"),
    actor_type: str = typer.Option("human", "--actor-type", help="human|governor|founder"),
    rationale: str = typer.Option("", "--rationale", help="Rejection rationale"),
    yes: bool = typer.Option(False, "--yes", help="Confirm state-changing transition"),
    storage: Path = typer.Option(Path(".uniforge"), "--storage", "-s", help="UPIS storage directory"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON output"),
) -> None:
    """Record explicit human rejection for a proposal."""
    _decide_proposal_cli(
        decision="REJECTED",
        project_id=project_id,
        proposal_id=proposal_id,
        actor_id=actor_id,
        actor_type=actor_type,
        rationale=rationale,
        yes=yes,
        storage=storage,
        json_out=json_out,
    )


@proposal_app.command("defer")
def proposal_defer_cmd(
    project_id: str = typer.Argument(..., help="Project ID"),
    proposal_id: str = typer.Argument(..., help="Proposal ID"),
    actor_id: str = typer.Option(..., "--actor-id", help="Explicit human actor identity"),
    actor_type: str = typer.Option("human", "--actor-type", help="human|governor|founder"),
    rationale: str = typer.Option("", "--rationale", help="Deferral rationale"),
    yes: bool = typer.Option(False, "--yes", help="Confirm state-changing transition"),
    storage: Path = typer.Option(Path(".uniforge"), "--storage", "-s", help="UPIS storage directory"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON output"),
) -> None:
    """Defer a proposal for later human decision."""
    _decide_proposal_cli(
        decision="DEFERRED",
        project_id=project_id,
        proposal_id=proposal_id,
        actor_id=actor_id,
        actor_type=actor_type,
        rationale=rationale,
        yes=yes,
        storage=storage,
        json_out=json_out,
    )


@proposal_app.command("integrate")
def proposal_integrate_cmd(
    project_id: str = typer.Argument(..., help="Project ID"),
    proposal_id: str = typer.Argument(..., help="Proposal ID"),
    project_root: Path | None = typer.Option(None, "--project-root", "-r", help="Project root path"),
    yes: bool = typer.Option(False, "--yes", help="Confirm state-changing integration"),
    storage: Path = typer.Option(Path(".uniforge"), "--storage", "-s", help="UPIS storage directory"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON output"),
) -> None:
    """Atomically integrate an APPROVED proposal into UM-PIE project_knowledge."""
    if not yes:
        typer.echo(json.dumps({"error": "Integration requires explicit --yes confirmation flag."}))
        raise typer.Exit(code=2)
    pid, _, eng = _open_project(project_id, storage)
    try:
        res = eng.integrate_knowledge_proposal(
            proposal_id=proposal_id,
            project_scope=pid,
            project_root=project_root,
        )
        if json_out:
            typer.echo(json.dumps(res, indent=2, default=str))
        else:
            console.print(f"[green]✔ Proposal {proposal_id} -> {res['lifecycle_status']}[/green]")
    except (ProposalIntegrationError, KeyError, ValueError, PermissionError) as exc:
        typer.echo(json.dumps({"error": str(exc)}))
        raise typer.Exit(code=3) from exc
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
    report: dict[str, Any] = {
        "project_id": project_id,
        "read_only": True,
        "healthy": True,
        "checks": {},
        "errors": [],
    }
    try:
        pid = validate_project_id(project_id)
    except ValueError as exc:
        report["healthy"] = False
        report["errors"].append(str(exc))
        typer.echo(json.dumps(report, indent=2))
        raise typer.Exit(code=2) from exc

    reg = ProjectRegistry(storage_root=storage, read_only=True)
    proj = reg.get_project(pid)
    report["checks"]["registry"] = {"registered": bool(proj), "registry_db": str(reg.registry_db_path)}
    if not proj:
        report["healthy"] = False
        report["errors"].append(f"Project '{pid}' not found in registry.")
        if json_out:
            typer.echo(json.dumps(report, indent=2))
        else:
            console.print(f"[red]❌ Project '{pid}' not registered in {storage}[/red]")
        raise typer.Exit(code=2)

    db_path = Path(proj["intelligence_db_path"])
    if not db_path.is_file():
        report["healthy"] = False
        report["errors"].append(f"Project intelligence DB missing: {db_path}")
        report["checks"]["database"] = {"accessible": False, "path": str(db_path)}
        if json_out:
            typer.echo(json.dumps(report, indent=2))
        else:
            console.print(f"[red]❌ Intelligence DB missing: {db_path}[/red]")
        raise typer.Exit(code=2)

    try:
        eng = reg.open_project_engine(pid)
    except Exception as exc:
        report["healthy"] = False
        report["errors"].append(f"Failed opening project DB: {exc}")
        if json_out:
            typer.echo(json.dumps(report, indent=2))
        raise typer.Exit(code=2) from exc

    try:
        from unimemory.project_intelligence.event_security import (
            EventSecurityProcessor,
            ExternalKmsKeyProvider,
        )

        diag = run_integrity_diagnostics(eng.conn)
        pending_props = int(
            eng.conn.execute(
                "SELECT count(*) FROM knowledge_proposals WHERE project_scope = ? AND lifecycle_status = 'PENDING_APPROVAL'",
                (pid,),
            ).fetchone()[0]
        )
        failed_events = int(
            eng.conn.execute(
                "SELECT count(*) FROM upis_event_log WHERE project_id = ? AND processing_status IN ('INVALID_SIGNATURE','INVALID_SCHEMA','UNAUTHORIZED_PROJECT','PROCESSING_FAILED','REJECTED')",
                (pid,),
            ).fetchone()[0]
        )
        backlog_events = int(
            eng.conn.execute(
                "SELECT count(*) FROM upis_event_log WHERE project_id = ? AND processing_status IN ('RECEIVED','ACCEPTED','RETRY_PENDING')",
                (pid,),
            ).fetchone()[0]
        )
        foreign_rows = int(
            eng.conn.execute(
                "SELECT count(*) FROM project_knowledge WHERE project_scope != ? AND project_scope != 'GLOBAL'",
                (pid,),
            ).fetchone()[0]
        )

        sec_proc = EventSecurityProcessor(eng.conn, ExternalKmsKeyProvider())
        dlq_stats = sec_proc.dead_letter_stats(project_id=pid)
        revoked_keys_cnt = int(
            eng.conn.execute("SELECT count(*) FROM upis_event_key_revocations").fetchone()[0]
        )
        observed_keys_rows = eng.conn.execute(
            """
            SELECT key_id, signature_algorithm, count(*) AS events_seen
            FROM upis_event_log
            WHERE project_id = ? AND key_id != ''
            GROUP BY key_id, signature_algorithm
            ORDER BY key_id ASC
            """,
            (pid,),
        ).fetchall()
        revoked_ids = {
            str(r[0])
            for r in eng.conn.execute("SELECT key_id FROM upis_event_key_revocations").fetchall()
        }
        kms_health = ExternalKmsKeyProvider().provider_health()

        report["checks"]["database"] = {"accessible": True, **diag}
        report["checks"]["um_pie_isolation"] = {"isolated": foreign_rows == 0, "foreign_scope_rows": foreign_rows}
        report["checks"]["proposals"] = {"pending_approval": pending_props}
        report["checks"]["events"] = {
            "backlog": backlog_events,
            "failed_or_rejected": failed_events,
            "retry_pending": dlq_stats["retry_pending"],
            "processing_failed": dlq_stats["processing_failed"],
            "dead_letter_total": dlq_stats["dead_letter_total"],
            "processed_total": dlq_stats["processed_total"],
            "oldest_pending_age_seconds": dlq_stats["oldest_pending_age_seconds"],
        }
        report["checks"]["key_security"] = {
            "external_kms_status": kms_health.status,
            "external_kms_available": kms_health.available,
            "revoked_keys_in_db": revoked_keys_cnt,
            "distinct_keys_observed": len(observed_keys_rows),
        }
        if verbose:
            report["checks"]["key_security"]["observed_key_metadata"] = [
                {
                    "key_id": str(r["key_id"]),
                    "algorithm": str(r["signature_algorithm"]),
                    "events_seen": int(r["events_seen"]),
                    "revoked_in_db": str(r["key_id"]) in revoked_ids,
                }
                for r in observed_keys_rows
            ]

        # Read-only engine availability probe
        _ = eng.analyze_requirement_traceability(project_scope=pid)
        report["checks"]["engines"] = {"context": "READY", "impact": "READY", "traceability": "READY"}

        # Strict read-only UniBus SQLite probe (zero auto-creation or schema mutation)
        candidate_bus = bus_db if bus_db is not None else (Path(storage) / "unibus" / "bus.db")
        if candidate_bus.is_file():
            import sqlite3

            try:
                bus_wal = Path(f"{candidate_bus}-wal")
                b_params = "mode=ro" if (bus_wal.exists() and bus_wal.stat().st_size > 0) else "mode=ro&immutable=1"
                bconn = sqlite3.connect(f"{candidate_bus.resolve().as_uri()}?{b_params}", uri=True, timeout=5.0)
                try:
                    has_tbl = bconn.execute(
                        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='bus_events'"
                    ).fetchone()
                    if has_tbl:
                        pending_bus = int(
                            bconn.execute("SELECT count(*) FROM bus_events WHERE status = 'PENDING'").fetchone()[0]
                        )
                        report["checks"]["unibus"] = {"available": True, "path": str(candidate_bus), "pending_bus": pending_bus}
                    else:
                        report["checks"]["unibus"] = {"available": False, "path": str(candidate_bus), "status": "NO_BUS_TABLE"}
                finally:
                    bconn.close()
            except Exception as exc:
                report["checks"]["unibus"] = {"available": False, "path": str(candidate_bus), "error": str(exc)[:150]}
        else:
            try:
                import unibus  # noqa: F401

                report["checks"]["unibus"] = {"available": True, "module_importable": True, "bus_db_present": False}
            except Exception as exc:
                report["checks"]["unibus"] = {"available": False, "error": str(exc)[:150]}

        # Global Intelligence Layer read-only probe + per-project opt-in status
        glayer = reg.get_global_intelligence()
        global_diag = glayer.diagnostics()
        policy = glayer.get_sharing_policy(pid)
        global_diag["project_sharing_authorized"] = policy.authorized
        report["checks"]["global_intelligence"] = global_diag

        if verbose:
            adapter_status: dict[str, Any] = {}
            for mod_name in ("uniwatch", "univerify", "uniexec", "unibus"):
                try:
                    __import__(mod_name)
                    adapter_status[mod_name] = "READY"
                except Exception as exc:
                    adapter_status[mod_name] = f"UNAVAILABLE:{type(exc).__name__}"
            report["checks"]["adapters"] = adapter_status
            try:
                from uniforge.doctor import check_dependency_dag

                dag = check_dependency_dag()
                report["checks"]["dependency_dag"] = {
                    "passed": bool(dag.get("passed", False)),
                    "details": str(dag.get("details", "")),
                }
            except Exception as exc:
                report["checks"]["dependency_dag"] = {"passed": None, "details": str(exc)[:150]}

        if not diag["integrity_ok"] or foreign_rows > 0:
            report["healthy"] = False
    finally:
        eng.close()

    if json_out:
        typer.echo(json.dumps(report, indent=2))
    else:
        tbl = Table(title=f"UPIS Diagnostics ({pid})")
        tbl.add_column("Subsystem", style="cyan")
        tbl.add_column("Details", style="green" if report["healthy"] else "yellow")
        for k, v in report["checks"].items():
            tbl.add_row(k, json.dumps(v))
        console.print(tbl)

    if not report["healthy"]:
        raise typer.Exit(code=1)
