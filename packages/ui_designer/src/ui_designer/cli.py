"""Canonical `uniforge ui` CLI group for UniUiDesigner (P1 Foundation)."""

from __future__ import annotations

import hashlib
import inspect
import json
from pathlib import Path
from typing import Any, Dict, Optional

import typer
from rich.console import Console

from ui_designer.android.ir import AndroidTargetConfig, CompilationStatus, ProjectMode
from ui_designer.artifacts.audit_report import (
    format_audit_json,
    format_audit_markdown,
    write_audit_report,
)
from ui_designer.cli_ops import (
    integrations_app,
    integrations_health_cmd,
    integrations_inspect_cmd,
    integrations_list_cmd,
    integrations_verify_cmd,
    verify_android_cmd,
    verify_app,
    verify_env_cmd,
    verify_visual_cmd,
    workflow_app,
    workflow_execute_cmd,
    workflow_plan_cmd,
    workflow_report_cmd,
    workflow_status_cmd,
)
from ui_designer.core.contracts import load_contract_file
from ui_designer.core.designer import UniUiDesigner
from ui_designer.core.intelligence_models import (
    NavigationTopology,
    ResearchSource,
    RichProductContext,
    ScreenComposition,
    TrustTier,
    UDCBundle,
)
from ui_designer.core.models import LayerId, LayerStatus
from ui_designer.intelligence.research import LocalOnlyResearchProvider

ui_app = typer.Typer(
    name="ui",
    help="UniUiDesigner (Pillar #10): Canonical UI/UX contracts, foundation status & engineering CLI",
    no_args_is_help=True,
)
app = ui_app
contract_app = typer.Typer(
    name="contract",
    help="Validate and inspect UniDesign Contract (UDC) v1.0 specifications",
    no_args_is_help=True,
)
design_system_app = typer.Typer(
    name="design-system",
    help="Generate and validate four-tier W3C DTCG design systems",
    no_args_is_help=True,
)
ui_app.add_typer(contract_app, name="contract")
ui_app.add_typer(design_system_app, name="design-system")
ui_app.add_typer(verify_app, name="verify")
ui_app.add_typer(integrations_app, name="integrations")
ui_app.add_typer(workflow_app, name="workflow")

console = Console()


@ui_app.command("status")
def ui_status_cmd(
    json_out: bool = typer.Option(False, "--json", help="Output status as JSON"),
) -> None:
    """Show UniUiDesigner P1 foundation status and honest capability maturity."""
    status = UniUiDesigner().health()
    if json_out:
        typer.echo(status.model_dump_json(indent=2))
        return
    console.print(
        f"[bold cyan]{status.pillar}[/bold cyan] (Pillar #{status.pillar_number}, Phase {status.phase}) — [green]{status.status}[/green]"
    )
    console.print(
        f"  Versions: {', '.join(status.supported_contract_versions)} | "
        f"Platforms: {', '.join(status.supported_platforms)} | YAML: {status.yaml_available}"
    )
    for cap in status.capabilities:
        console.print(f"  • [{cap.phase}] {cap.name}: {cap.status.value} — {cap.detail}")


@contract_app.command("validate")
def contract_validate_cmd(
    contract_file: Path = typer.Argument(..., help="Path to a .json, .yaml, or .yml UDC contract file"),
    json_out: bool = typer.Option(False, "--json", help="Output validation result as JSON"),
) -> None:
    """Validate a UniDesign Contract (UDC) file without modifying the source file."""
    result = UniUiDesigner().validate_contract(Path(contract_file))
    if json_out:
        typer.echo(result.model_dump_json(indent=2))
    elif result.valid:
        console.print(
            f"[bold green]✓ UDC Valid:[/bold green] {result.contract_id} (v{result.contract_version})"
        )
    else:
        console.print(f"[bold red]✘ UDC Invalid:[/bold red] {contract_file}")
        for err in result.errors:
            console.print(f"  - {err}")
    if not result.valid:
        raise typer.Exit(code=1)


