"""Diagnostics, convergence gate, outdated scan, economizer, and composer CLI commands."""

from __future__ import annotations

from typing import Callable, List, Optional

import typer
from rich.console import Console
from rich.table import Table

from uniskill.composer import compose_skills
from uniskill.economizer import economize_skill
from uniskill.elevate import elevate_skill_to_100_percent
from uniskill.sync import ENVIRONMENTS

console = Console()


def doctor_cmd():
    """Run self-contained UniSkill diagnostics (skills root, SQLite catalog, and env parity)."""
    import uniskill.cli as _cli

    console.print("[cyan]Running UniSkill Self-Contained Diagnostics...[/cyan]\n")

    stats = _cli.get_catalog_stats()
    parity = _cli.audit_triple_env_parity()
    root_exists = _cli.DEFAULT_SKILLS_ROOT.exists()
    db_exists = _cli.DEFAULT_DB_PATH.exists()
    parity_error = parity.get("error") if isinstance(parity, dict) else "Invalid parity payload"
    mismatches = parity.get("mismatches", []) if isinstance(parity, dict) else []
    missing_targets = parity.get("missing_in_targets", []) if isinstance(parity, dict) else []
    drift_count = len(mismatches) + len(missing_targets)
    parity_passed = (parity_error is None) and (drift_count == 0)
    parity_details = (
        f"Parity check error: {parity_error}"
        if parity_error
        else (
            f"0 drifted skills across {len(ENVIRONMENTS)} environments"
            if drift_count == 0
            else f"{len(mismatches)} hash mismatch(es), {len(missing_targets)} missing target(s) across {len(ENVIRONMENTS)} environments"
        )
    )
    total_skills = stats.get("total_skills", 0) if isinstance(stats, dict) else 0

    results = [
        {
            "name": "Canonical Skills Root",
            "passed": root_exists,
            "details": f"{_cli.DEFAULT_SKILLS_ROOT}" if root_exists else f"Missing: {_cli.DEFAULT_SKILLS_ROOT}",
        },
        {
            "name": "SQLite Catalog Index",
            "passed": db_exists and total_skills > 0,
            "details": f"{total_skills} indexed skills at {_cli.DEFAULT_DB_PATH}",
        },
        {
            "name": "Triple-Environment Bit-Parity",
            "passed": parity_passed,
            "details": parity_details,
        },
    ]

    table = Table(title="⬢ UniSkill Health & Parity Diagnosis")
    table.add_column("Status", style="bold", width=8)
    table.add_column("Diagnostic Pillar", style="bold cyan", width=34)
    table.add_column("Empirical Details", style="white")

    all_passed = True
    for r in results:
        passed = r["passed"]
        if not passed:
            all_passed = False
        mark = "[bold green][✓] PASS[/bold green]" if passed else "[bold red][✗] FAIL[/bold red]"
        table.add_row(mark, r["name"], r["details"])

    console.print(table)
    console.print("[dim]Tip: For full 7-pillar workspace governance diagnostics, run 'unigov doctor' or 'uniforge doctor'.[/dim]")
    if all_passed:
        console.print("\n[bold green]ALL UNISKILL DIAGNOSTIC PILLARS PASSED.[/bold green]")
    else:
        console.print("\n[bold red]ONE OR MORE UNISKILL PILLARS REQUIRE ATTENTION.[/bold red]")
        raise typer.Exit(1)


def ensure_cmd(
    prompt: str = typer.Argument(..., help="User prompt, feature specification, or task description"),
    skill_name: Optional[str] = typer.Option(None, "--skill", "-s", help="Target skill (optional, auto-routed if omitted)"),
):
    """Dynamic 100% Convergence Gate: Analyze prompt gaps and autonomously elevate skill to 100% SOTA alignment."""
    import uniskill.cli as _cli

    console.print(f"[cyan]Initiating Dynamic 100% Convergence Gate for:[/cyan] '{prompt}'...")
    elevate_fn = getattr(_cli, "elevate_skill_to_100_percent", elevate_skill_to_100_percent)
    res = elevate_fn(prompt, target_skill_name=skill_name)
    if not res.get("success"):
        console.print(f"[bold red]CONVERGENCE FAILED:[/bold red] {res.get('error')}")
        raise typer.Exit(1)

    table = Table(title="⬢ Dynamic 100% Skill Convergence Manifest")
    table.add_column("Property", style="bold cyan")
    table.add_column("Value", style="white")

    table.add_row("Target Skill", f"[bold green]{res['skill_name']}[/bold green]")
    table.add_row("Initial Relevance", f"[yellow]{res['initial_score']}%[/yellow]")
    table.add_row("Projected Precision", f"[bold green]{res['final_score']}%[/bold green]")
    table.add_row("Lifecycle Status", f"[cyan]{res.get('status', 'CLASSIFIED')}[/cyan]")
    table.add_row("Injected Blueprint", res.get("injected_blueprint", "Tailored SOTA Code"))
    table.add_row("Delta Gaps Closed", ", ".join(res.get("gaps_resolved", [])) or "[green]None[/green]")
    table.add_row("SHA-256 Transition", f"{res['sha256_before']} -> [bold green]{res['sha256_after']}[/bold green]")
    table.add_row("Triple-Env Parity", f"[green]{res['sync_status']}[/green]")
    table.add_row("Direct Directive", f"[bold yellow]{res['reading_directive']}[/bold yellow]")

    console.print(table)
    if res.get("promoted"):
        console.print("[bold green]Skill is now promoted and tailored for execution.[/bold green]")
    else:
        console.print(
            f"[bold yellow]PROPOSAL STAGED ({res.get('proposal_id', 'N/A')}):[/bold yellow] "
            "Canonical SKILL.md unchanged until UniVerify + UniGov promotion."
        )


