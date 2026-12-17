"""Sovereign Command-Line Interface for Antigravity Skill Manager (UniSkill).
"""

import json
from pathlib import Path
from typing import Optional, List
import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from uniskill.registry import (
    index_all_skills,
    get_skill,
    list_skills,
    get_catalog_stats,
    DEFAULT_SKILLS_ROOT,
    DEFAULT_DB_PATH,
)
from uniskill.sync import (
    audit_triple_env_parity,
    ENVIRONMENTS,
)
from uniskill.evaluator import evaluate_skill_for_project
from uniskill.upgrader import upgrade_skill_file
from uniskill.forge import synthesize_new_skill
from uniskill.invariants import validate_skill_file
from uniskill.router import route_skills_for_task
from uniskill.runner import run_skill_script, list_skill_scripts
from uniskill.learner import distill_lesson_into_skill
from uniskill.elevate import elevate_skill_to_100_percent
from uniskill.economizer import economize_skill
from uniskill.composer import compose_skills


def complete_skill_name(incomplete: str) -> List[str]:
    """Dynamic shell autocompletion callback querying SQLite skills_catalog."""
    try:
        from uniskill.registry import list_skills
        return [s["name"] for s in list_skills() if s["name"].startswith(incomplete)]
    except Exception:
        return []


app = typer.Typer(
    name="uniskill",
    help="Antigravity Sovereign Skill Manager: Audit, Evaluate, Upgrade, and Synthesize Skills.",
    no_args_is_help=True,
)
console = Console()


@app.command()
def status():
    """Display Vision Lock, Catalog Statistics, and Triple-Environment Bit-Parity."""
    stats = get_catalog_stats()
    parity = audit_triple_env_parity()

    miss_color = "yellow" if parity.get("missing_in_targets") else "green"
    mismatch_color = "red" if parity.get("mismatches") else "green"

    status_text = (
        "[bold cyan]Antigravity Skill Manager (UniSkill)[/bold cyan]\n"
        "Active Governing Vision: Zero Shortcuts, Zero Devanagari, Zero Transport Metaphors\n\n"
        f"• Total Physical SKILL.md Files: [bold white]{stats.get('physical_instances', 0)}[/bold white] (across 6 environments)\n"
        f"• Unique Sovereign Skills: [bold green]{stats.get('unique_skills', 0)}[/bold green]\n"
        f"• Primary Environment Parity: [bold green]{parity.get('parity_percentage', 0.0)}%[/bold green] "
        f"({parity.get('in_sync_count', 0)}/{parity.get('total_skills', 0)} in bit-parity)\n"
        f"• Missing in Target Envs: [{miss_color}]{len(parity.get('missing_in_targets', []))}[/{miss_color}]\n"
        f"• Hash Mismatches: [{mismatch_color}]{len(parity.get('mismatches', []))}[/{mismatch_color}]"
    )

    console.print(Panel(status_text, title="⬢ Sovereign Skill Manager Status"))

    # Domain Table
    table = Table(title="Skills Domain Distribution (8 Sovereign Domains)")
    table.add_column("Domain Category", style="cyan", no_wrap=True)
    table.add_column("Skills Count", justify="right", style="green")

    for dom, count in stats.get("domains", {}).items():
        table.add_row(dom, str(count))

    console.print(table)


@app.command()
def index(
    skills_root: Optional[str] = typer.Option(None, "--root", help="Optional path to a single skills root directory"),
):
    """Scan, hash, categorize, and index all skills into SQLite catalog."""
    if skills_root:
        console.print(f"[cyan]Scanning skills from {skills_root}...[/cyan]")
        indexed, total_physical, errors = index_all_skills(skills_root=Path(skills_root), scan_all_roots=False)
    else:
        console.print("[cyan]Scanning all configured skill roots and pruning stale entries...[/cyan]")
        indexed, total_physical, errors = index_all_skills(skills_root=None, scan_all_roots=True)
    console.print(f"[bold green]Successfully indexed {indexed} unique skills ({total_physical} physical instances) with {errors} errors.[/bold green]")


@app.command()
def sync(
    skill_name: Optional[str] = typer.Option(None, "--skill", "-s", help="Canonical skill ID to synchronize"),
    decision_id: Optional[str] = typer.Option(None, "--decision-id", "-d", help="Authoritative UniGov sync decision ID"),
    state_db: str = typer.Option(".unigov/state.db", "--state-db", help="Path to authoritative .unigov/state.db"),
):
    """Explicitly synchronize a canonically promoted skill with UniGov authorization."""
    from uniskill.sync import EnvironmentSyncRequest, request_environment_sync

    if not skill_name or not decision_id:
        console.print(
            "[bold red]SYNC REJECTED:[/bold red] --skill and authoritative --decision-id are required (fail-closed)."
        )
        raise typer.Exit(1)

    res = request_environment_sync(
        EnvironmentSyncRequest(
            skill_id=skill_name,
            authorization_decision_id=decision_id,
            state_db_path=Path(state_db),
        )
    )
    if res.get("success"):
        console.print(f"[bold green]SYNC {res['status']}:[/bold green] {res['results']}")
    else:
        console.print(f"[bold red]SYNC {res.get('status', 'FAILED')}:[/bold red] {res.get('error') or res.get('errors')}")
        raise typer.Exit(1)


