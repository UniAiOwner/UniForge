"""
UPIS Proposal Workflow CLI subcommands (`uniforge upis proposal ...`).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import typer
from rich.panel import Panel

from unimemory.project_intelligence.cli_common import console, open_project
from unimemory.project_intelligence.proposals import (
    ApprovalGovernanceError,
    InvalidProposalTransitionError,
    ProposalIntegrationError,
)

proposal_app = typer.Typer(
    name="proposal",
    help="Human-governed knowledge proposal workflows",
    no_args_is_help=True,
)


@proposal_app.command("list")
def proposal_list_cmd(
    project_id: str = typer.Argument(..., help="Project ID"),
    status: str | None = typer.Option(None, "--status", help="Filter lifecycle_status"),
    storage: Path = typer.Option(Path(".uniforge"), "--storage", "-s", help="UPIS storage directory"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON output"),
) -> None:
    """List knowledge proposals for a project."""
    pid, _, eng = open_project(project_id, storage)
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
            console.print(
                f"  • {r['proposal_id']} [{r['lifecycle_status']}] ({r['impact_level']}) {r['source_path']}: {r['summary']}"
            )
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
    pid, _, eng = open_project(project_id, storage)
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
    pid, _, eng = open_project(project_id, storage)
    try:
        prop = eng.project_intelligence.get_knowledge_proposal(proposal_id, project_scope=pid)
        validation = prop.get("validation") or {}
        blockers = list(validation.get("blocking_reasons") or [])
        ok = bool(validation.get("valid")) and len(blockers) == 0
        payload = {
            "proposal_id": proposal_id,
            "valid_for_integration": ok,
            "blocking_reasons": blockers,
            "lifecycle_status": prop["lifecycle_status"],
        }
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
    pid, _, eng = open_project(project_id, storage)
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
    pid, _, eng = open_project(project_id, storage)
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


__all__ = [
    "proposal_app",
    "proposal_approve_cmd",
    "proposal_defer_cmd",
    "proposal_integrate_cmd",
    "proposal_list_cmd",
    "proposal_reject_cmd",
    "proposal_review_cmd",
    "proposal_show_cmd",
    "proposal_validate_cmd",
]