def outdated_cmd():
    """Scan skills catalog for deprecated APIs, legacy toolchain versions, and staleness."""
    from uniskill.linter import scan_catalog_for_outdated_skills

    console.print("[cyan]Scanning registered skills for API deprecations and staleness...[/cyan]")
    flagged = scan_catalog_for_outdated_skills()

    if not flagged:
        console.print("[bold green]Zero outdated skills found. All skills adhere to 2026 SOTA standards![/bold green]")
        return

    table = Table(title=f"⬢ Outdated / Stale Skills Diagnostic ({len(flagged)} candidate skills)")
    table.add_column("Skill Name", style="bold cyan")
    table.add_column("Issues Count", style="yellow", width=12)
    table.add_column("Severity", style="bold", width=10)
    table.add_column("Primary Deprecation / Recommendation", style="white")

    for item in flagged:
        sev_color = "red" if item["has_critical"] else "yellow"
        sev_label = f"[{sev_color}]{'CRITICAL' if item['has_critical'] else 'WARNING'}[/{sev_color}]"
        first_issue = item["issues"][0]
        rec = f"{first_issue['name']}: {first_issue['recommendation']}"
        table.add_row(item["skill_name"], str(item["issue_count"]), sev_label, rec)

    console.print(table)
    console.print("\n[yellow]Run 'uniskill upgrade <skill_name>' to autonomously modernize flagged skills.[/yellow]")


def extract_cmd(
    skill_name: str = typer.Argument(..., help="Skill name or path to SKILL.md"),
    blueprint_only: bool = typer.Option(False, "--blueprint-only", "-b", help="Extract only code blocks and headings"),
    invariants_only: bool = typer.Option(False, "--invariants-only", "-i", help="Extract only invariants, rules, and checklists"),
    raw: bool = typer.Option(False, "--raw", "-r", help="Print raw extracted text without formatting tables"),
):
    """Zero-Noise Token Economizer: Extract high-density blueprints and invariants, stripping token fluff."""
    try:
        res = economize_skill(skill_name, blueprint_only=blueprint_only, invariants_only=invariants_only)
    except FileNotFoundError as e:
        console.print(f"[bold red]ERROR:[/bold red] {e}")
        raise typer.Exit(1)

    if raw:
        print(res["content"])
        return

    table = Table(title=f"⬢ Token Economizer: {res['skill_name']}")
    table.add_column("Metric", style="bold cyan")
    table.add_column("Value", style="white")
    table.add_row("Original Size", f"{res['original_chars']:,} chars (~{res['original_chars']//4:,} tokens)")
    table.add_row("Economized Size", f"{res['economized_chars']:,} chars (~{res['economized_chars']//4:,} tokens)")
    table.add_row("Compression", f"[bold green]{res['compression_percentage']}% token reduction[/bold green]")
    table.add_row("Est. Tokens Saved", f"[bold yellow]~{res['tokens_saved_estimate']:,} tokens[/bold yellow]")
    console.print(table)
    console.print("\n" + res["content"])


def compose_cmd(
    skill_names: List[str] = typer.Argument(..., help="Two or more skills to compose into a single payload"),
    max_tokens: int = typer.Option(2500, "--max-tokens", "-m", help="Token budget cap for composed payload"),
    raw: bool = typer.Option(False, "--raw", "-r", help="Output raw composed payload without status table"),
):
    """Multi-Skill Intelligent Composer: Merge multiple skills into a single deduplicated prompt payload."""
    try:
        res = compose_skills(skill_names, max_tokens=max_tokens)
    except Exception as e:
        console.print(f"[bold red]COMPOSITION ERROR:[/bold red] {e}")
        raise typer.Exit(1)

    if raw:
        print(res["payload"])
        return

    table = Table(title=f"⬢ Multi-Skill Composer ({len(res['skills'])} skills)")
    table.add_column("Property", style="bold cyan")
    table.add_column("Value", style="white")
    table.add_row("Composed Skills", ", ".join(res["skills"]))
    table.add_row("Total Original Size", f"{res['total_original_chars']:,} chars (~{res['total_original_chars']//4:,} tokens)")
    table.add_row("Composed Size", f"{res['composed_chars']:,} chars")
    table.add_row("Estimated Tokens", f"[bold green]~{res['estimated_tokens']:,} tokens[/bold green]")
    table.add_row("Token Budget Cap", f"{res['max_tokens_budget']:,} tokens")
    budget_status = "[red]TRUNCATED[/red]" if res["budget_exceeded"] else "[bold green]WITHIN BUDGET[/bold green]"
    table.add_row("Budget Status", budget_status)
    console.print(table)
    console.print("\n" + res["payload"])


def register_ops_commands(app: typer.Typer, complete_skill_name: Callable[[str], List[str]]) -> None:
    """Attach diagnostic, convergence, outdated, extract, and compose commands onto root Typer app."""
    del complete_skill_name  # preserved for signature compatibility
    app.command("doctor")(doctor_cmd)
    app.command("ensure")(ensure_cmd)
    app.command("outdated")(outdated_cmd)
    app.command("extract")(extract_cmd)
    app.command("compose")(compose_cmd)
