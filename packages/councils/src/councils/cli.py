"""
Unified CLI for Sovereign Councils (`councils`, `triad`, `deliberate`).
"""

from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from .deliberation.frontal_lobe import UniCortexFrontalLobe, gate_plan_execution
from .specialists.external_adapters import probe_external_tools
from .specialists.orchestrator import SovereignTriadOrchestrator

app = typer.Typer(
    name="councils",
    help="Unified Sovereign Councils: Specialists, Structural AST/Taint, 5 Living Councils & PoC Verifier.",
    no_args_is_help=True,
)
triad_app = app
deliberate_app = app
console = Console()


@app.command("probes")
def probes_cmd() -> None:
    """Shows availability of external SOTA analyzers (ast-grep, semgrep, gitleaks, osv-scanner)."""
    results = probe_external_tools()
    table = Table(title="Councils External Analyzer Probes")
    table.add_column("Tool", style="cyan")
    table.add_column("State", style="bold")
    table.add_column("Details")
    for r in results:
        detail = r.executable_path or r.reason
        table.add_row(r.tool_name, r.state.value, detail)
    console.print(table)


@app.command("verify")
def verify_cmd(
    target_dir: str = typer.Argument(".", help="Workspace or directory to audit"),
    deep_taint: bool = typer.Option(False, "--deep-taint", help="Include Opengrep inter-file taint probe"),
) -> None:
    """Runs multi-language specialist audit across Python, Kotlin, and Security."""
    orchestrator = SovereignTriadOrchestrator(repo_root=target_dir)
    cert = orchestrator.verify_workspace(target_dir=target_dir, enable_deep_taint=deep_taint)
    console.print(f"[bold]Target:[/bold] {cert.target_path}")
    console.print(f"[bold]Passed:[/bold] {cert.overall_passed} | [bold]Soundness:[/bold] {cert.artifact_soundness_score}")
    if not cert.overall_passed:
        raise typer.Exit(code=1)


@app.command("deliberate")
def deliberate_cmd(
    topic: str = typer.Argument(..., help="Proposal topic"),
    file: Optional[Path] = typer.Option(None, "--file", "-f", help="Optional code/spec file to deliberate"),
    harsh_gate: bool = typer.Option(False, "--harsh-gate", help="Enforce >= 9.5/10 3-lens harsh plan gate"),
) -> None:
    """Runs 5 Living Councils + UniVerify deliberation on a proposal."""
    spec_text = file.read_text(encoding="utf-8") if file and file.is_file() else topic
    if harsh_gate:
        res = gate_plan_execution(topic=topic, plan_text=spec_text)
        console.print(f"[bold]Topic:[/bold] {res.topic}")
        console.print(
            f"[bold]Harsh Gate Score:[/bold] {res.final_score_10}/{res.threshold_10} | [bold]Passed:[/bold] {res.passed}"
        )
        for ls in res.lens_scores:
            console.print(f"  - {ls.lens.value}: {ls.score_10}/10 (passed={ls.passed})")
        if not res.passed:
            for blocker in res.blockers:
                console.print(f"  [red]BLOCKER:[/red] {blocker}")
            raise typer.Exit(code=1)
        return

    decision = UniCortexFrontalLobe().deliberate(topic=topic, spec_or_code=spec_text)
    console.print(f"[bold]Topic:[/bold] {decision.proposal_topic}")
    console.print(f"[bold]Score:[/bold] {decision.overall_consensus_score} | [bold]Ratified:[/bold] {decision.is_ratified}")
    if not decision.is_ratified:
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
