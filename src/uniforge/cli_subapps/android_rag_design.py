"""Modular UniForge CLI sub-apps extracted from uniforge.cli."""

import json
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console

console = Console()

android_app = typer.Typer(
    name="android",
    help="AndroidEngine: Toolchain check, Android 15/16 compliance, Gradle build/test & ADB QA",
    no_args_is_help=True,
)
design_app = typer.Typer(
    name="design",
    help="DesignEngine & Learning Engine: Context-driven UI/UX compiler, WCAG audit & online learner",
    no_args_is_help=True,
)
invent_app = typer.Typer(
    name="invent",
    help="Research & Invention Engine: Live arXiv/OpenAlex research & feasibility-gated invention specs",
    no_args_is_help=True,
)
rag_app = typer.Typer(
    help="UF-RAG-01: Unified Evidence Intelligence & Live Code RAG",
    no_args_is_help=True,
)

@android_app.command("doctor")
def android_doctor(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Android project path"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Inspect JDK 21/17, Android SDK, ADB, and Gradle wrapper readiness."""
    from uniforge.android_engine import AndroidEngine

    info = AndroidEngine().detect_toolchain(repo.resolve())
    if json_out:
        typer.echo(info.model_dump_json(indent=2))
        if not info.ready:
            raise typer.Exit(code=1)
        return
    status = "[green]READY[/green]" if info.ready else "[red]MISSING_TOOLS[/red]"
    console.print(f"Android Toolchain: {status}")
    console.print(f"  JAVA_HOME:    {info.java_home} ({info.java_version})")
    console.print(f"  ANDROID_HOME: {info.android_home}")
    console.print(f"  ADB:          {info.adb_path}")
    console.print(f"  Gradlew:      {info.gradlew_path}")
    if not info.ready:
        raise typer.Exit(code=1)


@android_app.command("check")
def android_check(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Android project path"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Run static Android 15/16, Room migration, Law-000 & ACC-001 compliance gate."""
    from uniforge.android_engine import AndroidEngine

    report = AndroidEngine().check_compliance(repo.resolve())
    if json_out:
        typer.echo(report.model_dump_json(indent=2))
        if not report.passed:
            raise typer.Exit(code=1)
        return
    if report.passed:
        console.print(
            f"[bold green]✓ Android Compliance Passed[/bold green] "
            f"(compileSdk={report.compile_sdk}, targetSdk={report.target_sdk}, warnings={len(report.violations)})"
        )
    else:
        console.print(f"[bold red]✗ Android Compliance Failed ({len(report.violations)} issue(s)):[/bold red]")
        for v in report.violations:
            console.print(f"  [{v.severity}] {v.rule_id} {v.file_path}: {v.message}")
        raise typer.Exit(code=1)


@android_app.command("build")
def android_build(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Android project path"),
    task: str = typer.Option(":app:testDebugUnitTest", "--task", "-t", help="Gradle task (e.g. :app:assembleDebug)"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Run Gradle build/test with auto-detected JDK/SDK and structured error parsing."""
    from uniforge.android_engine import AndroidEngine

    report = AndroidEngine().run_gradle(repo.resolve(), task=task)
    if json_out:
        typer.echo(report.model_dump_json(indent=2))
        if not report.passed:
            raise typer.Exit(code=1)
        return
    if report.passed:
        console.print(f"[bold green]✓ Gradle {task} PASSED[/bold green] in {report.duration_sec}s")
        if report.apk_path:
            console.print(f"  APK: {report.apk_path}")
    else:
        console.print(f"[bold red]✗ Gradle {task} FAILED[/bold red] ({len(report.errors)} parsed error(s)):")
        for err in report.errors:
            console.print(f"  [{err.category}] {err.file_path or ''}:{err.line or ''} — {err.message}")
        raise typer.Exit(code=1)


@android_app.command("qa")
def android_qa(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Android project path"),
    package: str = typer.Option("com.uniledger.app", "--package", "-p", help="Android applicationId"),
    apk: Optional[Path] = typer.Option(None, "--apk", help="Path to APK (defaults to app/build/outputs/apk/debug/app-debug.apk)"),
    screenshot: Optional[Path] = typer.Option(None, "--screenshot", help="Save live screencap + run uiautomator bounds audit"),
    serial: Optional[str] = typer.Option(None, "--serial", help="ADB device serial to install and launch on; required if multiple devices are online."),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Install APK on connected ADB device, launch app, and scan logcat for crashes/ANRs."""
    from uniforge.android_engine import AndroidEngine

    apk_path = apk or (repo.resolve() / "app" / "build" / "outputs" / "apk" / "debug" / "app-debug.apk")
    report = AndroidEngine().adb_qa(apk_path, package_name=package, screenshot_out=screenshot, serial=serial)
    if json_out:
        typer.echo(report.model_dump_json(indent=2))
        if not report.passed:
            raise typer.Exit(code=1)
        return
    if report.passed:
        console.print(f"[bold green]✓ ADB QA Passed[/bold green] on {report.device_serial}: {report.message}")
    else:
        console.print(f"[bold yellow]! ADB QA:[/bold yellow] {report.message}")
        raise typer.Exit(code=1)


@android_app.command("screencap")
def android_screencap(
    out_png: Path = typer.Option(Path("screen_audit.png"), "--out", "-o", help="Output PNG path"),
    serial: Optional[str] = typer.Option(None, "--serial", help="ADB device serial; required if multiple devices are online."),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Capture live ADB screencap + uiautomator XML bounds audit."""
    from uniforge.android_engine import AndroidEngine

    report = AndroidEngine().screencap_and_uiautomator_audit(out_png, serial=serial)
    if json_out:
        typer.echo(report.model_dump_json(indent=2))
    else:
        console.print(f"[bold cyan]ADB UI Audit:[/bold cyan] {report.message} (clickable={report.clickable_count})")
    if not report.passed:
        raise typer.Exit(code=1)


@android_app.command("release-check")
def android_release_check(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Android project path"),
    bundle: bool = typer.Option(False, "--bundle", help="Run :app:bundleRelease and verify AAB size budget"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Audit R8 minification, secret hygiene, and optional release AAB bundle."""
    from uniforge.android_engine import AndroidEngine

    report = AndroidEngine().release_check(repo, run_bundle=bundle)
    if json_out:
        typer.echo(report.model_dump_json(indent=2))
    else:
        status = "[bold green]PASSED[/bold green]" if report.passed else "[bold red]FAILED[/bold red]"
        console.print(f"[bold cyan]Android Release Check:[/bold cyan] {status}")
        for v in report.violations:
            console.print(f"  [red]✘[/red] {v}")
    if not report.passed:
        raise typer.Exit(code=1)




def _open_rag_project_registry(storage: Path, project_id: str, project_root: Path):
    from unimemory.project_intelligence.registry import ProjectRegistry

    root = project_root.expanduser().resolve()
    registry = ProjectRegistry(storage_root=storage)
    record = registry.get_project(project_id)
    if record is None:
        registry.register_project(project_id, root)
    elif Path(str(record["project_root"])).resolve() != root:
        raise typer.BadParameter(
            f"Project '{project_id}' is registered to a different root in {storage}"
        )
    return registry


@rag_app.command("status")
def rag_status_cmd(json_out: bool = typer.Option(False, "--json", help="Output JSON")) -> None:
    """Show UniMemory and UF-RAG-01 evidence ledger counts."""
    from uniforge.evidence_rag import EvidenceIntelligenceEngine

    eng = EvidenceIntelligenceEngine()
    try:
        res = eng.status_report()
        if json_out:
            typer.echo(json.dumps(res, indent=2))
        else:
            console.print(f"[bold cyan]UF-RAG-01 Status:[/bold cyan] {res['counts']}")
    finally:
        eng.close()


@rag_app.command("index")
def rag_index_cmd(
    repo: Path = typer.Argument(Path("."), help="Target repository root"),
    project_id: Optional[str] = typer.Option(None, "--project", help="Project scope override"),
    storage: Path = typer.Option(Path(".uniforge"), "--storage", "-s", help="UPIS project registry storage"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Idempotently ingest evidence into the registered project's isolated UniMemory database."""
    from uniforge.evidence_rag import EvidenceIntelligenceEngine

    pid = project_id or repo.resolve().name
    registry = _open_rag_project_registry(storage, pid, repo)
    eng = EvidenceIntelligenceEngine(project_registry=registry, project_scope=pid)
    try:
        res = eng.index_all(repo, project_id=pid)
        if json_out:
            typer.echo(json.dumps(res, indent=2))
        else:
            console.print(f"[bold green]✓ UF-RAG-01 Indexed ({res['project_id']}):[/bold green] {res}")
    finally:
        eng.close()


@rag_app.command("query")
def rag_query_cmd(
    query: str = typer.Argument(..., help="Natural-language or symbol query"),
    project: Optional[str] = typer.Option(None, "--project", "-p", help="Filter by project scope"),
    repo: Optional[Path] = typer.Option(None, "--repo", "-r", help="Optional repo root for stale check"),
    storage: Path = typer.Option(Path(".uniforge"), "--storage", "-s", help="UPIS project registry storage"),
    top_k: int = typer.Option(8, "--top-k", "-k", help="Max items per tier"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Query Vision + Code + Wiring + Change + Verification Evidence with provenance."""
    from unimemory.project_intelligence.registry import ProjectRegistry
    from uniforge.evidence_rag import EvidenceIntelligenceEngine

    registry = ProjectRegistry(storage_root=storage) if project else None
    if project and (registry is None or registry.get_project(project) is None):
        raise typer.BadParameter(f"Project '{project}' is not registered in {storage}")
    eng = EvidenceIntelligenceEngine(
        project_registry=registry,
        project_scope=project,
    )
    try:
        res = eng.query_intelligence(query, project_scope=project, repo_root=repo, top_k=top_k)
        if json_out:
            typer.echo(json.dumps(res, indent=2))
        else:
            console.print(
                f"[bold cyan]UF-RAG-01 Query ({res['intent']}):[/bold cyan] "
                f"evidence={res['evidence_count']}, memory={res['memory_candidates_count']}, statuses={res['verification_statuses']}"
            )
            for item in res["evidence"][:5]:
                console.print(f"  • [{item['status']}] {item['subject_id']} ({item['source_path']}): {item['summary'][:120]}")
    finally:
        eng.close()


@rag_app.command("verify")
def rag_verify_cmd(
    repo: Path = typer.Argument(Path("."), help="Repository root to check for stale indexes"),
    project: Optional[str] = typer.Option(None, "--project", "-p", help="Project scope override"),
    storage: Path = typer.Option(Path(".uniforge"), "--storage", "-s", help="UPIS project registry storage"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Detect stale VFS hashes and verify evidence ledger integrity."""
    from uniforge.evidence_rag import EvidenceIntelligenceEngine

    pid = project or repo.resolve().name
    registry = _open_rag_project_registry(storage, pid, repo)
    eng = EvidenceIntelligenceEngine(project_registry=registry, project_scope=pid)
    try:
        res = eng.detect_stale_files(repo, project_id=pid)
        if json_out:
            typer.echo(json.dumps(res, indent=2))
        else:
            console.print(
                f"[bold cyan]UF-RAG-01 Stale Check ({res['project_id']}):[/bold cyan] "
                f"tracked={res['tracked_files']}, stale={len(res['stale_files'])}, missing={len(res['missing_files'])}"
            )
    finally:
        eng.close()


@rag_app.command("ingest-memory")
def rag_ingest_memory_cmd(
    repo: Path = typer.Argument(Path("."), help="Target repository root"),
    transcript: Optional[list[Path]] = typer.Option(
        None, "--transcript", "-t", help="Optional transcript.jsonl path(s) to ingest"
    ),
    db_path: Optional[Path] = typer.Option(None, "--db-path", help="Optional UniMemory SQLite DB path"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Incrementally ingest transcripts, UniGov completed tasks, git log, dev_logs, PLANNING, and seeds."""
    from uniforge.unimemory_prompt_sync import sync_prompt_memory

    res = sync_prompt_memory(repo.resolve(), transcript_paths=transcript, db_path=db_path)
    if json_out:
        typer.echo(json.dumps(res, indent=2))
    else:
        console.print(
            f"[bold green]✓ Prompt Memory Synced ({res['project']}):[/bold green] "
            f"upserted={res['total_upserted']}, skipped={res['sources_skipped']}"
        )


@rag_app.command("recall-memory")
def rag_recall_memory_cmd(
    query: str = typer.Argument(..., help="Natural-language query for prompt memory"),
    role: str = typer.Option("all", "--role", "-r", help="Role filter: founder|subagent|plan|pivot|dna|all"),
    project: Optional[str] = typer.Option(None, "--project", "-p", help="Filter by project scope"),
    limit: int = typer.Option(10, "--limit", "-k", help="Max results to return"),
    db_path: Optional[Path] = typer.Option(None, "--db-path", help="Optional UniMemory SQLite DB path"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Recall prompt memory (founder DNA, rejected pivots, approved plans, subagent archetypes)."""
    from uniforge.unimemory_prompt_sync import recall_for_project

    results = recall_for_project(query, role=role, project=project, limit=limit, db_path=db_path)
    if json_out:
        typer.echo(json.dumps(results, indent=2))
    else:
        console.print(f"[bold cyan]Prompt Memory Recall ({len(results)} hit(s)):[/bold cyan]")
        for item in results:
            tier = item.get("tier_name") or item.get("role") or "memory"
            key = item.get("entity_key") or item.get("doc_id") or ""
            snippet = str(item.get("content_text") or item.get("snippet") or "")[:140]
            console.print(f"  • [{tier}] {key}: {snippet}")


@design_app.command("generate")
def design_generate_cmd(
    vision: str = typer.Argument(..., help="App vision / domain context"),
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Target repository directory"),
    name: str = typer.Option("UniApp", "--name", "-n", help="Project name"),
    stack: str = typer.Option("kotlin_android", "--stack", "-s", help="kotlin_android | nextjs_postgres | python_cli"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Generate DTCG design tokens, WCAG-verified palettes, and stack-native starter UI."""
    from uniforge.design_engine import DesignEngine

    res = DesignEngine(repo).generate(vision=vision, project_name=name, stack=stack)
    if json_out:
        typer.echo(res.model_dump_json(indent=2))
    else:
        console.print(f"[bold green]✓ Design System Generated:[/bold green] {res.spec.archetype} ({len(res.generated_files)} file(s))")
    if not res.audit.passed:
        raise typer.Exit(code=1)


@design_app.command("audit")
def design_audit_cmd(
    vision: str = typer.Argument("General workspace", help="App vision context"),
    repo: Optional[Path] = typer.Option(None, "--repo", "-r", help="Audit generated UI files in repository"),
    stack: str = typer.Option("kotlin_android", "--stack", "-s", help="Target stack"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Audit generated design tokens and UI code for WCAG 2.2 contrast, 48dp bounds, and layout rules."""
    from uniforge.design_engine import DesignEngine

    eng = DesignEngine(repo)
    spec = eng.build_spec(vision=vision, stack=stack)
    rep = eng.audit_repo_ui(spec=spec) if repo is not None else eng.audit_spec(spec)
    if json_out:
        typer.echo(rep.model_dump_json(indent=2))
    else:
        console.print(f"[bold cyan]Design Audit:[/bold cyan] passed={rep.passed} ({len(rep.contrast_checks)} contrast checks, {len(rep.violations)} violations)")
        for v in rep.violations:
            console.print(f"  [red]✘[/red] {v}")
    if not rep.passed:
        raise typer.Exit(code=1)


@design_app.command("learn")
def design_learn_cmd(
    topic: Optional[str] = typer.Option(None, "--topic", "-t", help="Optional design topic filter"),
    url: Optional[str] = typer.Option(None, "--url", "-u", help="Optional public design doc URL"),
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Target repository directory"),
    offline_only: bool = typer.Option(False, "--offline-only", help="Seed verified 2026 baselines without network"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Learn verified UI/UX patterns from trusted online docs and sync to UniMemory."""
    import json as _json
    from uniforge.design_engine import DesignLearningEngine

    res = DesignLearningEngine(repo).learn_curated(topic=topic, custom_url=url, offline_seed_only=offline_only)
    if json_out:
        typer.echo(_json.dumps(res, indent=2))
    else:
        console.print(
            f"[bold green]✓ Design Knowledge Updated:[/bold green] online={res['online_fetched']}, "
            f"seeded={res['seeded_baselines']}, total={res['total_patterns']}"
        )


@design_app.command("knowledge")
def design_knowledge_cmd(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Target repository directory"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """List learned UI/UX design pattern cards."""
    import json as _json
    from uniforge.design_engine import DesignLearningEngine

    cards = DesignLearningEngine(repo).load_patterns()
    if json_out:
        typer.echo(_json.dumps([c.model_dump() for c in cards], indent=2))
    else:
        console.print(f"[bold cyan]Learned Design Patterns ({len(cards)}):[/bold cyan]")
        for c in cards:
            console.print(f"  • [bold]{c.pattern_id}[/bold] — {c.title} ({c.source_url})")


@invent_app.command("research")
def invent_research_cmd(
    query: str = typer.Argument(..., help="Research topic query"),
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Target repository directory"),
    limit: int = typer.Option(4, "--limit", "-l", help="Max findings"),
    offline_only: bool = typer.Option(False, "--offline-only", help="Use local stack + offline cache only"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Query OpenAlex, arXiv, and local stack context for engineering research signals."""
    import json as _json
    from uniforge.invention_engine import InventionEngine

    findings = InventionEngine(repo).research_topic(query, max_results=limit, offline_only=offline_only)
    if json_out:
        typer.echo(_json.dumps([f.model_dump() for f in findings], indent=2))
    else:
        console.print(f"[bold cyan]Research Findings ({len(findings)}):[/bold cyan]")
        for f in findings:
            console.print(f"  • [{f.source}] {f.title}")


@invent_app.command("propose")
def invent_propose_cmd(
    domain: str = typer.Argument(..., help="Problem domain (e.g. 'Retail POS', 'Pharmacy Sync')"),
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Target repository directory"),
    stack: str = typer.Option("kotlin_android", "--stack", "-s", help="Target stack"),
    export_specs: bool = typer.Option(False, "--export-specs", help="Write PLANNING/INV-*.md files for accepted proposals"),
    json_out: bool = typer.Option(False, "--json", help="Output JSON"),
) -> None:
    """Synthesize feasibility-gated invention proposals from research & stack constraints."""
    import json as _json
    from uniforge.invention_engine import InventionEngine

    eng = InventionEngine(repo)
    proposals = eng.propose_inventions(problem_domain=domain, stack=stack)
    if export_specs:
        for p in proposals:
            if p.accepted:
                eng.export_invention_spec(p)
    if json_out:
        typer.echo(_json.dumps([p.model_dump() for p in proposals], indent=2))
    else:
        for p in proposals:
            tag = "[green]ACCEPTED[/green]" if p.accepted else "[red]REJECTED[/red]"
            console.print(f"  • {p.invention_id} {tag} ({p.overall_score}): {p.title}")


