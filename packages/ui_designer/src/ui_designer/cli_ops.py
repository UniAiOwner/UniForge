"""P5 Verification, P6 Integrations, and P6 Workflow subcommands for `uniforge ui` CLI."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

from ui_designer.core.contracts import load_contract_file
from ui_designer.core.designer import UniUiDesigner
from ui_designer.core.models import LayerStatus
from ui_designer.verification.models import VisualComparisonStatus
from ui_designer.verification.report import format_p5_json, format_p5_markdown

verify_app = typer.Typer(
    name="verify",
    help="Run P5 Visual QA & Android Runtime Verification",
    no_args_is_help=True,
)
integrations_app = typer.Typer(
    name="integrations",
    help="Inspect and verify P6 UniForge ecosystem adapters",
    no_args_is_help=True,
)
workflow_app = typer.Typer(
    name="workflow",
    help="Plan, execute, and inspect P6 governed UI workflows",
    no_args_is_help=True,
)

console = Console()


@verify_app.command("environment")
def verify_env_cmd(
    json_out: bool = typer.Option(False, "--json", help="Output environment JSON"),
) -> None:
    """Inspect Android SDK, Gradle, and connected ADB devices truthfully."""
    env = UniUiDesigner().verify_environment()
    if json_out:
        typer.echo(env.model_dump_json(indent=2))
    else:
        console.print(
            f"[bold cyan]Android Env:[/bold cyan] java={env.java_available}, gradle={env.gradle_available}, "
            f"adb={bool(env.adb_path)}, ready_devices={len(env.ready_device_serials)}"
        )


@verify_app.command("android")
def verify_android_cmd(
    project: Path = typer.Option(..., "--project", "-p", help="Generated Android project directory"),
    contract: Path = typer.Option(..., "--contract", "-c", help="Path to UDC v1.0 JSON/YAML file"),
    device: Optional[str] = typer.Option(None, "--device", "-d", help="Explicit ADB device serial"),
    artifacts: Optional[Path] = typer.Option(None, "--artifacts", help="Directory for captured screenshots/diffs"),
    baselines: Optional[Path] = typer.Option(None, "--baselines", help="Directory containing approved baselines"),
    fmt: str = typer.Option("json", "--format", "-f", help="json | markdown"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Optional output file path"),
) -> None:
    """Run P5 build gate, privacy check, runtime verification, and L01-L14 evidence mapping."""
    if not Path(contract).is_file() or not Path(project).is_dir():
        console.print("[bold red]✘ Invalid project or contract path[/bold red]")
        raise typer.Exit(code=2)
    try:
        rep = UniUiDesigner().verify_android_runtime(
            Path(contract),
            Path(project),
            device_serial=device,
            artifacts_dir=artifacts,
            baselines_dir=baselines,
        )
    except (OSError, ValueError, RuntimeError) as exc:
        console.print(f"[bold red]✘ Verification error:[/bold red] {exc}")
        raise typer.Exit(code=2) from exc

    rendered = format_p5_json(rep) if fmt.strip().lower() == "json" else format_p5_markdown(rep)
    if output is not None:
        out_p = Path(output)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(rendered, encoding="utf-8")
    else:
        typer.echo(rendered, nl=False)

    if rep.overall_runtime_status == LayerStatus.FAIL:
        raise typer.Exit(code=1)


@verify_app.command("visual")
def verify_visual_cmd(
    screenshot: Path = typer.Option(..., "--screenshot", "-s", help="Captured runtime PNG"),
    baseline: Path = typer.Option(..., "--baseline", "-b", help="Approved baseline PNG"),
    diff_out: Optional[Path] = typer.Option(None, "--diff-out", help="Optional diff image output path"),
    warn_threshold: float = typer.Option(0.005, "--warn", help="Warn diff ratio threshold"),
    fail_threshold: float = typer.Option(0.02, "--fail", help="Fail diff ratio threshold"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Compare a captured screenshot against an approved visual baseline."""
    res = UniUiDesigner().compare_visual(
        Path(screenshot),
        Path(baseline),
        diff_output_path=diff_out,
        warn_threshold=warn_threshold,
        fail_threshold=fail_threshold,
    )
    if json_out:
        typer.echo(res.model_dump_json(indent=2))
    else:
        console.print(f"[bold cyan]Visual QA:[/bold cyan] {res.status.value} — {res.details}")
    if res.status == VisualComparisonStatus.VISUAL_FAIL:
        raise typer.Exit(code=1)


