"""UniForge CLI commands: Screen preview/diff/verify, Quality/UniReview, Audit, Wiring, Handoff & Resume."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import List, Optional

import typer
from rich.console import Console


def _require_distinct_output(output: Path, *inputs: Path) -> None:
    output_path = output.resolve()
    if any(output_path == source.resolve() for source in inputs):
        raise typer.BadParameter("output path must not overwrite an input/source file")


def register_review_and_screen(app: typer.Typer, console: Console) -> None:
    """Register screen rendering, review/unireview, firebase/web/visual audits, and handoff/resume."""

    @app.command("screen-render")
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
    ) -> None:
        """Render a mapped host-side Compose snapshot, or explicitly request a synthetic wireframe."""
        from unigov.screen_renderer import render_screen_bundle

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
            typer.echo(json.dumps(bundle, indent=2))
        else:
            console.print(f"[bold green]✓ Screen Rendered:[/bold green] {bundle['output_path']} ({bundle['engine']})")
            render_profile = bundle.get("profile", {})
            requested = render_profile.get("requested", {})
            if requested:
                console.print(
                    f"Profile: {requested.get('name')} · {requested.get('width_dp')}×{requested.get('height_dp')} dp · "
                    f"density {requested.get('density_dpi')} dpi · font scale {requested.get('font_scale')} · "
                    f"adapter {render_profile.get('application_status', 'unknown')} · insets {render_profile.get('insets_status', 'unknown')}"
                )
            toolchain = bundle.get("toolchain", {})
            if toolchain and toolchain.get("status") != "compatible":
                console.print(f"[yellow]Toolchain reference lane: {toolchain.get('status', 'unknown')} (informational; target project was not changed).[/yellow]")

    @app.command("screen-diff")
    def screen_diff_cmd(
        reference_img: Path = typer.Argument(..., help="Reference mockup or golden PNG/JPEG."),
        actual_img: Path = typer.Argument(..., help="Actual rendered PNG/JPEG to compare."),
        out: Optional[Path] = typer.Option(None, "--out", "-o", help="Output diff heatmap PNG path."),
        adb: bool = typer.Option(False, "--adb", help="Capture live ADB screencap into actual_img before diffing."),
        serial: Optional[str] = typer.Option(None, "--serial", help="ADB device serial (required when multiple devices are online)."),
        json_out: bool = typer.Option(False, "--json", help="Emit structured JSON diff telemetry."),
    ) -> None:
        """Compare a mockup/golden image against a Compose PNG or optional live ADB capture."""
        from unigov.screen_renderer import diff_screen_images

        diff_target = out or (actual_img.parent / f"{actual_img.stem}_diff.png")
        _require_distinct_output(actual_img, reference_img)
        _require_distinct_output(diff_target, reference_img, actual_img)
        if adb:
            from uniforge.android_engine import AndroidEngine

            android = AndroidEngine()
            adb_path = android.detect_toolchain().adb_path
            devices = android.adb_devices()
            if not adb_path:
                console.print("[red]ADB binary not found.[/red]")
                raise typer.Exit(code=1)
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
            proc = subprocess.run(
                [adb_path, "-s", target_serial, "exec-out", "screencap", "-p"], capture_output=True, timeout=20
            )
            if proc.returncode != 0 or not proc.stdout:
                console.print("[red]ADB screencap failed.[/red]")
                raise typer.Exit(code=1)
            actual_img.parent.mkdir(parents=True, exist_ok=True)
            actual_img.write_bytes(proc.stdout)

        res = diff_screen_images(reference_img, actual_img, diff_out_path=diff_target)
        if json_out:
            typer.echo(json.dumps(res, indent=2))
        else:
            color = "green" if res["passed"] else "yellow"
            console.print(f"[bold {color}]✓ Visual Match:[/bold {color}] {res['match_percent']}% | Heatmap: {res['diff_image']}")

    @app.command("screen-setup")
    def screen_setup_cmd(
        project_root: Path = typer.Argument(Path("."), help="Path to Android Gradle project root."),
        engine: str = typer.Option("roborazzi", "--engine", help="Screenshot engine to configure: roborazzi or paparazzi."),
        dry_run: bool = typer.Option(False, "--dry-run", help="Preview changes without modifying files."),
    ) -> None:
        """Configure Roborazzi or Paparazzi screenshot testing in an Android project."""
        from unigov.screen_renderer import setup_screenshot_engine

        res = setup_screenshot_engine(project_root, engine=engine, write=not dry_run)
        console.print(
            f"[bold green]✓ Screen Setup ({res['engine']}):[/bold green] {len(res['changed_files'])} file(s) "
            f"{'planned' if dry_run else 'updated'}"
        )
        for f in res["changed_files"]:
            console.print(f"  • {f}")

    @app.command("screen-verify")
    def screen_verify_cmd(
        target: Path = typer.Argument(Path("."), help="Android project root or *Screen.kt file."),
        engine: str = typer.Option("auto", "--engine", help="Verification engine: auto, roborazzi, or paparazzi."),
        json_out: bool = typer.Option(False, "--json", help="Emit structured JSON verification output."),
    ) -> None:
        """Run Roborazzi or Paparazzi visual regression verification."""
        from unigov.screen_renderer import verify_screen_snapshots

        res = verify_screen_snapshots(target, engine=engine)
        if json_out:
            typer.echo(json.dumps(res, indent=2))
            if not res["ok"]:
                raise typer.Exit(code=1)
            return
        if res["ok"]:
            console.print(f"[bold green]✓ {res['engine'].title()} Verify Passed[/bold green] ({len(res['snapshots'])} snapshots)")
        else:
            console.print(f"[bold red]✗ {res['engine'].title()} Verify Failed:[/bold red] {res['message']}")
            raise typer.Exit(code=1)

    @app.command("screen-live")
    def screen_live_cmd(
        screen_file: Path = typer.Argument(..., help="Path to Jetpack Compose *Screen.kt file."),
        out: Optional[Path] = typer.Option(None, "--out", "-o", help="Output interactive HTML5 simulator path."),
        serve: bool = typer.Option(False, "--serve", help="Start hot-reload local preview server."),
        port: int = typer.Option(8765, "--port", help="Port for --serve hot-reload server."),
    ) -> None:
        """Generate an interactive HTML5 Phone/Tablet simulator for a Compose Screen.kt."""
        from unigov.screen_renderer import render_interactive_preview, serve_interactive_preview

        target_out = out or (screen_file.parent / f"{screen_file.stem}_studio.html")
        _require_distinct_output(target_out, screen_file)
        if serve:
            serve_interactive_preview(screen_file, target_out, port=port)
        else:
            saved = render_interactive_preview(screen_file, target_out, watch=False)
            console.print(f"[bold green]✓ Interactive Simulator Ready:[/bold green] {saved}")

    @app.command("review")
    def review_cmd(
        repo: Path = typer.Option(Path("."), "--repo", "-r", help="Target repository to review & rate (1-10)"),
        target: float = typer.Option(9.5, "--target", "-t", help="Target quality rating (default: 9.5)"),
        max_iters: int = typer.Option(5, "--max-iters", "-m", help="Maximum review/fix loop iterations"),
        auto_fix: bool = typer.Option(True, "--auto-fix/--no-fix", help="Automatically fix detected issues in loop"),
        json_out: bool = typer.Option(False, "--json", help="Output JSON review loop report"),
    ) -> None:
        """Self-review code (1-10 rating) and loop auto-fixes until 9.5-10 rating is achieved."""
        from uniforge.review_engine import QualityReviewEngine

        res = QualityReviewEngine().run_review_loop(
            repo_root=repo.resolve(), target_score=target, max_iterations=max_iters, auto_fix=auto_fix
        )
        if json_out:
            typer.echo(res.model_dump_json(indent=2))
            if not res.achieved:
                raise typer.Exit(code=1)
            return

        color = "green" if res.achieved else "yellow"
        console.print(
            f"[bold {color}]UniForge Quality Review: {res.final_score}/10.0[/bold {color}] "
            f"(target >= {res.target_score}, iterations={res.iterations_run}, fixes={len(res.fixes_applied)})"
        )
        for fx in res.fixes_applied:
            console.print(f"  [cyan]• Fixed:[/cyan] {fx}")
        if res.history and res.history[-1].issues:
            console.print("[bold]Remaining Issues:[/bold]")
            for iss in res.history[-1].issues[:15]:
                console.print(f"  [{iss.rule_id}] (-{iss.penalty}) {iss.file_path}: {iss.message}")
        if not res.achieved:
            raise typer.Exit(code=1)

    @app.command("unireview")
    def unireview_cmd(
        targets: Optional[List[Path]] = typer.Argument(None, help="Source file(s) or repository root to review"),
        changed: bool = typer.Option(False, "--changed", help="Review git-modified and untracked files in current repo"),
        plan: bool = typer.Option(False, "--plan", help="Emit UR-04 remediation plan for a file without editing"),
        apply: bool = typer.Option(False, "--apply", help="Run UR-04 remediation + UR-05 certification on a file"),
        approve: bool = typer.Option(False, "--approve", help="Explicit approval required for --apply mutations"),
        test_cmd: Optional[str] = typer.Option(None, "--test-cmd", help="Optional test command for UR-05 certification"),
        fail_on_critical: bool = typer.Option(False, "--fail-on-critical", help="Exit 1 if any CRITICAL/HIGH findings exist"),
        min_uqi: Optional[float] = typer.Option(None, "--min-uqi", help="Exit 1 if score/UQI is below this threshold"),
        clean_room: bool = typer.Option(False, "--clean-room", help="Fail if any CRITICAL/HIGH or boundary axioms remain"),
        json_out: bool = typer.Option(False, "--json", help="Output structured JSON report"),
    ) -> None:
        """Run UniReview (UR-01..UR-05) 10-dimension quality, UQI, remediation & certification."""
        from unireview.engine import SUPPORTED_EXTENSIONS, UniReviewEngine
        from unireview.remediate import build_remediation_plan, remediate_and_certify

        engine = UniReviewEngine()
        target_list: List[Path] = list(targets) if targets else []

        if changed:
            root = target_list[0].resolve() if target_list and target_list[0].is_dir() else Path.cwd().resolve()
            proc = subprocess.run(["git", "status", "--porcelain"], cwd=str(root), capture_output=True, text=True, timeout=15, check=False)
            changed_files: List[Path] = []
            for raw_line in proc.stdout.splitlines():
                if len(raw_line) < 4:
                    continue
                rel = raw_line[3:].strip().split(" -> ")[-1].strip('"')
                raw_cand = root / rel
                if raw_cand.is_symlink():
                    continue
                cand = raw_cand.resolve()
                if cand.is_relative_to(root) and cand.is_file() and cand.suffix.lower() in SUPPORTED_EXTENSIONS:
                    changed_files.append(cand)
            if not changed_files:
                typer.echo("[]") if json_out else console.print("[bold yellow]UniReview:[/bold yellow] No git-changed supported files found.")
                return
            target_list = changed_files

        if not target_list:
            target_list = [Path(".")]

        if len(target_list) > 1 or (len(target_list) == 1 and target_list[0].resolve().is_file()):
            resolved_files = [p.resolve() for p in target_list]
            if len(resolved_files) == 1:
                resolved = resolved_files[0]
                if apply:
                    cert = remediate_and_certify(resolved, approved=approve, test_cmd=test_cmd)
                    typer.echo(cert.model_dump_json(indent=2)) if json_out else console.print(
                        f"[bold cyan]UniReview UR-04/05:[/bold cyan] {cert.file_path} -> {cert.status} ({cert.initial_score} -> {cert.final_score}, certified={cert.certified})"
                    )
                    return
                report = engine.review_file(resolved)
                if plan:
                    rem_plan = build_remediation_plan(report)
                    typer.echo(rem_plan.model_dump_json(indent=2)) if json_out else console.print(
                        f"[bold cyan]UR-04 Plan:[/bold cyan] {rem_plan.file_path} ({len(rem_plan.actions)} actions)"
                    )
                    return
                if json_out:
                    typer.echo(report.model_dump_json(indent=2))
                else:
                    console.print(
                        f"[bold cyan]UniReview File:[/bold cyan] {report.file_path} -> "
                        f"[bold]{report.overall_score}/10.0[/bold] (confidence={report.review_confidence}, stop={report.stop_recommended})"
                    )
                    for f in report.findings[:10]:
                        console.print(f"  [{f.severity}] [{f.rule_id}] L{f.line or '-'}: {f.message}")
                has_crit = any(f.severity in {"CRITICAL", "HIGH"} for f in report.findings)
                if (fail_on_critical and has_crit) or (min_uqi is not None and report.overall_score < min_uqi):
                    raise typer.Exit(code=1)
                return

            reports = [engine.review_file(f) for f in resolved_files if f.is_file()]
            if json_out:
                typer.echo(json.dumps([r.model_dump(mode="json") for r in reports], indent=2))
            else:
                for r in reports:
                    console.print(f"[bold cyan]UniReview File:[/bold cyan] {r.file_path} -> [bold]{r.overall_score}/10.0[/bold]")
            has_crit = any(f.severity in {"CRITICAL", "HIGH"} for r in reports for f in r.findings)
            below_min = min_uqi is not None and any(r.overall_score < min_uqi for r in reports)
            if (fail_on_critical and has_crit) or below_min:
                raise typer.Exit(code=1)
            return

        repo_report = engine.review_repo(target_list[0].resolve())
        if json_out:
            typer.echo(repo_report.model_dump_json(indent=2))
        else:
            console.print(
                f"[bold cyan]UniReview Repository UQI:[/bold cyan] {repo_report.repository_uqi}/10.0 "
                f"(files={repo_report.files_reviewed}, has_tests={repo_report.has_tests}, boundary_axioms={len(repo_report.boundary_axioms)})"
            )
        if min_uqi is not None and repo_report.repository_uqi < min_uqi:
            raise typer.Exit(code=1)
        if clean_room and (any(f.severity in {"CRITICAL", "HIGH"} for r in repo_report.file_reports for f in r.findings) or repo_report.stop_recommended):
            raise typer.Exit(code=1)

    @app.command("audit-firebase")
    def audit_firebase_cmd(
        repo: Path = typer.Argument(Path("."), help="Firebase/Android/Web repository root"),
        live: bool = typer.Option(False, "--live", help="Verify live Firestore store ownerUid and active members"),
        store_id: str = typer.Option("UNIRETAIL-01", "--store-id", help="Store ID to check when --live is enabled"),
        json_out: bool = typer.Option(False, "--json", help="Output structured JSON report"),
    ) -> None:
        """Audit Firestore rules, indexes, project IDs, and source collection parity."""
        from uniforge.firebase_audit import audit_firebase_project

        report = audit_firebase_project(repo, check_live=live, store_id=store_id)
        if json_out:
            typer.echo(report.model_dump_json(indent=2))
        else:
            status_tag = "[bold green]PASS[/bold green]" if report.passed else "[bold red]FAIL[/bold red]"
            console.print(f"[bold cyan]UniForge Firebase Audit:[/bold cyan] {status_tag} (projects={report.project_ids or ['none']})")
        if not report.passed:
            raise typer.Exit(code=1)

    @app.command("record-commit")
    def record_commit_cmd(
        root: Path = typer.Option(Path("."), "--root", "-r", help="Git repository root"),
        ref: str = typer.Option("HEAD", "--ref", help="Git commit reference"),
        reason: str = typer.Option("", "--reason", help="Optional explicit reason override"),
        json_out: bool = typer.Option(False, "--json", help="Output structured JSON"),
    ) -> None:
        """Record a git commit's changed files and reason into `.unigov/change_log.jsonl` and UniMemory."""
        from uniforge.change_tracker import record_git_commit

        res = record_git_commit(root, commit_ref=ref, reason_override=reason)
        typer.echo(json.dumps(res, indent=2)) if json_out else console.print(
            f"[bold green]✓ Recorded Commit:[/bold green] {res.get('commit_sha', '')[:8]} ({res.get('files_count', 0)} files)"
        )

    @app.command("wiring-map")
    def wiring_map_cmd(
        root: Path = typer.Option(Path("."), "--root", "-r", help="Kotlin/Android repository root"),
        json_out: bool = typer.Option(False, "--json", help="Output structured JSON"),
    ) -> None:
        """Extract Screen -> ViewModel -> Repository -> DAO -> Entity -> Firestore wiring graph."""
        from uniforge.kotlin_wiring import build_kotlin_wiring_graph

        graph = build_kotlin_wiring_graph(root, write_output=True)
        if json_out:
            typer.echo(json.dumps(graph, indent=2))
        else:
            c = graph["counts"]
            console.print(
                f"[bold cyan]UniForge Kotlin Wiring Map:[/bold cyan] files={c['kotlin_files']}, screens={c['screens']}"
            )

    @app.command("handoff")
    def antigravity_handoff_cmd(
        repo: Path = typer.Option(Path("."), "--repo", "-r", help="Target repository directory"),
        task_id: Optional[str] = typer.Option(None, "--task-id", "-t", help="Specific task ID"),
        json_out: bool = typer.Option(False, "--json", help="Emit structured JSON handoff packet"),
    ) -> None:
        """Generate a governed Antigravity task-handoff packet uniting all 9 UniForge pillars."""
        from uniforge.task_engine import TaskEngine

        packet = TaskEngine(repo.resolve()).prepare_antigravity_handoff(task_id=task_id)
        if json_out:
            typer.echo(json.dumps(packet, indent=2, default=str))
        elif packet.get("ok"):
            console.print(f"[bold green]✓ Antigravity Handoff Ready:[/bold green] {packet['task']['task_id']} ({packet['task']['title']})")
        else:
            console.print(f"[yellow]{packet.get('error', 'No task available')}[/yellow]")

    @app.command("ingest-repo")
    def ingest_repo_cmd(
        repo_source: str = typer.Argument(..., help="External Git URL or local repository directory path"),
        project_root: Path = typer.Option(Path("."), "--project", "-p", help="Active project root"),
        no_rag_sync: bool = typer.Option(False, "--no-rag-sync", help="Skip UniMemory Planning RAG sync"),
        json_out: bool = typer.Option(False, "--json", help="Emit structured JSON output"),
    ) -> None:
        """Dissect an external/local repository file-by-file and sync its anatomy into Planning RAG."""
        from uniforge.repo_anatomy import ingest_repo_anatomy

        res = ingest_repo_anatomy(repo_source, project_root=project_root, sync_rag=not no_rag_sync)
        if json_out:
            typer.echo(json.dumps(res, indent=2, default=str))
            return
        console.print(f"[bold green]✓ Repo Anatomy Ingested:[/bold green] {res['repo_name']} ({res['total_files']} files)")

    @app.command("resume")
    def resume_cmd(
        project_root: Path = typer.Option(Path("."), "--project-root", "-r", help="Target project root"),
        json_out: bool = typer.Option(False, "--json", help="Emit structured JSON resume packet"),
    ) -> None:
        """Analyze the last interrupted task checkpoint & workspace state to resume cleanly."""
        from uniforge.resume import analyze_and_resume

        packet = analyze_and_resume(project_root)
        if json_out:
            typer.echo(json.dumps(packet, indent=2, default=str))
        elif packet.get("ambiguous"):
            console.print(f"[bold red]⛔ Safe Stop ({packet['status']}):[/bold red] {packet.get('recommended_next_action')}")
        elif packet.get("has_active_checkpoint"):
            console.print(f"[bold cyan]⟳ Resume Target:[/bold cyan] {packet['task_id']} -> {packet['resume_from_step']}")
        else:
            console.print(f"[green]{packet.get('recommended_next_action')}[/green]")
        if packet.get("ambiguous"):
            raise typer.Exit(code=2)

    @app.command(name="visual-audit")
    def visual_audit(
        serial: Optional[str] = typer.Option(None, "--serial", "-s", help="ADB device serial"),
        component: Optional[str] = typer.Option(None, "--component", "-c", help="Optional Android component to launch"),
        out_dir: Path = typer.Option(Path(".uniforge_previews"), "--out-dir", "-o", help="Output directory"),
        json_out: bool = typer.Option(False, "--json", help="Emit JSON audit report"),
    ) -> None:
        """Capture live ADB screenshot + UIAutomator hierarchy and audit touch targets, clipping, and overlaps."""
        from uniforge.ui_designer.autonomous.visual_feedback import audit_live_device_screen

        try:
            report = audit_live_device_screen(out_dir, adb_serial=serial, component=component)
        except (RuntimeError, subprocess.SubprocessError, OSError) as exc:
            console.print_json(data={"passed": False, "error": str(exc)}) if json_out else console.print(f"[red]Visual audit failed:[/red] {exc}")
            raise typer.Exit(code=1)

        if json_out:
            console.print_json(data=report)
        else:
            status = "[green]PASS[/green]" if report["passed"] else "[red]FAIL[/red]"
            console.print(f"Visual Audit ({report['device_serial']}): {status} | Findings: {report['finding_count']}")
        if not report["passed"]:
            raise typer.Exit(code=1)

    @app.command(name="web-audit")
    def web_audit(
        web_dir: Path = typer.Option(Path("web"), "--dir", "-d", help="Web project directory (with package.json)"),
        url: Optional[str] = typer.Option(None, "--url", "-u", help="Optional running base URL"),
        routes: Optional[str] = typer.Option(None, "--routes", "-r", help="Comma-separated routes"),
        out_dir: Path = typer.Option(Path(".uniforge_previews/web"), "--out-dir", "-o", help="Screenshot output dir"),
        json_out: bool = typer.Option(False, "--json", help="Emit JSON audit report"),
    ) -> None:
        """Audit a Next.js/Web project via tsc/lint, SSR HTML checks, and headless browser viewports."""
        from uniforge.web_audit import run_web_project_audit

        route_list = [r.strip() for r in routes.split(",") if r.strip()] if routes else None
        report = run_web_project_audit(web_dir, url=url, routes=route_list, out_dir=out_dir)
        if json_out:
            console.print_json(data=report)
        else:
            status = "[green]PASS[/green]" if report["passed"] else "[red]FAIL[/red]"
            console.print(f"Web Audit ({report['web_dir']}): {status} | Routes: {report['routes_checked']}")
        if not report["passed"]:
            raise typer.Exit(code=1)
