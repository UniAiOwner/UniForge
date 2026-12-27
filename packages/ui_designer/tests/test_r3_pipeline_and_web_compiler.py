"""Phase R3.1–R3.2 & R3.4 Tests: Style Gate Wiring, Law ACC-001 Compiler Guard, UniUI-AST & WebTypeScriptCompiler."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest
from typer.testing import CliRunner

from ui_designer.android.compiler import AndroidComposeCompiler
from ui_designer.android.ir import CompilationStatus
from ui_designer.autonomous.generation import AutonomousGenerationEngine
from ui_designer.autonomous.models import ApplicationBrief, GenerationRequest
from ui_designer.autonomous.orchestrator import AutonomousEngineeringOrchestrator
from ui_designer.cli import ui_app
from ui_designer.core.designer import UniUiDesigner
from ui_designer.design_intelligence.style_gate import (
    ProjectStyleContract,
    StyleLockMissingError,
    StylePackId,
)
from ui_designer.web import (
    UniUiAstTree,
    WebTypeScriptCompiler,
    build_uniui_ast,
    check_law_acc_001_typescript,
)


def test_r3_designer_and_generation_use_explicit_style_contract(
    style_lock_fixture: tuple[Path, ProjectStyleContract],
) -> None:
    repo_dir, style_contract = style_lock_fixture
    designer = UniUiDesigner()
    ctx = designer.build_product_context("Mobile retail POS billing", project_name="UniRetailTest")
    ds = designer.generate_design_system(ctx, style_contract=style_contract)

    assert ds.dtcg_tokens["$extensions"]["uniforge.style_pack"] == StylePackId.TACTILE_25D.value
    assert ds.dtcg_tokens["semantic"]["touch"]["min-target"]["$value"] == "56dp"
    assert ds.typography.tabular_numerals_required is True

    bundle = designer.compose(ctx, ds)
    from ui_designer.autonomous.planning import ApplicationPlanningEngine
    from ui_designer.autonomous.requirements import RequirementsIntelligenceEngine

    brief = ApplicationBrief(
        app_name="UniRetailTest",
        purpose="Offline-first retail POS billing with GST invoices",
        package_name="com.uniforge.uniretailtest",
        domain="RETAIL_POS",
    )
    reqs, errs = RequirementsIntelligenceEngine().analyze(brief)
    assert not errs
    plan = ApplicationPlanningEngine().build_plan(brief, reqs)

    ws = repo_dir / "gen_ws"
    manifest = AutonomousGenerationEngine().generate(
        GenerationRequest(
            run_id="run-r3-test",
            workspace_dir=str(ws),
            contract=plan.application_contract,
            input_checksum="chk-r3",
            style_contract=style_contract,
        )
    )
    assert len(manifest.artifacts) > 0
    assert bundle.project_name == "UniRetailTest"


def test_r3_orchestrator_strict_style_lock_vs_legacy_default(
    tmp_path: Path,
    style_lock_fixture: tuple[Path, ProjectStyleContract],
) -> None:
    brief = ApplicationBrief(
        app_name="ShopPos",
        purpose="Offline-first retail POS billing with GST",
        package_name="com.uniforge.shoppos",
        domain="RETAIL_POS",
    )
    # Strict mode fails closed when .unigov/ui_style_lock.json is missing
    strict_orch = AutonomousEngineeringOrchestrator(require_style_lock=True)
    with pytest.raises(StyleLockMissingError):
        strict_orch.execute(brief, tmp_path / "missing_lock_ws")

    # Strict mode succeeds when style_lock_fixture is present
    locked_dir, _ = style_lock_fixture
    run = strict_orch.execute(brief, locked_dir)
    assert run.certification is not None
    assert run.source_manifest is not None


def test_r3_cli_scaffold_enforces_style_lock_and_compiles_dual_target(
    tmp_path: Path,
    style_lock_fixture: tuple[Path, ProjectStyleContract],
) -> None:
    designer = UniUiDesigner()
    analysis = designer.analyze("Retail POS billing with GST invoices", project_name="UniRetailTest")
    bundle = analysis["udc_bundle"]
    bundle_file = tmp_path / "bundle.json"
    bundle_file.write_text(bundle.model_dump_json(indent=2), encoding="utf-8")

    runner = CliRunner()
    # Missing style lock -> exit code 2
    empty_repo = tmp_path / "empty_repo"
    empty_repo.mkdir()
    res_missing = runner.invoke(
        ui_app,
        ["scaffold", "--repo", str(empty_repo), "--contract", str(bundle_file), "--dry-run"],
    )
    assert res_missing.exit_code == 2

    # Present style lock -> dual-target compilation succeeds
    locked_repo, _ = style_lock_fixture
    out_dir = tmp_path / "scaffold_out"
    res_ok = runner.invoke(
        ui_app,
        [
            "scaffold",
            "--repo",
            str(locked_repo),
            "--contract",
            str(bundle_file),
            "--output",
            str(out_dir),
            "--platform",
            "dual",
            "--json",
        ],
    )
    assert res_ok.exit_code == 0, res_ok.stdout
    payload = json.loads(res_ok.stdout)
    assert payload["style_pack_id"] == StylePackId.TACTILE_25D.value
    assert payload["law_acc_001_violations"] == []
    assert (out_dir / "web" / "src" / "styles" / "uniui-tokens.css").is_file()
    assert (out_dir / "web" / "src" / "index.ts").is_file()


def test_r3_android_compiler_law_acc_001_fails_closed(tmp_path: Path) -> None:
    designer = UniUiDesigner()
    analysis = designer.analyze("Retail POS billing", project_name="AccTest")
    bundle = analysis["udc_bundle"]
    ds = analysis["design_system"]

    compiler = AndroidComposeCompiler()
    with patch.object(
        compiler.screen_gen,
        "emit_screen_file",
        return_value=("ui/screens/BadScreen.kt", "package com.test\nfun BadScreen(pricePaise: Double) {}\n"),
    ):
        res = compiler.compile(bundle, ds)
        assert res.status == CompilationStatus.FAILED
        assert any(d.code == "LAW-ACC-001" for d in res.diagnostics)

        # generate() must fail closed without writing files
        out_dir = tmp_path / "should_not_write"
        gen_res = compiler.generate(bundle, ds, out_dir)
        assert gen_res.status == CompilationStatus.FAILED
        assert not out_dir.exists()


def test_r3_web_ast_and_typescript_compiler_enforces_law_acc_001(
    style_lock_fixture: tuple[Path, ProjectStyleContract],
) -> None:
    repo_dir, style_contract = style_lock_fixture
    designer = UniUiDesigner()
    ctx = designer.build_product_context("Retail POS billing", project_name="WebPos")
    ds = designer.generate_design_system(ctx, style_contract=style_contract)
    bundle = designer.compose(ctx, ds)

    ast_tree = build_uniui_ast(bundle, ds, style_contract=style_contract)
    assert isinstance(ast_tree, UniUiAstTree)
    assert ast_tree.style_pack_id == StylePackId.TACTILE_25D.value
    assert ast_tree.min_touch_dp == 56
    assert len(ast_tree.screens) == len(bundle.screens)

    web_out = repo_dir / "web_out"
    res = WebTypeScriptCompiler().compile(
        bundle,
        ds,
        style_contract=style_contract,
        output_dir=web_out,
    )
    assert res.status == "SUCCESS"
    assert res.diagnostics == []
    css_text = (web_out / "src" / "styles" / "uniui-tokens.css").read_text(encoding="utf-8")
    assert "--uni-style-pack: pack_tactile_25d;" in css_text
    assert "--uni-touch-min: 56px;" in css_text

    # Verify TypeScript Law ACC-001 guard rejects float currency
    bad_ts = "const totalAmount = parseFloat('12.34');\nconst price = 10.50;\n"
    viols = check_law_acc_001_typescript(bad_ts)
    assert len(viols) >= 2


def test_r3_cli_scaffold_single_udc_builds_single_screen_and_writes_qa_proof(
    tmp_path: Path,
    style_lock_fixture: tuple[Path, ProjectStyleContract],
) -> None:
    designer = UniUiDesigner()
    analysis = designer.analyze("Retail POS billing with GST invoices", project_name="SingleScreenPos")
    single_udc = analysis["udc_bundle"].contracts[0]
    udc_file = tmp_path / "single_udc.json"
    udc_file.write_text(single_udc.model_dump_json(indent=2), encoding="utf-8")

    locked_repo, _ = style_lock_fixture
    out_dir = tmp_path / "single_out"
    runner = CliRunner()
    with patch.object(
        WebTypeScriptCompiler,
        "compile",
        wraps=WebTypeScriptCompiler().compile,
    ) as spy_compile:
        res = runner.invoke(
            ui_app,
            [
                "scaffold",
                "--repo",
                str(locked_repo),
                "--contract",
                str(udc_file),
                "--output",
                str(out_dir),
                "--platform",
                "web",
                "--json",
            ],
        )
    assert res.exit_code == 0, res.stdout
    payload = json.loads(res.stdout)
    assert payload["qa_verdict"] == "PASS"

    compiled_bundle = spy_compile.call_args[0][0]
    assert compiled_bundle.navigation.container == "single_screen"
    assert len(compiled_bundle.navigation.routes) == 1
    assert compiled_bundle.navigation.edges == []
    assert len(compiled_bundle.screens) == 1

    proof = json.loads((locked_repo / ".unigov" / "ui_qa_proof.json").read_text(encoding="utf-8"))
    assert proof["verdict"] == "PASS"
    assert proof["status"] == "PASS"


def test_r3_cli_scaffold_qa_failure_writes_blocked_proof_and_exits_1(
    tmp_path: Path,
    style_lock_fixture: tuple[Path, ProjectStyleContract],
) -> None:
    from ui_designer.web.compiler import WebCompilationResult

    designer = UniUiDesigner()
    analysis = designer.analyze("Retail POS billing", project_name="BlockedScaffold")
    bundle = analysis["udc_bundle"]
    ds = analysis["design_system"]
    bundle_file = tmp_path / "bundle.json"
    bundle_file.write_text(bundle.model_dump_json(indent=2), encoding="utf-8")

    locked_repo, style_contract = style_lock_fixture
    ast_tree = build_uniui_ast(bundle, ds, style_contract=style_contract)
    out_dir = tmp_path / "blocked_out"
    runner = CliRunner()
    with patch.object(
        WebTypeScriptCompiler,
        "compile",
        return_value=WebCompilationResult(
            compilation_id="comp-blocked",
            status="FAILED",
            project_name="BlockedScaffold",
            style_pack_id=style_contract.style_pack_id.value,
            ast=ast_tree,
            diagnostics=["LAW-ACC-001: float currency in generated TS"],
            artifacts={},
        ),
    ):
        res = runner.invoke(
            ui_app,
            [
                "scaffold",
                "--repo",
                str(locked_repo),
                "--contract",
                str(bundle_file),
                "--output",
                str(out_dir),
                "--platform",
                "web",
                "--json",
            ],
        )
    assert res.exit_code == 1
    payload = json.loads(res.stdout)
    assert payload["qa_verdict"] == "BLOCKED"
    proof = json.loads((locked_repo / ".unigov" / "ui_qa_proof.json").read_text(encoding="utf-8"))
    assert proof["verdict"] == "BLOCKED"


def test_r3_fail_closed_defaults_p5_and_visual_feedback(tmp_path: Path) -> None:
    from ui_designer.autonomous.models import AutonomyLevel
    from ui_designer.autonomous.visual_feedback import VisualFeedbackController
    from ui_designer.verification.orchestrator import P5RuntimeOrchestrator

    designer = UniUiDesigner()
    analysis = designer.analyze("Retail POS billing", project_name="FailClosedDefault")
    contract = analysis["udc_bundle"].contracts[0]

    with pytest.raises(StyleLockMissingError):
        P5RuntimeOrchestrator().verify(contract, tmp_path / "no_lock_p5")

    plan = designer.plan_application_from_brief(
        ApplicationBrief(
            app_name="FailClosedDefault",
            package_name="com.uniforge.failcloseddefault",
            purpose="Retail POS",
            screen_names=["Home"],
        )
    )
    with pytest.raises(StyleLockMissingError):
        VisualFeedbackController().run_feedback_loop(
            tmp_path / "no_lock_vfb",
            plan,
            autonomy_level=AutonomyLevel.LEVEL_2_GENERATE,
        )