@app.command()
def audit():
    """Deep audit of all skills for YAML 1.2 frontmatter, Devanagari, and transport metaphors."""
    console.print("[cyan]Running comprehensive constitutional invariants audit across catalog...[/cyan]")
    skills = list_skills()
    violations_count = 0

    for s in skills:
        file_path = Path(s["file_path"])
        val = validate_skill_file(file_path)
        if not val["valid"]:
            violations_count += 1
            console.print(f"[bold red]VIOLATION:[/bold red] {s['name']} -> {val['errors']}")

    if violations_count == 0:
        console.print(f"[bold green]100% CLEAN: All {len(skills)} skills pass all constitutional invariants.[/bold green]")
    else:
        console.print(f"[bold red]Found {violations_count} skills requiring upgrade/sanitization.[/bold red]")
        raise typer.Exit(1)


@app.command("eval")
def eval_cmd(
    skill_name: str = typer.Argument(..., autocompletion=complete_skill_name, help="Name of the skill to evaluate"),
    project_path: str = typer.Option(".", "--project", "-p", help="Target project root directory"),
):
    """Pre-execution suitability gate: evaluate skill compatibility with target project."""
    res = evaluate_skill_for_project(skill_name, Path(project_path))
    color = "green" if res["decision"] == "PASS" else ("yellow" if res["decision"] == "UPGRADE_REQUIRED" else "red")

    console.print(Panel(
        f"Skill: [bold cyan]{res['skill_name']}[/bold cyan]\n"
        f"Target Project: {res['project_path']}\n"
        f"Suitability Score: [{color}]{res['suitability_score']}%[/{color}]\n"
        f"Gate Decision: [bold {color}]{res['decision']}[/bold {color}]\n"
        f"Diagnostic Summary: {res['gap_summary']}",
        title="Pre-Execution Suitability Gate",
    ))


@app.command()
def upgrade(
    skill_name: str = typer.Argument(..., autocompletion=complete_skill_name, help="Name of the skill to upgrade"),
):
    """Upgrade a skill to 2026 SOTA invariants, sanitize text, and sync across environments."""
    skill = get_skill(skill_name)
    if not skill:
        console.print(f"[bold red]Skill not found:[/bold red] {skill_name}")
        raise typer.Exit(1)

    skill_path = Path(skill["file_path"])
    ok, msg, details = upgrade_skill_file(skill_path)
    if ok:
        console.print(f"[bold green]SUCCESS:[/bold green] {msg}")
    else:
        console.print(f"[bold red]FAILED:[/bold red] {msg}")


@app.command()
def forge(
    name: str = typer.Argument(..., help="Name of the new skill"),
    desc: str = typer.Option(..., "--desc", "-d", help="Clear description of skill capability"),
    category: Optional[str] = typer.Option(None, "--category", "-c", help="Domain category"),
):
    """Synthesize a new production-grade skill on demand with verified blueprints."""
    console.print(f"[cyan]Synthesizing new skill '{name}'...[/cyan]")
    ok, msg, details = synthesize_new_skill(name, desc, category=category)
    if ok:
        console.print(f"[bold green]FORGE COMPLETE:[/bold green] {msg}")
    else:
        console.print(f"[bold red]FORGE FAILED:[/bold red] {msg}")


@app.command("list")
def list_cmd(
    category: Optional[str] = typer.Option(None, "--category", "-c", help="Filter by domain category"),
):
    """List registered skills in the catalog."""
    skills = list_skills(category=category)
    table = Table(title=f"Registered Skills Catalog ({len(skills)} skills)")
    table.add_column("Skill Name", style="cyan", no_wrap=True)
    table.add_column("Category", style="magenta")
    table.add_column("Version", style="green")
    table.add_column("SHA-256", style="dim")

    for s in skills[:50]:
        table.add_row(s["name"], s["category"], s["version"], s["sha256_hash"][:8])

    console.print(table)
    if len(skills) > 50:
        console.print(f"[dim]...showing 50 of {len(skills)} skills (use --category to filter)[/dim]")


