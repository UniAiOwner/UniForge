"""Sovereign Command-Line Interface for Antigravity Skill Manager (UniSkill)."""

from pathlib import Path
from typing import List, Optional

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from uniskill.cli_ops import (
    compose_cmd,
    doctor_cmd,
    ensure_cmd,
    extract_cmd,
    outdated_cmd,
    register_ops_commands,
)
from uniskill.cli_trust import (
    effectiveness_cmd,
    hygiene_cmd,
    lifecycle_audit_cmd,
    register_trust_and_lifecycle_commands,
    trust_app,
    trust_explain_cmd,
    trust_history_cmd,
    trust_inspect_cmd,
    trust_verify_cmd,
)
from uniskill.elevate import elevate_skill_to_100_percent
from uniskill.evaluator import evaluate_skill_for_project
from uniskill.forge import synthesize_new_skill
from uniskill.invariants import validate_skill_file
from uniskill.learner import distill_lesson_into_skill
from uniskill.objectgraph_skill_adapter import OGSkillSecurityError, load_og_skill_file
from uniskill.registry import (
    DEFAULT_DB_PATH,
    DEFAULT_SKILLS_ROOT,
    get_catalog_stats,
    get_skill,
    index_all_skills,
    list_skills,
)
from uniskill.router import route_skills_for_task
from uniskill.runner import list_skill_scripts, run_skill_script
from uniskill.sync import audit_triple_env_parity
from uniskill.upgrader import upgrade_skill_file

__all__ = [
    "DEFAULT_DB_PATH",
    "DEFAULT_SKILLS_ROOT",
    "_is_external_vendor_plugin",
    "app",
    "audit",
    "complete_skill_name",
    "compose_cmd",
    "console",
    "doctor_cmd",
    "effectiveness_cmd",
    "elevate_skill_to_100_percent",
    "ensure_cmd",
    "eval_cmd",
    "extract_cmd",
    "feedback_cmd",
    "forge",
    "hygiene_cmd",
    "index",
    "learn_cmd",
    "lifecycle_audit_cmd",
    "list_cmd",
    "outdated_cmd",
    "route_cmd",
    "run_cmd",
    "status",
    "sync",
    "trust_app",
    "trust_explain_cmd",
    "trust_history_cmd",
    "trust_inspect_cmd",
    "trust_verify_cmd",
    "upgrade",
]


def complete_skill_name(incomplete: str) -> List[str]:
    """Dynamic shell autocompletion callback querying SQLite skills_catalog."""
    try:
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


def _is_external_vendor_plugin(file_path: Path) -> bool:
    """Return True for third-party vendor plugin skills outside sovereign skill directories."""
    posix = file_path.as_posix()
    return "/.gemini/config/plugins/" in posix or "/.gemini/antigravity/cache/marketplaces/" in posix


@app.command()
def audit(
    include_vendor_plugins: bool = typer.Option(
        False,
        "--include-vendor-plugins",
        help="Also audit third-party vendor plugin skills under ~/.gemini/config/plugins/.",
    ),
):
    """Deep audit of sovereign skills for YAML 1.2 frontmatter, Devanagari, and transport metaphors."""
    console.print("[cyan]Running comprehensive constitutional invariants audit across catalog...[/cyan]")
    skills = list_skills()
    violations_count = 0
    audited_count = 0
    skipped_vendor = 0

    for s in skills:
        file_path = Path(s["file_path"])
        if not include_vendor_plugins and _is_external_vendor_plugin(file_path):
            skipped_vendor += 1
            continue
        audited_count += 1
        val = validate_skill_file(file_path)
        if not val["valid"]:
            violations_count += 1
            console.print(f"[bold red]VIOLATION:[/bold red] {s['name']} -> {val['errors']}")

    if skipped_vendor:
        console.print(f"[dim]Skipped {skipped_vendor} external vendor plugin skill(s) (use --include-vendor-plugins to include).[/dim]")

    if violations_count == 0:
        console.print(f"[bold green]100% CLEAN: All {audited_count} sovereign skills pass all constitutional invariants.[/bold green]")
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


register_ops_commands(app, complete_skill_name)
register_trust_and_lifecycle_commands(app)

og_app = typer.Typer(
    name="og",
    help="Inspect declarative ObjectGraph (.og) skill packages (advisory only).",
    no_args_is_help=True,
)
app.add_typer(og_app, name="og")


@og_app.command("inspect")
def og_inspect_cmd(
    path: Path = typer.Argument(..., help="Path to .og skill file"),
    role: Optional[str] = typer.Option(None, "--role", "-r", help="Advisory role scope filter"),
    workspace_root: Optional[Path] = typer.Option(
        None,
        "--workspace-root",
        "-w",
        help="Workspace root for path confinement",
    ),
):
    """Inspect a declarative .og skill file using load_og_skill_file."""
    resolved_ws = workspace_root if workspace_root is not None else (Path.cwd() if not path.is_absolute() else None)
    try:
        pkg = load_og_skill_file(path, workspace_root=resolved_ws, active_role=role)
    except (OGSkillSecurityError, FileNotFoundError) as exc:
        console.print(f"[bold red]ERROR:[/bold red] {exc}")
        raise typer.Exit(1)

    table = Table(title=f"ObjectGraph Skill: {pkg.doc_id} (advisory_only={pkg.advisory_only})")
    table.add_column("Node ID", style="cyan")
    table.add_column("Title", style="white")
    table.add_column("Steps", justify="right")
    table.add_column("Warnings", justify="right")
    table.add_column("Assertions", justify="right")
    for proc in pkg.procedures:
        table.add_row(
            proc.node_id,
            proc.title or proc.node_id,
            str(len(proc.steps)),
            str(len(proc.warnings)),
            str(len(proc.assertions)),
        )
    console.print(table)
    console.print(
        f"[dim]governance_authority_granted={pkg.governance_authority_granted} "
        f"execution_authority_granted={pkg.execution_authority_granted} "
        f"excluded={len(pkg.excluded_procedures)}[/dim]"
    )


if __name__ == "__main__":
    app()
