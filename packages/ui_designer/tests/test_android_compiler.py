"""Tests for P4 AndroidComposeCompiler, ThemeGenerator, ComponentCompiler, CLI, and Determinism."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

from typer.testing import CliRunner

from uniforge.cli import app
from ui_designer import UniUiDesigner
from ui_designer.android.ir import AndroidTargetConfig, CompilationStatus, ProjectMode
from ui_designer.core.models import LayerStatus


def test_compile_and_generate_android_new_mode_determinism_and_cli(tmp_path: Path) -> None:
    designer = UniUiDesigner()
    analysis = designer.analyze(
        "Offline-first mobile retail POS billing with barcode scanner and GST receipt",
        project_name="UniRetail",
    )
    bundle = analysis["udc_bundle"]
    ds = analysis["design_system"]

    cfg = AndroidTargetConfig(
        mode=ProjectMode.NEW,
        package_name="com.uniforge.uniretail",
        application_id="com.uniforge.uniretail",
    )
    comp1 = designer.compile_android(bundle, ds, cfg)
    comp2 = designer.compile_android(bundle, ds, cfg)
    assert comp1.status == CompilationStatus.SUCCESS
    assert [(a.rel_path, a.sha256) for a in comp1.artifacts] == [(a.rel_path, a.sha256) for a in comp2.artifacts]

    out_dir = tmp_path / "uniretail_android"
    gen = designer.generate_android(bundle, ds, out_dir, cfg)
    assert gen.status in {CompilationStatus.SUCCESS, CompilationStatus.SUCCESS_WITH_WARNINGS}
    assert gen.android_compliance_passed is True
    assert gen.p2_audit_runtime_status == LayerStatus.UNVERIFIED
    assert "UNVERIFIED" in gen.gradle_build_status

    manifest = out_dir / "app" / "src" / "main" / "AndroidManifest.xml"
    assert manifest.is_file()
    ET.fromstring(manifest.read_text(encoding="utf-8"))
    assert (out_dir / "settings.gradle.kts").is_file()
    assert (out_dir / "app" / "build.gradle.kts").is_file()

    # CLI test
    runner = CliRunner()
    assert runner.invoke(app, ["ui", "generate", "--help"]).exit_code == 0

    bundle_file = tmp_path / "bundle.json"
    bundle_file.write_text(bundle.model_dump_json(indent=2), encoding="utf-8")
    cli_out = tmp_path / "cli_android"
    cli_res = runner.invoke(
        app,
        [
            "ui",
            "generate",
            "--platform",
            "android",
            "--contract",
            str(bundle_file),
            "--output",
            str(cli_out),
            "--package",
            "com.uniforge.cliret",
            "--format",
            "json",
        ],
    )
    assert cli_res.exit_code == 0
    assert json.loads(cli_res.stdout)["android_compliance_passed"] is True
    assert (cli_out / "generated" / "compiler_manifest.json").is_file()