@ui_app.command("audit")
def ui_audit_cmd(
    target_path: Path = typer.Argument(..., help="Target repository/directory to audit"),
    contract: Path = typer.Option(..., "--contract", "-c", help="Path to .json/.yaml/.yml UDC v1.0 contract"),
    fmt: str = typer.Option("json", "--format", "-f", help="Output format: json | markdown"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Optional output file path"),
    report_only: bool = typer.Option(False, "--report-only", help="Return exit code 0 even when FAIL findings exist"),
) -> None:
    """Run deterministic 14-layer static UI audit against a UDC v1.0 contract."""
    designer = UniUiDesigner()
    try:
        report = designer.audit(Path(contract), Path(target_path))
    except (OSError, ValueError, TypeError, RuntimeError) as exc:
        console.print(f"[bold red]✘ Audit Error:[/bold red] {exc}")
        raise typer.Exit(code=2) from exc

    normalized_fmt = fmt.strip().lower()
    if normalized_fmt == "json":
        rendered = format_audit_json(report)
    elif normalized_fmt in {"md", "markdown"}:
        rendered = format_audit_markdown(report)
    else:
        console.print(f"[bold red]✘ Unsupported format:[/bold red] {fmt}")
        raise typer.Exit(code=2)

    if output is not None:
        write_audit_report(report, output, fmt=normalized_fmt)
        console.print(f"[bold green]✓ Audit report written:[/bold green] {output}")
    else:
        typer.echo(rendered, nl=False)

    if not report_only and report.static_overall_status == LayerStatus.FAIL:
        raise typer.Exit(code=1)


@ui_app.command("analyze")
def ui_analyze_cmd(
    product_description: str = typer.Argument(..., help="Product vision or requirements brief"),
    project_name: str = typer.Option("UniApp", "--name", "-n", help="Project name"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Optional output directory for context & UDC bundle"),
    json_out: bool = typer.Option(False, "--json", help="Output analysis JSON"),
) -> None:
    """Analyze product context and compose offline DTCG + UDC bundle (no Kotlin emission)."""
    designer = UniUiDesigner()
    res = designer.analyze(product_description, project_name=project_name, include_bundle=True)
    ctx: RichProductContext = res["product_context"]
    bundle = res["udc_bundle"]
    payload = {
        "product_context": ctx.model_dump(mode="json"),
        "udc_bundle": bundle.model_dump(mode="json") if bundle else None,
    }
    if output is not None:
        out_dir = Path(output)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "product_context.json").write_text(
            json.dumps(payload["product_context"], indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        (out_dir / "udc_bundle.json").write_text(
            json.dumps(payload["udc_bundle"], indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
    if json_out:
        typer.echo(json.dumps(payload, indent=2, sort_keys=True))
    else:
        console.print(
            f"[bold green]✓ Analyzed:[/bold green] domain={ctx.domain}, archetype={ctx.archetype}, "
            f"confidence={ctx.confidence}, screens={len(bundle.screens) if bundle else 0}"
        )


@design_system_app.command("generate")
def ds_generate_cmd(
    context_file: Optional[Path] = typer.Option(None, "--context", "-c", help="Optional product_context.json file"),
    archetype: str = typer.Option("LINEAR_MINIMAL_WORKSPACE", "--archetype", "-a", help="Fallback archetype if no context"),
    output: Path = typer.Option(Path("."), "--output", "-o", help="Output directory for DTCG & design system JSON"),
    json_out: bool = typer.Option(False, "--json", help="Output DesignSystemSpec JSON"),
) -> None:
    """Generate a validated four-tier W3C DTCG design system."""
    designer = UniUiDesigner()
    if context_file is not None:
        cpath = Path(context_file)
        if not cpath.is_file():
            console.print(f"[bold red]✘ Context file not found:[/bold red] {cpath}")
            raise typer.Exit(code=2)
        ctx = RichProductContext.model_validate(json.loads(cpath.read_text(encoding="utf-8")))
    else:
        ctx = designer.build_product_context(archetype, project_name="UniDesignSystem")
        ctx.archetype = archetype
    ds = designer.generate_design_system(ctx)
    out_dir = Path(output)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "design_tokens.dtcg.json").write_text(
        designer.token_engine.serialize_dtcg(ds.dtcg_tokens), encoding="utf-8"
    )
    (out_dir / "design_system_spec.json").write_text(ds.model_dump_json(indent=2) + "\n", encoding="utf-8")
    if json_out:
        typer.echo(ds.model_dump_json(indent=2))
    else:
        console.print(
            f"[bold green]✓ DTCG Design System Generated:[/bold green] archetype={ds.archetype}, "
            f"resolved_tokens={ds.validation.resolved_count}, valid={ds.validation.valid}"
        )
    if not ds.validation.valid:
        raise typer.Exit(code=1)


@ui_app.command("learn")
def ui_learn_cmd(
    source: Optional[Path] = typer.Option(None, "--source", "-s", help="Approved local HTML/doc path"),
    offline: bool = typer.Option(True, "--offline/--no-offline", help="Seed built-in offline baselines"),
    store: Optional[Path] = typer.Option(None, "--store", help="Optional JSON pattern store path"),
    json_out: bool = typer.Option(False, "--json", help="Output learning summary as JSON"),
) -> None:
    """Learn from offline baselines and/or approved local docs with provenance & trust tiers."""
    provider = LocalOnlyResearchProvider(allowed_root=source.parent.resolve()) if source is not None else None
    designer = UniUiDesigner(research_provider=provider, knowledge_store_path=store)
    src_obj: Optional[ResearchSource] = None
    if source is not None:
        if not source.is_file():
            console.print(f"[bold red]✘ Source file not found:[/bold red] {source}")
            raise typer.Exit(code=2)
        src_obj = ResearchSource(
            source_id=source.stem,
            source_type="local_doc",
            title=source.stem,
            url_or_path=str(source.resolve()),
            requested_trust=TrustTier.T2_CURATED,
        )
    res = designer.learn(src_obj, offline=offline)
    payload = {
        "seeded_baselines": res["seeded_baselines"],
        "ingested_pattern": res["ingested_pattern"].model_dump(mode="json") if res["ingested_pattern"] else None,
        "inserted_new": res["inserted_new"],
        "total_trusted": res["total_trusted"],
    }
    if json_out:
        typer.echo(json.dumps(payload, indent=2, sort_keys=True))
    else:
        console.print(
            f"[bold green]✓ Knowledge Updated:[/bold green] seeded={res['seeded_baselines']}, total_trusted={res['total_trusted']}"
        )


@ui_app.command("knowledge")
def ui_knowledge_cmd(
    query: str = typer.Argument("", help="Optional search text"),
    domain: Optional[str] = typer.Option(None, "--domain", "-d", help="Filter by domain"),
    layer: Optional[LayerId] = typer.Option(None, "--layer", "-l", help="Filter by canonical layer ID"),
    store: Optional[Path] = typer.Option(None, "--store", help="Optional JSON pattern store path"),
    json_out: bool = typer.Option(False, "--json", help="Output matching patterns as JSON"),
) -> None:
    """Query trusted design pattern knowledge (excludes quarantined/untrusted patterns)."""
    designer = UniUiDesigner(knowledge_store_path=store)
    if store is None or not Path(store).is_file():
        designer.learning_engine.seed_offline_baselines()
    cards = designer.knowledge(query, domain=domain, layer=layer, min_trust_tier=TrustTier.T2_CURATED)
    if json_out:
        typer.echo(json.dumps([c.model_dump(mode="json") for c in cards], indent=2, sort_keys=True))
    else:
        console.print(f"[bold cyan]Trusted Design Patterns ({len(cards)}):[/bold cyan]")
        for c in cards:
            console.print(f"  • [bold]{c.pattern_id}[/bold] [{c.trust_tier.value}] — {c.title}")


@ui_app.command("generate")
def ui_generate_cmd(
    platform: str = typer.Option("android", "--platform", "-p", help="Target platform (android)"),
    contract: Path = typer.Option(..., "--contract", "-c", help="Path to UDC v1.0 or UDCBundle JSON/YAML file"),
    output: Path = typer.Option(Path("generated-android"), "--output", "-o", help="Output directory"),
    mode: ProjectMode = typer.Option(ProjectMode.EXISTING, "--mode", "-m", help="existing | new"),
    package: Optional[str] = typer.Option(None, "--package", help="Android Kotlin package name (e.g. com.example.app)"),
    application_id: Optional[str] = typer.Option(None, "--application-id", help="Android applicationId"),
    fmt: str = typer.Option("json", "--format", "-f", help="Output format: json | markdown"),
    report: Optional[Path] = typer.Option(None, "--report", "-r", help="Optional path to write compilation report"),
    force: bool = typer.Option(False, "--force", help="Allow overwriting unmanaged existing files"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Compile in memory without writing files"),
) -> None:
    """Compile a validated UDC or UDCBundle into multi-screen Jetpack Compose code."""
    if platform.strip().lower() != "android":
        console.print(f"[bold red]✘ Unsupported platform:[/bold red] {platform} (P4 supports android only)")
        raise typer.Exit(code=2)

    designer = UniUiDesigner()
    cpath = Path(contract)
    if not cpath.is_file():
        console.print(f"[bold red]✘ Contract file not found:[/bold red] {cpath}")
        raise typer.Exit(code=2)

    try:
        raw_text = cpath.read_text(encoding="utf-8")
        parsed = json.loads(raw_text) if cpath.suffix.lower() == ".json" else None
        if isinstance(parsed, dict) and "contracts" in parsed and "screens" in parsed:
            bundle = UDCBundle.model_validate(parsed)
            ctx = designer.build_product_context(
                bundle.project_name,
                project_name=bundle.project_name,
                domain_hint=bundle.contracts[0].product_context.domain,
            )
            ds = designer.generate_design_system(ctx)
        else:
            udc = load_contract_file(cpath)
            ctx = designer.build_product_context(
                udc.product_context.project_name,
                project_name=udc.product_context.project_name,
                domain_hint=udc.product_context.domain,
                offline_first=udc.product_context.offline_first,
            )
            ds = designer.generate_design_system(ctx)
            bundle = designer.compose(ctx, ds)
            bundle = bundle.model_copy(update={"contracts": [udc]})
    except (OSError, ValueError, RuntimeError) as exc:
        console.print(f"[bold red]✘ Invalid contract/bundle:[/bold red] {exc}")
        raise typer.Exit(code=2) from exc

    pkg_default = package or f"com.uniforge.{bundle.project_name.lower().replace(' ', '')}"
    app_default = application_id or pkg_default
    cfg = AndroidTargetConfig(mode=mode, package_name=pkg_default, application_id=app_default)

    try:
        res = designer.generate_android(bundle, ds, output, cfg, force=force, dry_run=dry_run)
    except (OSError, ValueError, RuntimeError) as exc:
        console.print(f"[bold red]✘ Compilation failed:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc

    rendered = res.model_dump_json(indent=2) if fmt.strip().lower() == "json" else (
        f"# P4 Android Compilation Report\n- Status: `{res.status.value}`\n- Files: {len(res.artifacts)}\n- Gradle: `{res.gradle_build_status}`\n"
    )
    if report is not None:
        rpath = Path(report)
        rpath.parent.mkdir(parents=True, exist_ok=True)
        rpath.write_text(rendered + "\n", encoding="utf-8")
    typer.echo(rendered)

    if res.status in {CompilationStatus.REQUIRES_INPUT, CompilationStatus.UNSUPPORTED}:
        raise typer.Exit(code=2)
    if res.status == CompilationStatus.FAILED:
        raise typer.Exit(code=1)


@ui_app.command("style-questions")
def ui_style_questions_cmd(
    json_out: bool = typer.Option(True, "--json/--text", help="Emit 6-question Style Interview"),
) -> None:
    """Return the mandatory 6-question Style Interview options and UX tradeoffs."""
    from ui_designer.design_intelligence.style_gate import get_style_interview_questions

    questions = get_style_interview_questions()
    if json_out:
        typer.echo(json.dumps(questions, indent=2))
        return
    for q in questions:
        console.print(f"[bold cyan]{q['question']}[/bold cyan]")
        for opt in q["options"]:
            console.print(f"  • {opt['value']} ({opt['label']}): {opt['tradeoff']}")


@ui_app.command("style-init")
def ui_style_init_cmd(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Project root directory"),
    project_name: Optional[str] = typer.Option(None, "--project", help="Project name"),
    pack: Optional[str] = typer.Option(None, "--pack", "-p", help="Style Pack ID (e.g. pack_bento_grid, pack_tactile_25d)"),
    environment: str = typer.Option("bright_showroom", "--env", help="bright_showroom | indoor_office | low_light"),
    operator_speed: str = typer.Option("pos_rapid", "--speed", help="pos_rapid | erp_audit | brand_portal"),
    density: str = typer.Option("balanced", "--density", help="spacious | balanced | compact | high_density"),
    numeric_precision: str = typer.Option("financial_tabular", "--numeric", help="financial_tabular | standard"),
    brand_seed: Optional[str] = typer.Option(None, "--brand-seed", help="Optional #RRGGBB brand accent override"),
    a11y_floor: str = typer.Option("aa_48dp", "--a11y", help="aa_48dp | aaa_52dp | budget_no_blur"),
    emit_dir: Optional[Path] = typer.Option(None, "--emit-dir", help="Optional directory for UniStylePack.kt + uniui-tokens.css"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON result"),
) -> None:
    """Run Style Interview and lock `.unigov/ui_style_lock.json` for the project."""
    from ui_designer.design_intelligence.style_gate import (
        STYLE_PACK_CATALOG,
        ProjectStyleContract,
        StylePackId,
        TerritoryId,
        get_style_interview_questions,
        save_style_lock,
    )
    from ui_designer.design_system.token_engine import TokenEngine

    import sys as _sys

    root = Path(repo).resolve()
    chosen_pack = pack
    chosen_env = environment
    chosen_speed = operator_speed
    chosen_density = density
    chosen_precision = numeric_precision
    chosen_a11y = a11y_floor
    chosen_territory = TerritoryId.T1_WARM_EDITORIAL.value

    if _sys.stdin.isatty() and not chosen_pack:
        questions = {q["id"]: q for q in get_style_interview_questions()}
        def _ask(qid: str, default_val: str) -> str:
            q = questions[qid]
            console.print(f"\n[bold cyan]{q['question']}[/bold cyan]")
            opts = q["options"]
            for idx, opt in enumerate(opts, start=1):
                console.print(f"  {idx}. {opt['value']} — {opt['label']} ({opt['tradeoff']})")
            raw = typer.prompt("Choice", default=default_val)
            if raw.isdigit() and 1 <= int(raw) <= len(opts):
                return str(opts[int(raw) - 1]["value"])
            return str(raw)

        chosen_env = _ask("environment", chosen_env)
        chosen_speed = _ask("operator_speed", chosen_speed)
        chosen_density = _ask("density", chosen_density)
        chosen_precision = _ask("numeric_precision", chosen_precision)
        chosen_pack = _ask("style_pack_id", StylePackId.BENTO_GRID.value)
        chosen_a11y = _ask("a11y_floor", chosen_a11y)
        terr_keys = [t.value for t in TerritoryId]
        console.print("\n[bold cyan]Choose Visual Territory (T1–T4):[/bold cyan]")
        for idx, tk in enumerate(terr_keys, start=1):
            console.print(f"  {idx}. {tk}")
        raw_t = typer.prompt("Territory", default=chosen_territory)
        chosen_territory = terr_keys[int(raw_t) - 1] if raw_t.isdigit() and 1 <= int(raw_t) <= len(terr_keys) else raw_t
    elif not chosen_pack:
        chosen_pack = StylePackId.BENTO_GRID.value

    pack_enum = StylePackId(chosen_pack)
    pack_meta = STYLE_PACK_CATALOG[pack_enum.value]
    contract = ProjectStyleContract(
        project_name=project_name or root.name,
        environment=chosen_env,  # type: ignore[arg-type]
        operator_speed=chosen_speed,  # type: ignore[arg-type]
        density=chosen_density,  # type: ignore[arg-type]
        numeric_precision=chosen_precision,  # type: ignore[arg-type]
        style_pack_id=pack_enum,
        territory_id=TerritoryId(chosen_territory),
        brand_seed=brand_seed,
        composition_mode=pack_meta["default_composition"],  # type: ignore[arg-type]
        a11y_floor=chosen_a11y,  # type: ignore[arg-type]
    )
    lock_file = save_style_lock(root, contract, invalidate_qa=True)
    engine = TokenEngine()
    doc, adjustments = engine.generate_dtcg_for_style(contract)
    val_res = engine.validate_dtcg(doc)
    emitted = engine.emit_style_artifacts(contract, emit_dir or (root / ".unigov" / "ui_tokens"))

    payload = {
        "lock_file": str(lock_file),
        "style_pack_id": contract.style_pack_id.value,
        "dtcg_valid": val_res.valid,
        "adjustments": adjustments,
        "emitted": {k: str(v) for k, v in emitted.items()},
    }
    if json_out:
        typer.echo(json.dumps(payload, indent=2))
        return
    console.print(f"[bold green]✓ Locked style '{contract.style_pack_id.value}' at {lock_file}[/bold green]")


@ui_app.command("ingest-ref")
def ui_ingest_ref_cmd(
    source_path: Path = typer.Argument(..., help="Reference UI image or video path"),
    category: str = typer.Option("03_shapes_radii_and_surfaces", "--category", "-c", help="Target category ID"),
    screen_type: str = typer.Option("auto", "--screen-type", help="auto | app_screenshot | infographic_promo"),
    out_dir: Optional[Path] = typer.Option(None, "--out-dir", "-o", help="Optional output folder for knowledge_v2.json"),
    no_llm: bool = typer.Option(False, "--no-llm", help="Run offline heuristic mode without Gemini Vision"),
    video: bool = typer.Option(False, "--video", help="Extract keyframe + spring motion curve via ffmpeg + scipy"),
    json_out: bool = typer.Option(False, "--json", help="Emit machine-readable JSON"),
) -> None:
    """Ingest a reference UI image/video into `KnowledgeItemV2` using CPU-verified math + Vision."""
    from ui_designer.visual_intelligence.ref_ingestor import ingest_reference

    item = ingest_reference(
        source_path,
        category_id=category,
        screen_type_hint=screen_type,  # type: ignore[arg-type]
        out_dir=out_dir,
        no_llm=no_llm,
        video=video,
    )
    if json_out:
        typer.echo(item.model_dump_json(indent=2))
        return
    console.print(
        f"[bold green]✓ Ingested '{item.source_file}'[/bold green] "
        f"(type={item.screen_type}, som={item.som_applied}, regions={len(item.regions)}, phash={item.phash})"
    )


@ui_app.command("style-switch")
def ui_style_switch_cmd(
    pack: str = typer.Option(..., "--pack", "-p", help="New Style Pack ID"),
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Project root directory"),
    brand_seed: Optional[str] = typer.Option(None, "--brand-seed", help="Optional #RRGGBB brand accent override"),
    emit_dir: Optional[Path] = typer.Option(None, "--emit-dir", help="Directory for UniStylePack.kt + uniui-tokens.css"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON result"),
) -> None:
    """Switch Style Pack, invalidate QA baselines, and re-emit UniStylePack.kt + CSS tokens."""
    from ui_designer.design_intelligence.style_gate import (
        STYLE_PACK_CATALOG,
        StyleLockMissingError,
        StylePackId,
        load_style_lock,
        save_style_lock,
    )
    from ui_designer.design_system.token_engine import TokenEngine

    root = Path(repo).resolve()
    try:
        current = load_style_lock(root, require=True)
    except StyleLockMissingError as exc:
        console.print(f"[bold red]✘ {exc}[/bold red]")
        raise typer.Exit(code=1) from exc

    assert current is not None
    pack_enum = StylePackId(pack)
    pack_meta = STYLE_PACK_CATALOG[pack_enum.value]
    updated = current.model_copy(
        update={
            "style_pack_id": pack_enum,
            "composition_mode": pack_meta["default_composition"],
            "brand_seed": brand_seed if brand_seed is not None else current.brand_seed,
        }
    )
    lock_file = save_style_lock(root, updated, invalidate_qa=True)
    engine = TokenEngine()
    doc, adjustments = engine.generate_dtcg_for_style(updated)
    val_res = engine.validate_dtcg(doc)
    emitted = engine.emit_style_artifacts(updated, emit_dir or (root / ".unigov" / "ui_tokens"))

    payload = {
        "lock_file": str(lock_file),
        "style_pack_id": updated.style_pack_id.value,
        "qa_proof_status": "STALE",
        "dtcg_valid": val_res.valid,
        "adjustments": adjustments,
        "emitted": {k: str(v) for k, v in emitted.items()},
    }
    if json_out:
        typer.echo(json.dumps(payload, indent=2))
        return
    console.print(
        f"[bold green]✓ Switched to '{updated.style_pack_id.value}'[/bold green] "
        "(QA baselines marked STALE; re-run verification)."
    )


@ui_app.command("scaffold")
def ui_scaffold_cmd(
    repo: Path = typer.Option(Path("."), "--repo", "-r", help="Project root directory containing .unigov/ui_style_lock.json"),
    contract: Path = typer.Option(..., "--contract", "-c", help="Path to UDC v1.0 or UDCBundle JSON/YAML file"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output directory (defaults to <repo>/generated-ui)"),
    platform: str = typer.Option("android", "--platform", "-p", help="Target platform: android | web | dual"),
    package: Optional[str] = typer.Option(None, "--package", help="Android Kotlin package name"),
    application_id: Optional[str] = typer.Option(None, "--application-id", help="Android applicationId"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Compile in memory without writing files"),
    json_out: bool = typer.Option(False, "--json", help="Emit JSON result"),
) -> None:
    """Style-locked scaffold: enforce `.unigov/ui_style_lock.json`, generate DTCG, compile, and verify Law ACC-001."""
    from ui_designer.design_intelligence.style_gate import (
        StyleLockMissingError,
        StyleSchemaMismatchError,
        load_style_lock,
    )
    from ui_designer.intelligence.pattern_sanitizer import PatternSanitizer
    from ui_designer.visual_qa.reference_free_inspector import (
        check_law_acc_001_kotlin,
        inspect_layout_bounds,
        write_ui_qa_proof,
    )
    from ui_designer.web.compiler import WebTypeScriptCompiler

    root = Path(repo).resolve()
    try:
        style_contract = load_style_lock(root, require=True)
    except (StyleLockMissingError, StyleSchemaMismatchError, ValueError) as exc:
        console.print(f"[bold red]✘ {exc}[/bold red]")
        raise typer.Exit(code=2) from exc

    assert style_contract is not None
    norm_platform = platform.strip().lower()
    if norm_platform not in {"android", "web", "dual"}:
        console.print(f"[bold red]✘ Unsupported platform:[/bold red] {platform} (expected android | web | dual)")
        raise typer.Exit(code=2)

    cpath = Path(contract)
    if not cpath.is_file():
        console.print(f"[bold red]✘ Contract file not found:[/bold red] {cpath}")
        raise typer.Exit(code=2)

    designer = UniUiDesigner()
    try:
        raw_text = cpath.read_text(encoding="utf-8")
        parsed = json.loads(raw_text) if cpath.suffix.lower() == ".json" else None
        if isinstance(parsed, dict) and "contracts" in parsed and "screens" in parsed:
            bundle = UDCBundle.model_validate(parsed)
            ctx = designer.build_product_context(
                bundle.project_name,
                project_name=bundle.project_name,
                domain_hint=bundle.contracts[0].product_context.domain,
            )
            ds = designer.generate_design_system(ctx, style_contract=style_contract)
        else:
            udc = load_contract_file(cpath)
            ctx = designer.build_product_context(
                udc.product_context.project_name,
                project_name=udc.product_context.project_name,
                domain_hint=udc.product_context.domain,
                offline_first=udc.product_context.offline_first,
            )
            ds = designer.generate_design_system(ctx, style_contract=style_contract)
            composed = designer.compose(ctx, ds)
            entry_route = udc.navigation.route if udc.navigation and udc.navigation.route else "home"
            screen_id = entry_route.strip("/").replace("/", "_") or "home"
            single_nav = NavigationTopology(
                entry_route=entry_route,
                container="single_screen",
                routes=[entry_route],
                edges=[],
                predictive_back=udc.navigation.predictive_back if udc.navigation else True,
            )
            single_screen = ScreenComposition(
                screen_id=screen_id,
                route=entry_route,
                title=udc.product_context.project_name,
                purpose=f"{udc.product_context.domain} workspace",
                component_ids=[c.id for c in udc.components] or [c.component_id for c in ds.components],
                state_contracts=composed.screens[0].state_contracts if composed.screens else [],
            )
            bundle = composed.model_copy(
                update={
                    "navigation": single_nav,
                    "screens": [single_screen],
                    "contracts": [udc],
                }
            )
    except (OSError, ValueError, RuntimeError) as exc:
        console.print(f"[bold red]✘ Invalid contract/bundle:[/bold red] {exc}")
        raise typer.Exit(code=2) from exc

    out_root = Path(output).resolve() if output is not None else (root / "generated-ui")
    acc_violations: list[str] = []
    kotlin_sources: list[str] = []
    web_diagnostics: list[str] = []
    artifact_digest_parts: list[str] = []
    android_status: Optional[str] = None
    web_status: Optional[str] = None
    failed = False

    if norm_platform in {"android", "dual"}:
        pkg_default = package or f"com.uniforge.{bundle.project_name.lower().replace(' ', '')}"
        app_default = application_id or pkg_default
        cfg = AndroidTargetConfig(mode=ProjectMode.NEW, package_name=pkg_default, application_id=app_default)
        android_out = (out_root / "android") if norm_platform == "dual" else out_root
        gen_kwargs: Dict[str, Any] = {"dry_run": dry_run}
        if "style_contract" in inspect.signature(designer.generate_android).parameters:
            gen_kwargs["style_contract"] = style_contract
        ares = designer.generate_android(bundle, ds, android_out, cfg, **gen_kwargs)
        android_status = ares.status.value
        for art in ares.artifacts:
            artifact_digest_parts.append(f"android:{art.rel_path}:{hashlib.sha256(art.content.encode('utf-8')).hexdigest()}")
            if art.rel_path.endswith(".kt"):
                kotlin_sources.append(art.content)
                acc_violations.extend(check_law_acc_001_kotlin(art.content))
        if ares.status == CompilationStatus.FAILED:
            failed = True

    if norm_platform in {"web", "dual"}:
        web_out = None if dry_run else ((out_root / "web") if norm_platform == "dual" else out_root)
        wres = WebTypeScriptCompiler().compile(
            bundle,
            ds,
            style_contract=style_contract,
            output_dir=web_out,
        )
        web_status = wres.status
        web_diagnostics.extend(wres.diagnostics)
        acc_violations.extend(wres.diagnostics)
        for rel_path, content in wres.artifacts.items():
            artifact_digest_parts.append(f"web:{rel_path}:{hashlib.sha256(content.encode('utf-8')).hexdigest()}")
        if wres.status == "FAILED":
            failed = True

    if acc_violations:
        failed = True

    qa_report = inspect_layout_bounds(
        (),
        kotlin_sources=kotlin_sources,
        budget_no_blur=(style_contract.a11y_floor == "budget_no_blur"),
    )
    sanitized = PatternSanitizer.sanitize_and_score(
        bundle.bundle_id,
        bundle.project_name,
        bundle.model_dump_json(),
    )
    if not sanitized.sanitization_verified:
        qa_report.passed = False
        qa_report.violations.extend(f"PATTERN_SANITIZER_LEAK: {f}" for f in sanitized.leak_findings)
    if web_diagnostics:
        qa_report.passed = False
        qa_report.violations.extend(f"WEB_COMPILER_DIAGNOSTIC: {d}" for d in web_diagnostics)
    if failed:
        qa_report.passed = False

    qa_verdict = "PASS" if (qa_report.passed and not failed) else "BLOCKED"
    if not dry_run:
        artifact_sha256 = hashlib.sha256(
            "\n".join(sorted(artifact_digest_parts)).encode("utf-8")
        ).hexdigest()
        write_ui_qa_proof(
            root,
            style_pack_id=style_contract.style_pack_id.value,
            report=qa_report,
            gates={
                "pattern_sanitizer": "PASS" if sanitized.sanitization_verified else "BLOCKED",
                "law_acc_001": "PASS" if (qa_report.currency_float_violations == 0 and not web_diagnostics) else "BLOCKED",
                "reference_free_qa": qa_verdict,
            },
            artifact_sha256=artifact_sha256,
        )

    payload = {
        "style_pack_id": style_contract.style_pack_id.value,
        "platform": norm_platform,
        "android_status": android_status,
        "web_status": web_status,
        "law_acc_001_violations": acc_violations,
        "qa_verdict": qa_verdict,
        "dry_run": dry_run,
        "output_dir": str(out_root),
    }
    if json_out:
        typer.echo(json.dumps(payload, indent=2))
    else:
        status_label = "FAILED" if (failed or qa_verdict != "PASS") else "SUCCESS"
        console.print(
            f"[bold {'red' if (failed or qa_verdict != 'PASS') else 'green'}]✓ Scaffold {status_label}:[/bold {'red' if (failed or qa_verdict != 'PASS') else 'green'}] "
            f"style={style_contract.style_pack_id.value}, platform={norm_platform}, "
            f"qa_verdict={qa_verdict}, acc_violations={len(acc_violations)}"
        )

    if failed or qa_verdict != "PASS":
        raise typer.Exit(code=1)


__all__ = [
    "app",
    "contract_app",
    "contract_validate_cmd",
    "design_system_app",
    "ds_generate_cmd",
    "integrations_app",
    "integrations_health_cmd",
    "integrations_inspect_cmd",
    "integrations_list_cmd",
    "integrations_verify_cmd",
    "ui_analyze_cmd",
    "ui_app",
    "ui_audit_cmd",
    "ui_generate_cmd",
    "ui_knowledge_cmd",
    "ui_learn_cmd",
    "ui_scaffold_cmd",
    "ui_status_cmd",
    "ui_style_init_cmd",
    "ui_style_questions_cmd",
    "ui_style_switch_cmd",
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