@integrations_app.command("list")
def integrations_list_cmd(
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """List all registered UniForge ecosystem adapters and their capabilities."""
    caps = [c.model_dump(mode="json") for c in UniUiDesigner().integration_registry().inspect_all()]
    if json_out:
        typer.echo(json.dumps(caps, indent=2))
    else:
        for c in caps:
            console.print(f"- [bold]{c['pillar_id']}[/bold]: {c['operational_state']} (available={c['available']}, operational={c['operational']})")


@integrations_app.command("inspect")
def integrations_inspect_cmd(
    pillar: str = typer.Argument(..., help="Target pillar ID"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Inspect a specific pillar adapter capability."""
    cap = UniUiDesigner().integration_registry().inspect(pillar)
    if json_out:
        typer.echo(cap.model_dump_json(indent=2))
    else:
        console.print(f"[bold cyan]{cap.pillar_id}:[/bold cyan] {cap.operational_state.value} ({cap.health_status})")
    if not cap.available:
        raise typer.Exit(code=1)


@integrations_app.command("health")
def integrations_health_cmd(
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Report aggregate health across all registered ecosystem adapters."""
    summary = UniUiDesigner().integration_registry().health_summary()
    if json_out:
        typer.echo(json.dumps(summary, indent=2))
    else:
        console.print(
            f"[bold cyan]Integrations Health:[/bold cyan] {summary['live_operational']}/{summary['total_registered']} live operational"
        )


@integrations_app.command("verify")
def integrations_verify_cmd(
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Verify all registered adapters have valid contracts and health probes."""
    caps = UniUiDesigner().integration_registry().inspect_all()
    payload = {
        "verified_adapters": len(caps),
        "live_operational": sum(1 for c in caps if c.operational),
        "pillars": {c.pillar_id: c.operational_state.value for c in caps},
    }
    if json_out:
        typer.echo(json.dumps(payload, indent=2))
    else:
        console.print(f"[bold green]✔ Verified {payload['verified_adapters']} adapters[/bold green]")


@workflow_app.command("plan")
def workflow_plan_cmd(
    contract: Path = typer.Option(..., "--contract", "-c", help="Path to UDC v1.0 JSON/YAML file"),
    governed: bool = typer.Option(False, "--governed", help="Require UniGov approval gate"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Build a deterministic P6 workflow execution plan from a UDC contract."""
    if not Path(contract).is_file():
        console.print(f"[bold red]✘ Contract not found:[/bold red] {contract}")
        raise typer.Exit(code=2)
    udc = load_contract_file(Path(contract))
    plan = UniUiDesigner().workflow_orchestrator().plan_workflow(udc, governed=governed)
    if json_out:
        typer.echo(json.dumps(plan, indent=2))
    else:
        console.print(f"[bold cyan]Workflow Plan:[/bold cyan] {len(plan['stages'])} stages (governed={governed})")


@workflow_app.command("execute")
def workflow_execute_cmd(
    contract: Path = typer.Option(..., "--contract", "-c", help="Path to UDC v1.0 JSON/YAML file"),
    output: Path = typer.Option(..., "--output", "-o", help="Output directory for generated Android project"),
    governed: bool = typer.Option(False, "--governed", help="Enforce UniGov approval gate"),
    approval_status: str = typer.Option("NOT_REQUIRED", "--approval-status", help="Explicit UniGov approval status"),
    state_dir: Optional[Path] = typer.Option(None, "--state-dir", help="Workflow state persistence directory"),
    enable_optional: bool = typer.Option(True, "--optional/--no-optional", help="Run optional ecosystem stages"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Execute P6 governed UI workflow across P2/P4 and ecosystem adapters."""
    if not Path(contract).is_file():
        console.print(f"[bold red]✘ Contract not found:[/bold red] {contract}")
        raise typer.Exit(code=2)
    udc = load_contract_file(Path(contract))
    rep = UniUiDesigner().workflow_orchestrator(state_dir=state_dir).execute_workflow(
        udc,
        Path(output),
        governed=governed,
        approval_status=approval_status,
        enable_optional=enable_optional,
    )
    if json_out:
        typer.echo(rep.model_dump_json(indent=2))
    else:
        console.print(f"[bold cyan]Workflow {rep.workflow_id}:[/bold cyan] {rep.overall_status}")
    if rep.overall_status == "BLOCKED_BY_GOVERNANCE":
        raise typer.Exit(code=1)


@workflow_app.command("status")
def workflow_status_cmd(
    workflow_id: str = typer.Option(..., "--workflow-id", "-w", help="Workflow ID"),
    state_dir: Optional[Path] = typer.Option(None, "--state-dir", help="Workflow state persistence directory"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Inspect persisted status of a P6 workflow execution."""
    rep = UniUiDesigner().workflow_orchestrator(state_dir=state_dir).load_report(workflow_id)
    if rep is None:
        console.print(f"[bold red]✘ Workflow not found:[/bold red] {workflow_id}")
        raise typer.Exit(code=2)
    if json_out:
        typer.echo(json.dumps({"workflow_id": rep.workflow_id, "overall_status": rep.overall_status, "governed": rep.governed}, indent=2))
    else:
        console.print(f"[bold cyan]{rep.workflow_id}:[/bold cyan] {rep.overall_status}")


@workflow_app.command("report")
def workflow_report_cmd(
    workflow_id: str = typer.Option(..., "--workflow-id", "-w", help="Workflow ID"),
    state_dir: Optional[Path] = typer.Option(None, "--state-dir", help="Workflow state persistence directory"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Emit full persisted P6 workflow execution report."""
    rep = UniUiDesigner().workflow_orchestrator(state_dir=state_dir).load_report(workflow_id)
    if rep is None:
        console.print(f"[bold red]✘ Workflow not found:[/bold red] {workflow_id}")
        raise typer.Exit(code=2)
    if json_out:
        typer.echo(rep.model_dump_json(indent=2))
    else:
        console.print(f"[bold cyan]{rep.workflow_id}:[/bold cyan] {rep.overall_status} ({len(rep.stages)} stages)")


__all__ = [
    "integrations_app",
    "integrations_health_cmd",
    "integrations_inspect_cmd",
    "integrations_list_cmd",
    "integrations_verify_cmd",
    "verify_android_cmd",
    "verify_app",
    "verify_env_cmd",
    "verify_visual_cmd",
    "workflow_app",
    "workflow_execute_cmd",
    "workflow_plan_cmd",
    "workflow_report_cmd",
    "workflow_status_cmd",
]