@app.command("route")
def route_cmd(
    query: str = typer.Argument(..., help="Task description or search prompt"),
    top_k: int = typer.Option(3, "--top", "-k", help="Number of top skills to return"),
):
    """Route a task description to the top surgical skills, bypassing context budget limits."""
    matches = route_skills_for_task(query, top_k=top_k)
    if not matches:
        console.print("[yellow]No matching skills found for query.[/yellow]")
        return

    table = Table(title=f"Top Routed Skills for: '{query}'")
    table.add_column("Rank", style="dim", width=4)
    table.add_column("Skill Name", style="bold cyan")
    table.add_column("Score", style="green", justify="right")
    table.add_column("Category", style="magenta")
    table.add_column("Scripts Available", style="yellow")
    table.add_column("Directive for Agent", style="white")

    for idx, m in enumerate(matches, 1):
        scripts_str = ", ".join(m["available_scripts"]) if m["available_scripts"] else "[dim]None[/dim]"
        table.add_row(
            str(idx),
            m["skill_name"],
            f"{m['relevance_score']}%",
            m["category"],
            scripts_str,
            m["reading_directive"],
        )

    console.print(table)


@app.command("run")
def run_cmd(
    skill_name: str = typer.Argument(..., autocompletion=complete_skill_name, help="Name of the skill"),
    script_name: Optional[str] = typer.Argument(None, help="Name of the script in scripts/"),
    args: List[str] = typer.Argument(None, help="Arguments to pass to the script"),
):
    """Execute or list helper scripts inside a skill's scripts/ directory."""
    if not script_name:
        scripts = list_skill_scripts(skill_name)
        if not scripts:
            console.print(f"[yellow]Skill '{skill_name}' has no scripts in scripts/.[/yellow]")
        else:
            console.print(f"[bold cyan]Available scripts in '{skill_name}':[/bold cyan]")
            for s in scripts:
                console.print(f"  • {s}")
        return

    from uniskill.registry import get_skill
    from uniskill.runner import create_bwrap_uniexec_adapter, get_uniexec_adapter

    console.print(f"[cyan]Executing '{script_name}' from '{skill_name}' via UniExec...[/cyan]")
    adapter = get_uniexec_adapter()
    if adapter is None:
        skill = get_skill(skill_name)
        scripts_dir = None
        if skill and skill.get("file_path"):
            cand = Path(skill["file_path"]).parent / "scripts"
            if cand.is_dir():
                scripts_dir = str(cand.resolve())
        adapter = create_bwrap_uniexec_adapter(workspace_ro_dir=scripts_dir)
    res = run_skill_script(skill_name, script_name, args=args, timeout=10, adapter=adapter)
    if res["success"]:
        console.print(f"[bold green]EXIT CODE {res['exit_code']}:[/bold green]\n{res['stdout']}")
    else:
        console.print(f"[bold red]EXECUTION FAILED:[/bold red] {res.get('error') or res.get('stderr')}")
        if res.get("stdout"):
            console.print(f"[dim]STDOUT:[/dim]\n{res['stdout']}")
        raise typer.Exit(1)


@app.command("learn")
def learn_cmd(
    project_path: str = typer.Option(".", "--project", "-p", help="Project root containing dev_logs.txt"),
    skill_name: Optional[str] = typer.Option(None, "--skill", "-s", autocompletion=complete_skill_name, help="Target skill (optional, auto-routed if omitted)"),
):
    """Extract candidate lessons from project dev_logs into a governed learning proposal."""
    console.print(f"[cyan]Creating governed learning proposal from {project_path}...[/cyan]")
    ok, msg, details = distill_lesson_into_skill(Path(project_path), target_skill_name=skill_name)
    if ok and details.get("status") == "PROMOTED" and details.get("promoted") is True:
        console.print(f"[bold green]LEARNING SEALED:[/bold green] {msg}")
    elif ok:
        console.print(
            f"[bold yellow]PROPOSAL CREATED:[/bold yellow] {msg} "
            f"(proposal_id={details.get('proposal_id')}, status={details.get('status')})"
        )
    else:
        console.print(f"[bold red]PROPOSAL REJECTED:[/bold red] {msg}")
        raise typer.Exit(1)


@app.command("feedback")
def feedback_cmd(
    skill_name: str = typer.Argument(..., autocompletion=complete_skill_name, help="Target skill name"),
    passed: bool = typer.Option(True, "--pass/--fail", help="Execution outcome"),
):
    """Record empirical compiler/test execution outcome for a skill."""
    from uniskill.registry import record_skill_execution_outcome
    res = record_skill_execution_outcome(skill_name, passed=passed)
    if "error" in res:
        console.print(f"[bold red]ERROR:[/bold red] {res['error']}")
        raise typer.Exit(1)
    status_str = "[bold green]PASSED[/bold green]" if passed else "[bold red]FAILED[/bold red]"
    console.print(f"Recorded {status_str} for [bold cyan]{skill_name}[/bold cyan] -> Reliability: [bold]{res['reliability_score']}%[/bold] ({res['success_count']} passed, {res['failure_count']} failed)")


