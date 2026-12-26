from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel


logger = logging.getLogger(__name__)

sub = typer.Typer()
console = Console()


def _require_distinct_output(output: Path, *inputs: Path) -> None:
    output_path = output.resolve()
    if any(output_path == source.resolve() for source in inputs):
        raise typer.BadParameter("output path must not overwrite an input/source file")


def _find_adb_path() -> Optional[str]:
    """Locate the ADB binary from Android SDK environment variables or PATH."""
    exe_name = "adb.exe" if os.name == "nt" else "adb"
    for env_var in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        sdk_val = os.environ.get(env_var)
        if sdk_val:
            cand = Path(sdk_val) / "platform-tools" / exe_name
            if cand.exists():
                return str(cand)
    home_cand = Path.home() / "Android" / "Sdk" / "platform-tools" / exe_name
    if home_cand.exists():
        return str(home_cand)
    return shutil.which("adb")


def _list_adb_devices(adb_path: str) -> list[str]:
    """Return online ADB device serials reported by `adb devices`."""
    proc = subprocess.run([adb_path, "devices"], capture_output=True, text=True, timeout=10)
    devices: list[str] = []
    for line in proc.stdout.splitlines()[1:]:
        parts = line.strip().split()
        if len(parts) >= 2 and parts[1] == "device":
            devices.append(parts[0])
    return devices


@sub.command("research")
def research_cmd(
    path: Path = typer.Argument(Path("."), help="Target project directory to audit against latest standards."),
    topic: Optional[str] = typer.Option(None, "--topic", help="Optional focus topic for the research report."),
    online: bool = typer.Option(False, "--online", help="Query PyPI/npm registries for live latest versions."),
    no_report: bool = typer.Option(False, "--no-report", help="Print findings without writing PLANNING/RESEARCH_LATEST_STANDARDS.md."),
):
    """Scan project stack & dependencies against latest 2026 standards and deprecations."""
    from ..researcher import run_research

    res = run_research(project_root=path, topic=topic, online=online, write_report=not no_report)
    if res.get("report_path"):
        console.print(f"[bold green]Research Report Saved:[/bold green] {res['report_path']}")


