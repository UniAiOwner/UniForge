"""Trust assessment, lifecycle audit, hygiene, and effectiveness CLI commands for UniSkill."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from uniskill.registry import DEFAULT_DB_PATH

console = Console()
trust_app = typer.Typer(help="WS-06 Skill Trust Assessment & Audit commands.")


@trust_app.command("inspect")
def trust_inspect_cmd(
    skill_id: str = typer.Argument(..., help="Canonical skill_id to inspect"),
    version: str = typer.Option(..., "--version", "-v", help="Skill SemVer"),
    contracts_db: Optional[str] = typer.Option(None, "--db", help="Path to contracts SQLite DB"),
):
    """Inspect current lifecycle state, trust tier, and latest assessment for a skill version."""
    from uniskill.contracts import ContractPersistenceStore

    db = Path(contracts_db) if contracts_db else (DEFAULT_DB_PATH.parent / "uniskill_contracts.db")
    store = ContractPersistenceStore(db)
    state = store.get_state(skill_id, version)
    if not state:
        console.print(f"[bold red]NOT FOUND:[/bold red] {skill_id}@{version} not registered in {db}")
        raise typer.Exit(1)
    assessments = store.list_trust_assessments(skill_id, version)
    payload = {
        "skill_id": skill_id,
        "version": version,
        "state": state["current_state"].value,
        "trust_tier": state["trust_tier"].value,
        "event_version": state["event_version"],
        "latest_assessment": assessments[-1] if assessments else None,
    }
    print(json.dumps(payload, indent=2))


@trust_app.command("explain")
def trust_explain_cmd(
    skill_id: str = typer.Argument(..., help="Canonical skill_id"),
    version: str = typer.Option(..., "--version", "-v", help="Skill SemVer"),
    contracts_db: Optional[str] = typer.Option(None, "--db", help="Path to contracts SQLite DB"),
):
    """Explain the latest persisted trust assessment decision."""
    from uniskill.contracts import ContractPersistenceStore
    from uniskill.trust import TrustAssessmentReport

    db = Path(contracts_db) if contracts_db else (DEFAULT_DB_PATH.parent / "uniskill_contracts.db")
    store = ContractPersistenceStore(db)
    assessments = store.list_trust_assessments(skill_id, version)
    if not assessments:
        console.print(f"[bold red]NO ASSESSMENTS:[/bold red] No trust assessments found for {skill_id}@{version}")
        raise typer.Exit(1)
    report = TrustAssessmentReport.model_validate(assessments[-1])
    console.print(report.explain())


@trust_app.command("history")
def trust_history_cmd(
    skill_id: str = typer.Argument(..., help="Canonical skill_id"),
    version: Optional[str] = typer.Option(None, "--version", "-v", help="Optional SemVer filter"),
    contracts_db: Optional[str] = typer.Option(None, "--db", help="Path to contracts SQLite DB"),
):
    """Show immutable trust assessment history for a skill."""
    from uniskill.contracts import ContractPersistenceStore

    db = Path(contracts_db) if contracts_db else (DEFAULT_DB_PATH.parent / "uniskill_contracts.db")
    store = ContractPersistenceStore(db)
    assessments = store.list_trust_assessments(skill_id, version)
    print(json.dumps({"skill_id": skill_id, "count": len(assessments), "assessments": assessments}, indent=2))


@trust_app.command("verify")
def trust_verify_cmd(
    skill_id: str = typer.Argument(..., help="Canonical skill_id"),
    version: str = typer.Option(..., "--version", "-v", help="Skill SemVer"),
    contracts_db: Optional[str] = typer.Option(None, "--db", help="Path to contracts SQLite DB"),
):
    """Verify whether latest persisted trust assessment is trusted and admission_eligible (non-zero on failure)."""
    from uniskill.contracts import ContractPersistenceStore

    db = Path(contracts_db) if contracts_db else (DEFAULT_DB_PATH.parent / "uniskill_contracts.db")
    store = ContractPersistenceStore(db)
    assessments = store.list_trust_assessments(skill_id, version)
    if not assessments:
        console.print(f"[bold red]FAIL:[/bold red] No trust assessments for {skill_id}@{version}")
        raise typer.Exit(1)
    latest = assessments[-1]
    if not latest.get("trusted") or not latest.get("admission_eligible"):
        console.print(f"[bold red]BLOCKED:[/bold red] {skill_id}@{version} blockers={latest.get('blocker_codes')}")
        raise typer.Exit(1)
    console.print(f"[bold green]ELIGIBLE:[/bold green] {skill_id}@{version} ({latest.get('trust_tier')})")


def lifecycle_audit_cmd(
    state_db: Optional[str] = typer.Option(None, "--state-db", help="Path to .unigov/state.db"),
    skill: Optional[str] = typer.Option(None, "--skill", "-s", help="Optional skill_id filter"),
    limit: int = typer.Option(50, "--limit", "-n", help="Max rows per table"),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON snapshot"),
):
    """WP-4: Read-only audit of proposals, promotion journal, versions, env sync, and quarantine."""
    from uniskill.governance_port import find_local_gov_dir
    from uniskill.lifecycle_inspector import inspect_learning_lifecycle

    db = Path(state_db) if state_db else (find_local_gov_dir(Path(".")) / "state.db")
    snapshot = inspect_learning_lifecycle(db, skill_id=skill, limit=limit)
    if json_out:
        typer.echo(json.dumps(snapshot, indent=2, default=str))
        return
    table = Table(title="UF-MA-02 Governed Learning Lifecycle (Read-Only)")
    table.add_column("Table", style="cyan")
    table.add_column("Count", justify="right", style="bold green")
    for name, count in snapshot["counts"].items():
        table.add_row(name, str(count))
    console.print(table)


def hygiene_cmd(
    skills_root: Optional[str] = typer.Option(None, "--skills-root", help="Skills directory to scan"),
    state_db: Optional[str] = typer.Option(None, "--state-db", help="Optional .unigov/state.db path"),
    stale_days: int = typer.Option(90, "--stale-days", help="Days threshold for stale detection"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON report"),
):
    """Read-only hygiene audit for duplicate, conflicting, and stale skills."""
    from uniskill.governance_port import find_local_gov_dir
    from uniskill.learning_lifecycle import audit_skill_hygiene

    root = Path(skills_root) if skills_root else (Path.home() / ".agents" / "skills")
    db = Path(state_db) if state_db else (find_local_gov_dir(Path(".")) / "state.db")
    report = audit_skill_hygiene(root, db_path=db, stale_days=stale_days)
    if json_out:
        typer.echo(json.dumps(report, indent=2))
        return
    console.print(
        f"Skills Scanned: {report['scanned_skills']} | Duplicates: {len(report['duplicate_pairs'])} "
        f"| Conflicts: {len(report['conflict_pairs'])} | Stale: {len(report['stale_skills'])}"
    )


def effectiveness_cmd(
    skill: Optional[str] = typer.Option(None, "--skill", "-s", help="Optional skill_id filter"),
    state_db: Optional[str] = typer.Option(None, "--state-db", help="Optional .unigov/state.db path"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON report"),
):
    """Show empirical outcome helpfulness scores and demotion recommendations."""
    from uniskill.governance_port import find_local_gov_dir
    from uniskill.learning_lifecycle import compute_skill_effectiveness

    db = Path(state_db) if state_db else (find_local_gov_dir(Path(".")) / "state.db")
    report = compute_skill_effectiveness(db, skill_id=skill)
    if json_out:
        typer.echo(json.dumps(report, indent=2))
        return
    console.print(
        f"Tracked Skills: {len(report['skills'])} | Demotion Candidates: {report['demotion_candidates']}"
    )


def register_trust_and_lifecycle_commands(app: typer.Typer) -> None:
    """Attach trust sub-app and lifecycle/hygiene/effectiveness commands onto root Typer app."""
    app.add_typer(trust_app, name="trust")
    app.command("lifecycle-audit")(lifecycle_audit_cmd)
    app.command("hygiene")(hygiene_cmd)
    app.command("effectiveness")(effectiveness_cmd)
