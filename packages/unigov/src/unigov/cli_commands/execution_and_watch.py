from __future__ import annotations

import logging
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table

from ..auditor import run_offline_audit
from ..companion import render_companion_card, render_dynamic_pill
from ..db import get_db, resolve_gov_dir
from ..drift import install_pre_commit_hook, run_drift_check
from ..ecosystem import acknowledge_contract, check_ecosystem_sync, publish_contract, subscribe_contract
from ..executor import execute_task_with_agent, pick_next_ready_task, rollback_task, verify_and_unlock
from ..telemetry import print_cost_summary

logger = logging.getLogger(__name__)

sub = typer.Typer()
console = Console()


@sub.command(name="next")
def next_cmd() -> None:
    """Pick the next READY atomic task and generate its Zero-Noise Context Bundle."""
    pick_next_ready_task()


@sub.command()
def execute(
    task_id: str = typer.Argument(..., help="Atomic task_id to implement"),
    model: Optional[str] = typer.Option(None, "--model", "-m", help="Override LLM model name"),
    provider: Optional[str] = typer.Option(None, "--provider", "-p", help="Override provider (gemini|ollama)"),
) -> None:
    """Invoke Coding Agent on a task and apply surgical patches ONLY after human approval."""
    execute_task_with_agent(task_id, model=model, provider=provider)


@sub.command()
def verify(
    task_id: str = typer.Argument(..., help="Task ID to verify and lock"),
    auto_fix: bool = typer.Option(False, "--auto-fix", help="Feed build/test errors back to agent for repair"),
    retries: int = typer.Option(2, "--retries", help="Max self-healing attempts"),
    model: Optional[str] = typer.Option(None, "--model", "-m", help="Override LLM model name for auto-fix"),
    provider: Optional[str] = typer.Option(None, "--provider", "-p", help="Override provider (gemini|ollama)"),
    use_univerify: Optional[bool] = typer.Option(
        None,
        "--use-univerify/--no-use-univerify",
        help="Opt-in to UniVerify UniGovVerificationAdapter for Gate 2 verification",
    ),
) -> None:
    """Run Zero-Trust verification gates with optional self-healing repair loop."""
    verify_and_unlock(
        task_id,
        auto_fix=auto_fix,
        max_retries=retries,
        model=model,
        provider=provider,
        use_univerify=use_univerify,
    )


