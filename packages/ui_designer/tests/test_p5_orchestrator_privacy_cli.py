"""Tests for P5 Orchestrator, Privacy/Permission Scrutiny (UniMed), 3 Target Apps, and CLI."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image
from typer.testing import CliRunner

from uniforge.cli import app
from ui_designer import UniUiDesigner
from ui_designer.android.ir import AndroidTargetConfig, ProjectMode
from ui_designer.core.models import LayerStatus, TargetPlatform
from ui_designer.design_intelligence.style_gate import ProjectStyleContract, save_style_lock


def test_p5_three_target_apps_honest_unverified_and_unimed_camera_scrutiny(tmp_path: Path) -> None:
    designer = UniUiDesigner()
    targets = [
        ("UniRetail", "Offline-first retail POS billing, inventory and GST receipt with barcode scanner"),
        ("UniMed", "Pharmacy ERP with medicine batch inventory, FEFO expiry alerts and GS1 DataMatrix scanner"),
        ("UniForge", "Developer tooling workspace dashboard with task DAG and review telemetry"),
    ]
    for name, brief in targets:
        ctx = designer.build_product_context(brief, project_name=name, platforms=[TargetPlatform.ANDROID])
        ds = designer.generate_design_system(ctx)
        bundle = designer.compose(ctx, ds)
        out_dir = tmp_path / name.lower()
        cfg = AndroidTargetConfig(
            mode=ProjectMode.NEW,
            package_name=f"com.uniforge.{name.lower()}",
            application_id=f"com.uniforge.{name.lower()}",
        )
        designer.generate_android(bundle, ds, out_dir, cfg)
        save_style_lock(out_dir, ProjectStyleContract(project_name=name))
        rep = designer.verify_android_runtime(bundle.contracts[0], out_dir)

        assert rep.build_gate.status.value in {"BUILD_PASS", "BUILD_BLOCKED_TOOLING", "BUILD_NOT_APPLICABLE"}
        assert rep.overall_runtime_status == LayerStatus.UNVERIFIED
        assert len(rep.screenshots) == 0

        if name == "UniMed":
            checks = {p["check"]: p for p in rep.privacy_findings}
            assert checks["flag_secure_policy"]["static_status"] == LayerStatus.PASS.value
            assert checks["flag_secure_policy"]["runtime_status"] == LayerStatus.UNVERIFIED.value
            # P8.4: CAMERA declared in manifest now paired with CameraX + rationale UI
            assert checks["camera_least_privilege"]["static_status"] == LayerStatus.PASS.value


def test_p5_cli_verify_commands(tmp_path: Path) -> None:
    runner = CliRunner()
    assert runner.invoke(app, ["ui", "verify", "--help"]).exit_code == 0

    env_res = runner.invoke(app, ["ui", "verify", "environment", "--json"])
    assert env_res.exit_code == 0
    assert "ready_device_serials" in json.loads(env_res.stdout)

    b = tmp_path / "b.png"
    s = tmp_path / "s.png"
    Image.new("RGB", (32, 32), (10, 20, 30)).save(b)
    Image.new("RGB", (32, 32), (10, 20, 30)).save(s)
    vis_res = runner.invoke(app, ["ui", "verify", "visual", "-s", str(s), "-b", str(b), "--json"])
    assert vis_res.exit_code == 0
    assert json.loads(vis_res.stdout)["status"] == "VISUAL_PASS"