@sub.command("screen-render")
def screen_render_cmd(
    screen_file: Path = typer.Argument(..., help="Path to Jetpack Compose *Screen.kt file."),
    out: Optional[Path] = typer.Option(None, "--out", "-o", help="Output .png or .jpg path."),
    theme: str = typer.Option("light", "--theme", help="Theme: light or dark."),
    device: str = typer.Option("phone", "--device", help="Form factor: phone or tablet."),
    profile: Optional[str] = typer.Option(None, "--profile", help="Viewport: compact, standard, large, landscape, tablet, or breakpoint-599/600/839/840."),
    exact: bool = typer.Option(False, "--exact", help="Deprecated: Android CLI preview rendering is unavailable."),
    engine: str = typer.Option("auto", "--engine", help="Render engine: auto, roborazzi, paparazzi, or ast (synthetic wireframe)."),
    no_daemon: bool = typer.Option(False, "--no-daemon", help="Disable Gradle daemon for clean cold runs."),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON bundle + audit telemetry."),
):
    """Render a mapped host-side Compose snapshot, or explicitly request a synthetic wireframe."""
    import json as _json
    from ..screen_renderer import render_screen_bundle

    target_out = out or (screen_file.parent / f"{screen_file.stem}_preview.png")
    _require_distinct_output(target_out, screen_file)
    try:
        bundle = render_screen_bundle(
            screen_file,
            target_out,
            theme=theme,
            device=device,
            exact=exact,
            engine=engine,
            no_daemon=no_daemon,
            write_audit=json_out,
            profile=profile,
        )
    except (RuntimeError, ValueError) as exc:
        console.print(f"[bold red]Screen render unavailable:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc
    if json_out:
        typer.echo(_json.dumps(bundle, indent=2))
    else:
        console.print(f"[bold green]Screen Rendered:[/bold green] {bundle['output_path']} ({bundle['engine']})")
        render_profile = bundle.get("profile", {})
        requested = render_profile.get("requested", {})
        if requested:
            console.print(
                f"Profile: {requested.get('name')} · {requested.get('width_dp')}×{requested.get('height_dp')} dp · "
                f"density {requested.get('density_dpi')} dpi · font scale {requested.get('font_scale')} · "
                f"adapter {render_profile.get('application_status', 'unknown')} · insets {render_profile.get('insets_status', 'unknown')}"
            )
        vq = bundle.get("visual_quality", {})
        if vq and vq.get("visual_score") is not None:
            console.print(
                f"Visual Quality: {vq.get('width_px')}×{vq.get('height_px')} px · "
                f"non_blank={vq.get('non_blank')} · luma_stddev={vq.get('luma_stddev')} · score={vq.get('visual_score')}/100"
            )
        toolchain = bundle.get("toolchain", {})
        if toolchain and toolchain.get("status") != "compatible":
            console.print(f"[yellow]Toolchain reference lane: {toolchain.get('status', 'unknown')} (informational; target project was not changed).[/yellow]")


@sub.command("screen-diff")
def screen_diff_cmd(
    reference_img: Path = typer.Argument(..., help="Reference mockup or golden PNG/JPEG."),
    actual_img: Path = typer.Argument(..., help="Actual rendered PNG/JPEG to compare (or output path when --adb is set)."),
    out: Optional[Path] = typer.Option(None, "--out", "-o", help="Output diff heatmap PNG path."),
    adb: bool = typer.Option(False, "--adb", help="Capture live ADB screencap into actual_img before diffing."),
    serial: Optional[str] = typer.Option(None, "--serial", help="ADB device serial (required when multiple devices are online)."),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON diff telemetry."),
):
    """Compare a mockup/golden image against a rendered Compose PNG or live ADB screencap."""
    import json as _json
    from ..screen_renderer import diff_screen_images

    diff_target = out or (actual_img.parent / f"{actual_img.stem}_diff.png")
    _require_distinct_output(actual_img, reference_img)
    _require_distinct_output(diff_target, reference_img, actual_img)

    if adb:
        adb_path = _find_adb_path()
        if not adb_path:
            console.print("[red]ADB binary not found.[/red]")
            raise typer.Exit(code=1)
        devices = _list_adb_devices(adb_path)
        if serial:
            if serial not in devices:
                console.print(f"[red]ADB device {serial!r} is not online.[/red]")
                raise typer.Exit(code=1)
            target_serial = serial
        elif len(devices) == 1:
            target_serial = devices[0]
        elif len(devices) > 1:
            console.print("[red]Multiple ADB devices are online; pass --serial.[/red]")
            raise typer.Exit(code=1)
        else:
            console.print("[red]No online ADB device found.[/red]")
            raise typer.Exit(code=1)
        proc = subprocess.run([adb_path, "-s", target_serial, "exec-out", "screencap", "-p"], capture_output=True, timeout=20)
        if proc.returncode != 0 or not proc.stdout:
            console.print("[red]ADB screencap failed.[/red]")
            raise typer.Exit(code=1)
        actual_img.parent.mkdir(parents=True, exist_ok=True)
        actual_img.write_bytes(proc.stdout)

    res = diff_screen_images(reference_img, actual_img, diff_out_path=diff_target)
    if json_out:
        typer.echo(_json.dumps(res, indent=2))
    else:
        color = "green" if res["passed"] else "yellow"
        console.print(f"[bold {color}]Visual Match:[/bold {color}] {res['match_percent']}% | Heatmap: {res['diff_image']}")


@sub.command("screen-setup")
def screen_setup_cmd(
    project_root: Path = typer.Argument(Path("."), help="Path to Android Gradle project root."),
    engine: str = typer.Option("roborazzi", "--engine", help="Screenshot engine to configure: roborazzi or paparazzi."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Preview changes without modifying files."),
):
    """Configure Roborazzi or Paparazzi screenshot testing in an Android project."""
    from ..screen_renderer import setup_screenshot_engine

    res = setup_screenshot_engine(project_root, engine=engine, write=not dry_run)
    console.print(f"[bold green]Screen Setup ({res['engine']}):[/bold green] {len(res['changed_files'])} file(s) {'planned' if dry_run else 'updated'}")
    for f in res["changed_files"]:
        console.print(f"  • {f}")


@sub.command("screen-verify")
def screen_verify_cmd(
    target: Path = typer.Argument(Path("."), help="Android project root or *Screen.kt file."),
    engine: str = typer.Option("auto", "--engine", help="Verification engine: auto, roborazzi, or paparazzi."),
    json_out: bool = typer.Option(False, "--json", help="Emit structured JSON verification output."),
):
    """Run Roborazzi or Paparazzi visual regression verification."""
    import json as _json
    from ..screen_renderer import verify_screen_snapshots

    res = verify_screen_snapshots(target, engine=engine)
    if json_out:
        typer.echo(_json.dumps(res, indent=2))
        if not res["ok"]:
            raise typer.Exit(code=1)
        return
    if res["ok"]:
        console.print(f"[bold green]✓ {res['engine'].title()} Verify Passed[/bold green] ({len(res['snapshots'])} snapshots)")
    else:
        console.print(f"[bold red]✗ {res['engine'].title()} Verify Failed:[/bold red] {res['message']}")
        raise typer.Exit(code=1)


@sub.command("keygen")
def keygen_cmd(
    principal_id: str = typer.Option("shoeb_ahmad", "--principal", help="Human principal identifier"),
    principal_role: str = typer.Option("founder", "--role", help="Authorized human approver role"),
    key_id: str = typer.Option("founder-ed25519-2026-01", "--key-id", help="Principal key identifier"),
    issuer_id: str = typer.Option("unigov-local-founder-issuer", "--issuer-id", help="Trusted issuer identifier"),
    issuer_key_id: str = typer.Option("issuer-ed25519-2026-01", "--issuer-key-id", help="Issuer key identifier"),
    key_dir: Optional[Path] = typer.Option(None, "--key-dir", help="Outside-repo directory for encrypted PKCS#8 keys"),
    registry: Optional[Path] = typer.Option(None, "--registry", help="Trusted public-key registry JSON path"),
):
    """Generate passphrase-encrypted Ed25519 keys on an interactive TTY and register public keys."""
    from ..operator_cli import OperatorCliError, run_operator_keygen

    try:
        res = run_operator_keygen(
            principal_id=principal_id,
            principal_role=principal_role,
            key_id=key_id,
            issuer_id=issuer_id,
            issuer_key_id=issuer_key_id,
            key_dir=key_dir,
            registry_path=registry,
            enforce_tty=True,
        )
    except (OperatorCliError, Exception) as exc:
        console.print(f"[bold red]✗ Keygen blocked:[/bold red] {exc}")
        raise typer.Exit(code=1)

    console.print(
        Panel(
            f"[bold]Principal:[/bold] {res['principal_id']} ({res['principal_role']})\n"
            f"[bold]Principal Key ID:[/bold] {res['key_id']}\n"
            f"[bold]Principal Fingerprint (SHA-256):[/bold] {res['principal_fingerprint_sha256']}\n"
            f"[bold]Issuer Key ID:[/bold] {res['issuer_key_id']}\n"
            f"[bold]Issuer Fingerprint (SHA-256):[/bold] {res['issuer_fingerprint_sha256']}\n"
            f"[bold]Registry:[/bold] {res['registry_path']}",
            title="✓ Ed25519 Keys Generated & Registered",
            border_style="green",
        )
    )


@sub.command("approve")
def approve_cmd(
    approval_request_id: str = typer.Argument(..., help="Pending approval request ID (e.g. apr-70d8215842f049)"),
    db: Path = typer.Option(Path(".unigov/state.db"), "--db", help="UniGov SQLite database path"),
    key_id: str = typer.Option("founder-ed25519-2026-01", "--key-id", help="Registered principal key ID"),
    issuer_id: str = typer.Option("unigov-local-founder-issuer", "--issuer-id", help="Registered issuer ID"),
    issuer_key_id: str = typer.Option("issuer-ed25519-2026-01", "--issuer-key-id", help="Registered issuer key ID"),
    key_dir: Optional[Path] = typer.Option(None, "--key-dir", help="Encrypted PKCS#8 key directory"),
    registry: Optional[Path] = typer.Option(None, "--registry", help="Trusted public-key registry JSON path"),
    reason: str = typer.Option("", "--reason", help="Optional approval/rejection reason"),
    reject: bool = typer.Option(False, "--reject", help="Explicitly reject instead of approve"),
):
    """Interactively authenticate on /dev/tty and cryptographically sign a pending UniGov approval."""
    from ..operator_cli import OperatorCliError, run_operator_approve

    try:
        res = run_operator_approve(
            approval_request_id=approval_request_id,
            db_path=db,
            key_id=key_id,
            issuer_id=issuer_id,
            issuer_key_id=issuer_key_id,
            key_dir=key_dir,
            registry_path=registry,
            reason=reason,
            approved=not reject,
            enforce_tty=True,
        )
    except (OperatorCliError, Exception) as exc:
        console.print(f"[bold red]✗ Approval failed closed:[/bold red] {exc}")
        raise typer.Exit(code=1)

    console.print(
        Panel(
            f"[bold]Approval ID:[/bold] {res['approval_request_id']}\n"
            f"[bold]Operation:[/bold] {res['operation_id']}\n"
            f"[bold]Status:[/bold] {res['human_status']}\n"
            f"[bold]Credential ID:[/bold] {res['credential_id']}\n"
            f"[bold]Key ID:[/bold] {res['key_id']}\n"
            f"[bold]Decided At:[/bold] {res['decided_at']}",
            title="✓ Cryptographic Human Approval Recorded",
            border_style="green",
        )
    )


@sub.command("invoke")
def invoke_cmd(
    capability_id: str = typer.Argument(..., help="Capability ID to invoke via the unified contract"),
    input_json: str = typer.Option("{}", "--input-json", help="JSON object of capability parameters"),
    project_path: Path = typer.Option(Path("."), "--project", help="Project root path"),
    actor_id: str = typer.Option("cli-operator", "--actor-id", help="Caller actor ID"),
    principal_type: str = typer.Option("SERVICE_AUTHENTICATED", "--principal-type", help="Claimed principal type"),
    task_id: Optional[str] = typer.Option(None, "--task-id", help="Optional task ID"),
    context_query: Optional[str] = typer.Option(None, "--context-query", help="Optional MA-05 context query"),
    idempotency_key: Optional[str] = typer.Option(None, "--idempotency-key", help="Optional idempotency key"),
    timeout: float = typer.Option(30.0, "--timeout", help="Execution timeout in seconds"),
    json_out: bool = typer.Option(False, "--json", help="Emit full InvocationResult JSON"),
):
    """Invoke a UniGov capability through the Unified Invocation Contract (UF-MA-07)."""
    from ..unified_invocation import CLIInvocationAdapter, PrincipalType, build_default_dispatcher

    try:
        params = json.loads(input_json)
        if not isinstance(params, dict):
            raise ValueError("--input-json must decode to a JSON object.")
        p_type = PrincipalType(principal_type)
    except Exception as exc:
        typer.echo(json.dumps({"status": "FAILED", "error": str(exc)}) if json_out else f"Invalid input: {exc}")
        raise typer.Exit(code=1)

    dispatcher = build_default_dispatcher(project_path.resolve())
    adapter = CLIInvocationAdapter(dispatcher)
    res = adapter.invoke(
        capability_id=capability_id,
        parameters=params,
        actor_id=actor_id,
        principal_type=p_type,
        task_id=task_id,
        context_query=context_query,
        idempotency_key=idempotency_key,
        timeout_seconds=timeout,
    )
    if json_out:
        typer.echo(res.model_dump_json(indent=2))
    else:
        typer.echo(f"[{res.status.value}] {res.capability_id} (invocation_id={res.invocation_id}, exit={res.exit_code})")
        if res.output:
            typer.echo(json.dumps(res.output, indent=2, default=str))
        if res.error:
            typer.echo(f"Error [{res.error.code}]: {res.error.message}")
    if res.exit_code != 0:
        raise typer.Exit(code=res.exit_code)


@sub.command("screen-live")
def screen_live_cmd(
    screen_file: Path = typer.Argument(..., help="Path to Jetpack Compose *Screen.kt file."),
    out: Optional[Path] = typer.Option(None, "--out", "-o", help="Output interactive HTML5 simulator path."),
    serve: bool = typer.Option(False, "--serve", help="Start hot-reload local preview server."),
    port: int = typer.Option(8765, "--port", help="Port for --serve hot-reload server."),
):
    """Generate an interactive HTML5 Phone/Tablet simulator for a Compose Screen.kt."""
    from ..screen_renderer import render_interactive_preview, serve_interactive_preview

    target_out = out or (screen_file.parent / f"{screen_file.stem}_studio.html")
    _require_distinct_output(target_out, screen_file)
    if serve:
        serve_interactive_preview(screen_file, target_out, port=port)
    else:
        saved = render_interactive_preview(screen_file, target_out, watch=False)
        console.print(f"[bold green]Interactive Simulator Ready:[/bold green] {saved}")


try:
    import sys
    skills_src = str(Path(__file__).resolve().parents[3] / "uniskill" / "src")
    if Path(skills_src).exists() and skills_src not in sys.path:
        sys.path.insert(0, skills_src)
    from uniskill.cli import app as skill_app
    sub.add_typer(skill_app, name="skill", help="Antigravity Sovereign Skill Manager: Audit, Evaluate, Upgrade, and Forge skills.")
except (ImportError, OSError, RuntimeError) as exc:
    logger.debug("Optional uniskill CLI subcommand not mounted: %s", exc)

def register(app: typer.Typer, _console: Console | None = None) -> None:
    app.registered_commands.extend(sub.registered_commands)
    app.registered_groups.extend(sub.registered_groups)