@sub.command()
def rollback(
    task_id: str = typer.Argument(..., help="Task ID to revert to pre-execution Git checkpoint"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Confirm rollback non-interactively"),
) -> None:
    """Revert repository to the task-scoped checkpoint created before a task was executed."""
    rollback_task(task_id, yes=yes, repo_root=Path.cwd())


@sub.command(name="check-drift")
def check_drift(
    staged: bool = typer.Option(True, "--staged/--unstaged"),
    skip_llm: bool = typer.Option(False, "--skip-llm", help="Run only deterministic security scan"),
    model: Optional[str] = typer.Option(None, "--model", "-m", help="Override LLM model name"),
    provider: Optional[str] = typer.Option(None, "--provider", "-p", help="Override provider (gemini|ollama)"),
) -> None:
    """Audit git diff for secret leaks and architectural drift."""
    run_drift_check(staged=staged, skip_llm=skip_llm, model=model, provider=provider)


@sub.command(name="install-hook")
def install_hook() -> None:
    """Install Git pre-commit hook for automatic drift enforcement."""
    install_pre_commit_hook()


@sub.command()
def audit() -> None:
    """Run offline health check, create SQLite backup, scan orphan files, and verify ecosystem contracts."""
    run_offline_audit()


@sub.command()
def costs() -> None:
    """Display cumulative Gemini API token consumption and cost breakdown."""
    conn = get_db()
    print_cost_summary(conn)


@sub.command(name="contract-publish")
def contract_publish_cmd(
    contract_id: str = typer.Argument(..., help="e.g., uniparts.stock_sync.v1"),
    schema_file: Path = typer.Argument(..., help="Path to contract/interface file"),
    version: str = typer.Option("1.0.0", "--version", "-v"),
    notes: str = typer.Option("", "--notes", "-n"),
) -> None:
    """Publish a shared schema/API contract to ~/.antigravity/ecosystem.db."""
    conn = get_db()
    project_name = conn.execute("SELECT project_name FROM project_vision WHERE id = 1").fetchone()["project_name"]
    publish_contract(project_name, contract_id, schema_file, version, notes)


@sub.command(name="contract-subscribe")
def contract_subscribe_cmd(contract_id: str = typer.Argument(..., help="Upstream contract_id to track")) -> None:
    """Subscribe current project to an upstream contract in ~/.antigravity/ecosystem.db."""
    conn = get_db()
    project_name = conn.execute("SELECT project_name FROM project_vision WHERE id = 1").fetchone()["project_name"]
    subscribe_contract(project_name, contract_id)


@sub.command(name="contract-ack")
def contract_ack_cmd(contract_id: str = typer.Argument(..., help="Upstream contract_id to acknowledge")) -> None:
    """Acknowledge that current project has synced with an updated upstream contract."""
    conn = get_db()
    project_name = conn.execute("SELECT project_name FROM project_vision WHERE id = 1").fetchone()["project_name"]
    acknowledge_contract(project_name, contract_id)


@sub.command()
def adr(
    adr_id: Optional[str] = typer.Argument(None, help="ADR ID e.g. ADR-001"),
    module: Optional[str] = typer.Option(None, "--module", "-m", help="Subsystem module tag"),
    decision: Optional[str] = typer.Option(None, "--decision", "-d", help="Decision summary"),
    rationale: Optional[str] = typer.Option(None, "--rationale", "-r", help="Technical rationale"),
    rejected: str = typer.Option("", "--rejected", help="Alternatives considered and rejected"),
    from_git: bool = typer.Option(False, "--from-git", "-g", help="Auto-synthesize ADR directly from Git diff"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Auto-approve without prompt"),
) -> None:
    """Record an Architecture Decision Record (ADR), or auto-synthesize from Git diff via --from-git."""
    if from_git:
        from ..adr import run_reverse_adr
        run_reverse_adr(yes=yes)
        return

    if not adr_id or not module or not decision or not rationale:
        console.print("[bold red]Error:[/bold red] adr_id, --module, --decision, and --rationale are required unless using --from-git.")
        raise typer.Exit(1)

    conn = get_db()
    with conn:
        conn.execute(
            "INSERT OR REPLACE INTO adr_ledger (adr_id, module_tag, decision, rationale, rejected_alternatives, status) VALUES (?, ?, ?, ?, ?, 'FINALIZED')",
            (adr_id, module, decision, rationale, rejected),
        )
    console.print(f"[bold green]Recorded {adr_id}[/bold green] under module '{module}'.")


@sub.command()
def why(module: str) -> None:
    """Query the ADR Ledger to recall architectural rationale."""
    conn = get_db()
    rows = conn.execute("SELECT * FROM adr_ledger WHERE module_tag LIKE ?", (f"%{module}%",)).fetchall()
    if not rows:
        console.print(f"[yellow]No ADRs recorded for '{module}'.[/yellow]")
        return

    table = Table(title=f"Architecture Decision Records: '{module}'")
    table.add_column("ADR ID", style="cyan")
    table.add_column("Decision", style="bold")
    table.add_column("Rationale")
    table.add_column("Rejected Alternatives", style="red")
    for r in rows:
        table.add_row(r["adr_id"], r["decision"], r["rationale"], r["rejected_alternatives"] or "-")
    console.print(table)


@sub.command(name="watch")
def watch_cmd(
    interval: int = typer.Option(15, "--interval", "-i", help="Polling interval in seconds"),
    daemon: bool = typer.Option(False, "--daemon", "-d", help="Run quietly in daemon mode logging to .antigravity/watch.log"),
    max_iterations: Optional[int] = typer.Option(None, "--max-iterations", "-n", help="Exit after N cycles (useful for testing)"),
) -> None:
    """Run continuous governance monitor: inotify filesystem sentinel, contracts, drift & state changes."""
    import time
    conn = get_db()
    vision = conn.execute("SELECT * FROM project_vision WHERE id = 1").fetchone()
    project_name = vision["project_name"]
    active_gov_dir = resolve_gov_dir()
    log_file = active_gov_dir / "watch.log"

    console.print(f"[bold green]Starting UniGov Continuous Inotify Watchdog for '{project_name}'...[/bold green]")
    if daemon:
        console.print(f"[cyan]Daemon mode active. Logging to {log_file}[/cyan]")

    # Start inotify filesystem watchdog observer on actual project root
    observer = None
    try:
        from ..sentinel import start_sentinel_monitor
        project_root = active_gov_dir.parent
        observer = start_sentinel_monitor(project_root=project_root, run_forever=False)
        if observer:
            console.print(f"[green]✔ Inotify Filesystem Sentinel active on {project_root}[/green]")
    except Exception as e:
        console.print(f"[yellow]Watchdog observer warning: {e}[/yellow]")

    cycle = 0
    try:
        while True:
            cycle += 1
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            alerts = []

            # 1. Contract sync check
            try:
                contract_alerts = check_ecosystem_sync(project_name)
                if contract_alerts:
                    alerts.extend(contract_alerts)
            except (OSError, RuntimeError, ValueError) as exc:
                logger.debug("Contract sync check skipped: %s", exc)

            # 2. Staged secret check
            try:
                diff_proc = subprocess.run(["git", "diff", "--cached"], capture_output=True, text=True)
                diff_text = diff_proc.stdout
                if diff_text:
                    for sig in ["AIza" + "Sy", "BEGIN" + " PRIVATE KEY", "sk-" + "proj-", "gh" + "p_"]:
                        if sig in diff_text:
                            alerts.append(f"SECURITY ALERT: Staged git diff contains potential secret signature '{sig}'")
            except (OSError, subprocess.SubprocessError) as exc:
                logger.debug("Staged git secret check skipped: %s", exc)

            # 3. Periodic backup every 20 cycles
            if cycle % 20 == 1:
                try:
                    from ..auditor import backup_state_db
                    backup_state_db()
                except (ImportError, OSError, RuntimeError) as exc:
                    logger.warning("Periodic state.db backup failed: %s", exc)

            # 4. Periodic Skill Parity Audit (WP-3 P3-B: Alert-Only, zero automatic sync)
            if cycle % 10 == 1:
                try:
                    import sys
                    skills_src = str(Path(__file__).resolve().parents[3] / "uniskill" / "src")
                    if Path(skills_src).exists() and skills_src not in sys.path:
                        sys.path.insert(0, skills_src)
                    from uniskill.sync import audit_triple_env_parity

                    audit_res = audit_triple_env_parity()
                    missing = audit_res.get("missing_in_targets") or []
                    mismatches = audit_res.get("mismatches") or []
                    if missing or mismatches:
                        logger.warning(
                            "PARITY_DRIFT_OBSERVED (alert-only, auto-sync disabled): missing=%d mismatches=%d",
                            len(missing),
                            len(mismatches),
                        )
                        console.print(
                            f"[yellow]Parity Drift Observed (alert-only):[/yellow] "
                            f"missing={len(missing)}, mismatches={len(mismatches)}. Explicit authorized sync required."
                        )
                except (ImportError, OSError, RuntimeError) as exc:
                    logger.warning("Periodic skill parity audit failed: %s", exc)

            # 5. Dynamic Project Hot-Switching
            try:
                from ..db import get_registry_data
                reg = get_registry_data()
                cur_act = reg.get("active_path")
                if cur_act and Path(cur_act).resolve() != project_root.resolve():
                  new_root = Path(cur_act).resolve()
                  if new_root.exists():
                    if observer:
                      try:
                        observer.stop()
                        observer.join()
                      except (OSError, RuntimeError) as obs_exc:
                        logger.debug("Ignoring observer stop error during hot-switch: %s", obs_exc)
                    project_root = new_root
                    active_gov_dir = resolve_gov_dir(project_root)
                    log_file = active_gov_dir / "watch.log"
                    from ..sentinel import start_sentinel_monitor, send_desktop_notification
                    observer = start_sentinel_monitor(
                        project_root=project_root, run_forever=False
                    )

                    send_desktop_notification(
                        "UniGov Sentinel",
                        f"Hot-switched active watch to {project_root.name}",
                    )
            except (ImportError, OSError, RuntimeError) as exc:
                logger.warning("Dynamic project hot-switch check failed: %s", exc)

            # Fire desktop notification on alerts
            if alerts:
                try:
                    from ..sentinel import send_desktop_notification
                    for a in alerts:
                        send_desktop_notification("🚨 UniGov Sentinel Alert", a, urgency="critical")
                except (ImportError, OSError, subprocess.SubprocessError) as exc:
                    logger.debug("Desktop alert notification skipped: %s", exc)

            status_line = f"[{ts}] UniGov Watcher [Cycle #{cycle}]: Status: {'ALERT (' + str(len(alerts)) + ' issues)' if alerts else 'HEALTHY (Clean)'}"
            if daemon:
                with open(log_file, "a", encoding="utf-8") as f:
                    f.write(status_line + "\n")
                    for a in alerts:
                        f.write(f"   ! {a}\n")
            else:
                if alerts:
                    console.print(f"[bold red]{status_line}[/bold red]")
                    for a in alerts:
                        console.print(f"   [red]! {a}[/red]")
                else:
                    console.print(f"[dim]{status_line}[/dim]")

            if max_iterations is not None and cycle >= max_iterations:
                break

            time.sleep(interval)
    finally:
        if observer:
            try:
                observer.stop()
                observer.join()
            except (OSError, RuntimeError) as exc:
                logger.debug("Ignoring observer shutdown error: %s", exc)


@sub.command(name="companion")
def companion_cmd(
    dir: Path = typer.Option(Path("."), "--dir", "-d", help="Target project directory")
) -> None:
    """Render the high-density terminal companion HUD card directly in session (<= 76 cols)."""
    render_companion_card(dir)


@sub.command(name="pill")
def pill_cmd(
    dir: Path = typer.Option(Path("."), "--dir", "-d", help="Target project directory")
) -> None:
    """Render single-line dynamic island status for terminal prompt or status lines."""
    console.print(render_dynamic_pill(dir))


@sub.command(name="ui")
def ui_cmd() -> None:
    """Launch full-featured interactive TUI dashboard for navigating and inspecting project DAG."""
    from ..tui import launch_dashboard
    launch_dashboard()


@sub.command(name="dashboard")
def dashboard_cmd() -> None:
    """Alias for 'unigov ui'."""
    from ..tui import launch_dashboard
    launch_dashboard()


@sub.command(name="dash")
def dash_cmd() -> None:
    """Render comprehensive sovereign project governance, sentinel telemetry & skill HUD dashboard."""
    from ..tui import render_terminal_dashboard
    render_terminal_dashboard()


@sub.command(name="doctor")
def doctor_cmd() -> None:
    """Holistic System Diagnostic: Empirically verify daemon, inotify, SQLite, parity, and MCP."""
    from ..doctor import diagnose_entire_system

    console.print("[cyan]Running UniGov & UniSkill Sovereign Holistic System Diagnosis...[/cyan]\n")
    results = diagnose_entire_system()

    table = Table(title="⬢ Sovereign System Health & Readiness Diagnosis")
    table.add_column("Status", style="bold", width=8)
    table.add_column("Diagnostic Pillar", style="bold cyan", width=38)
    table.add_column("Empirical Details", style="white")

    all_passed = True
    for r in results:
        passed = r["passed"]
        if not passed:
            all_passed = False
        mark = "[bold green][✓] PASS[/bold green]" if passed else "[bold red][✗] FAIL[/bold red]"
        table.add_row(mark, r["name"], r["details"])

    console.print(table)
    if all_passed:
        console.print(f"\n[bold green]ALL {len(results)} DIAGNOSTIC PILLARS PASSED. SYSTEM IS 100% HEALTHY & READY.[/bold green]")
    else:
        console.print("\n[bold red]ONE OR MORE PILLARS REQUIRE ATTENTION.[/bold red]")
        raise typer.Exit(1)


@sub.command(name="hud")
def hud_cmd(
    dir: Path = typer.Option(Path("."), "--dir", "-d", help="Target project directory"),
    pill: bool = typer.Option(False, "--pill", help="Output single-line dynamic island status for shell prompts"),
) -> None:
    """Render the high-density terminal companion HUD card or dynamic pill (backward-compatible alias)."""
    if pill:
        console.print(render_dynamic_pill(dir))
        return
    render_companion_card(dir)


@sub.command(name="hook")
def hook_cmd(
    shell: str = typer.Argument("bash", help="Target shell (bash|zsh)"),
) -> None:
    """Generate shell prompt hook for displaying the UniGov Dynamic Island pill in terminals."""
    if shell.lower() == "zsh":
        print("""# UniGov Zsh Prompt Integration
unigov_prompt_info() {
    if command -v unigov &>/dev/null && [ -d ".unigov" ]; then
        unigov pill 2>/dev/null
    fi
}
""")
    else:
        print("""# UniGov Bash Prompt Integration
unigov_prompt_info() {
    if command -v unigov &>/dev/null && [ -d ".unigov" ]; then
        unigov pill 2>/dev/null
    fi
}
# Add $(unigov_prompt_info) to your PS1
""")


@sub.command(name="self-audit")
def self_audit_cmd(
    dir: Path = typer.Option(Path("."), "--dir", "-d", help="Path to project root to audit"),
) -> None:
    """Metacognitive Self-Audit: Inspect UniGov self-capabilities, analyze project maturity, and diagnose upgrade bottlenecks using Gemini."""
    from ..introspect import run_self_audit
    run_self_audit(project_root=dir)


@sub.command(name="introspect")
def introspect_cmd(
    dir: Path = typer.Option(Path("."), "--dir", "-d", help="Path to project root to audit"),
) -> None:
    """Alias for 'unigov self-audit'."""
    from ..introspect import run_self_audit
    run_self_audit(project_root=dir)


@sub.command(name="self-upgrade")
def self_upgrade_cmd(
    module: Optional[str] = typer.Option(None, "--module", "-m", help="Target module to upgrade (e.g. ingest.py)"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip interactive human confirmation gate"),
) -> None:
    """Execute a sandboxed self-upgrade on UniGov with human approval gate."""
    from ..introspect import run_self_upgrade
    run_self_upgrade(module_target=module, interactive=not yes)


@sub.command(name="mcp-serve")
def mcp_serve_cmd() -> None:
    """Launch native JSON-RPC Model Context Protocol (MCP) server over stdio."""
    from ..mcp import run_mcp_server
    run_mcp_server()


@sub.command(name="auto-heal")
def auto_heal_cmd(
    target_path: str = typer.Argument(".", help="Directory or file to auto-heal"),
) -> None:
    """Sovereign Auto-Healing: Automatically repair @Suppress shortcuts, YAML frontmatter, and forbidden nomenclature."""
    from ..sentinel import auto_heal_file, check_file_invariants
    from ..constants import DEFAULT_IGNORE_DIRS, CODE_EXTENSIONS, normalize_posix_path

    target = Path(target_path).resolve()
    if not target.exists():
        console.print(f"[bold red]Target path not found:[/bold red] {target}")
        raise typer.Exit(1)

    healed_records = []

    if target.is_file():
        candidates = [target]
    else:
        candidates = []
        for p in target.rglob("*"):
            if p.is_file():
                norm = normalize_posix_path(p)
                if any(ignored in norm.split("/") for ignored in DEFAULT_IGNORE_DIRS):
                    continue
                if p.suffix.lower() in CODE_EXTENSIONS or p.name == "SKILL.md":
                    candidates.append(p)

    console.print(f"[cyan]Scanning {len(candidates)} file(s) for auto-healing violations in {target}...[/cyan]")
    for f in candidates:
        try:
            rel = normalize_posix_path(f.relative_to(target))
        except Exception:
            rel = normalize_posix_path(f)

        violations = check_file_invariants(f, rel)
        if violations:
            res = auto_heal_file(f)
            if res.get("healed"):
                healed_records.append((rel, res.get("actions", [])))

    if not healed_records:
        console.print("[bold green]Zero violations requiring auto-healing. All files are clean and compliant.[/bold green]")
        return

    table = Table(title="⬢ Sovereign Sentinel Auto-Healing Manifest")
    table.add_column("File Path", style="bold cyan")
    table.add_column("Repairs Executed", style="bold green")
    for path_str, actions in healed_records:
        table.add_row(path_str, ", ".join(actions))

    console.print(table)
    console.print(f"[bold green]Successfully healed {len(healed_records)} file(s).[/bold green]")



def register(app: typer.Typer, _console: Console | None = None) -> None:
    app.registered_commands.extend(sub.registered_commands)