@app.command("doctor")
def doctor_cmd():
    """Run self-contained UniSkill diagnostics (skills root, SQLite catalog, and env parity)."""
    console.print("[cyan]Running UniSkill Self-Contained Diagnostics...[/cyan]\n")

    stats = get_catalog_stats()
    parity = audit_triple_env_parity()
    root_exists = DEFAULT_SKILLS_ROOT.exists()
    db_exists = DEFAULT_DB_PATH.exists()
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
            "details": f"{DEFAULT_SKILLS_ROOT}" if root_exists else f"Missing: {DEFAULT_SKILLS_ROOT}",
        },
        {
            "name": "SQLite Catalog Index",
            "passed": db_exists and total_skills > 0,
            "details": f"{total_skills} indexed skills at {DEFAULT_DB_PATH}",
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


@app.command("ensure")
def ensure_cmd(
    prompt: str = typer.Argument(..., help="User prompt, feature specification, or task description"),
    skill_name: Optional[str] = typer.Option(None, "--skill", "-s", autocompletion=complete_skill_name, help="Target skill (optional, auto-routed if omitted)"),
):
    """Dynamic 100% Convergence Gate: Analyze prompt gaps and autonomously elevate skill to 100% SOTA alignment."""
    console.print(f"[cyan]Initiating Dynamic 100% Convergence Gate for:[/cyan] '{prompt}'...")
    res = elevate_skill_to_100_percent(prompt, target_skill_name=skill_name)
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


@app.command("outdated")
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


@app.command("extract")
def extract_cmd(
    skill_name: str = typer.Argument(..., autocompletion=complete_skill_name, help="Skill name or path to SKILL.md"),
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


@app.command("compose")
def compose_cmd(
    skill_names: List[str] = typer.Argument(..., autocompletion=complete_skill_name, help="Two or more skills to compose into a single payload"),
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


trust_app = typer.Typer(help="WS-06 Skill Trust Assessment & Audit commands.")
app.add_typer(trust_app, name="trust")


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


@app.command("lifecycle-audit")
def lifecycle_audit_cmd(
    state_db: Optional[str] = typer.Option(None, "--state-db", help="Path to .unigov/state.db"),
    skill: Optional[str] = typer.Option(None, "--skill", "-s", help="Optional skill_id filter"),
    limit: int = typer.Option(50, "--limit", "-n", help="Max rows per table"),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON snapshot"),
):
    """WP-4: Read-only audit of proposals, promotion journal, versions, env sync, and quarantine."""
    from unibus.contracts import resolve_gov_dir
    from uniskill.lifecycle_inspector import inspect_learning_lifecycle

    db = Path(state_db) if state_db else (resolve_gov_dir(Path(".")) / "state.db")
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


@app.command("hygiene")
def hygiene_cmd(
    skills_root: Optional[str] = typer.Option(None, "--skills-root", help="Skills directory to scan"),
    state_db: Optional[str] = typer.Option(None, "--state-db", help="Optional .unigov/state.db path"),
    stale_days: int = typer.Option(90, "--stale-days", help="Days threshold for stale detection"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON report"),
):
    """Read-only hygiene audit for duplicate, conflicting, and stale skills."""
    from unibus.contracts import resolve_gov_dir
    from uniskill.learning_lifecycle import audit_skill_hygiene

    root = Path(skills_root) if skills_root else (Path.home() / ".agents" / "skills")
    db = Path(state_db) if state_db else (resolve_gov_dir(Path(".")) / "state.db")
    report = audit_skill_hygiene(root, db_path=db, stale_days=stale_days)
    if json_out:
        typer.echo(json.dumps(report, indent=2))
        return
    console.print(
        f"Skills Scanned: {report['scanned_skills']} | Duplicates: {len(report['duplicate_pairs'])} "
        f"| Conflicts: {len(report['conflict_pairs'])} | Stale: {len(report['stale_skills'])}"
    )


@app.command("effectiveness")
def effectiveness_cmd(
    skill: Optional[str] = typer.Option(None, "--skill", "-s", help="Optional skill_id filter"),
    state_db: Optional[str] = typer.Option(None, "--state-db", help="Optional .unigov/state.db path"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON report"),
):
    """Show empirical outcome helpfulness scores and demotion recommendations."""
    from unibus.contracts import resolve_gov_dir
    from uniskill.learning_lifecycle import compute_skill_effectiveness

    db = Path(state_db) if state_db else (resolve_gov_dir(Path(".")) / "state.db")
    report = compute_skill_effectiveness(db, skill_id=skill)
    if json_out:
        typer.echo(json.dumps(report, indent=2))
        return
    console.print(
        f"Tracked Skills: {len(report['skills'])} | Demotion Candidates: {report['demotion_candidates']}"
    )


if __name__ == "__main__":
    app()
