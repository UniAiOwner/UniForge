"""Offline smoke tests for ui_designer.cli Typer commands via CliRunner."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image
from typer.testing import CliRunner

from ui_designer.cli import ui_app
from ui_designer.core.models import LayerId


def _write_contract(path: Path) -> Path:
    payload = {
        "contract_version": "1.0",
        "contract_id": "udc.smoke.test.v1",
        "product_context": {"project_name": "SmokeApp", "domain": "RETAIL_POS"},
        "architecture": {
            "applicable_layers": [layer.value for layer in LayerId if layer != LayerId.L11],
            "excluded_layers": {"L11": "No camera hardware in smoke test."},
        },
        "states": ["loading", "content", "empty", "error"],
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def test_cli_help_pages() -> None:
    runner = CliRunner()
    for args in (
        ["--help"],
        ["contract", "--help"],
        ["design-system", "--help"],
        ["verify", "--help"],
        ["integrations", "--help"],
        ["workflow", "--help"],
    ):
        res = runner.invoke(ui_app, args)
        assert res.exit_code == 0, f"Failed --help for {args}: {res.stdout}"


def test_cli_status_and_analyze(tmp_path: Path) -> None:
    runner = CliRunner()
    res_plain = runner.invoke(ui_app, ["status"])
    assert res_plain.exit_code == 0
    assert "UniUiDesigner" in res_plain.stdout

    res_json = runner.invoke(ui_app, ["status", "--json"])
    assert res_json.exit_code == 0
    assert json.loads(res_json.stdout)["status"] == "READY"

    out_dir = tmp_path / "analysis"
    res_analyze = runner.invoke(
        ui_app,
        ["analyze", "Offline retail POS billing app", "--name", "ShopPOS", "--output", str(out_dir), "--json"],
    )
    assert res_analyze.exit_code == 0
    data = json.loads(res_analyze.stdout)
    assert data["product_context"]["project_name"] == "ShopPOS"
    assert (out_dir / "product_context.json").is_file()
    assert (out_dir / "udc_bundle.json").is_file()


def test_cli_design_system_learn_and_knowledge(tmp_path: Path) -> None:
    runner = CliRunner()
    ds_out = tmp_path / "ds"
    res_ds = runner.invoke(ui_app, ["design-system", "generate", "--output", str(ds_out), "--json"])
    assert res_ds.exit_code == 0
    assert json.loads(res_ds.stdout)["validation"]["valid"] is True
    assert (ds_out / "design_tokens.dtcg.json").is_file()
    assert (ds_out / "design_system_spec.json").is_file()

    missing_ctx = runner.invoke(ui_app, ["design-system", "generate", "--context", str(tmp_path / "nope.json")])
    assert missing_ctx.exit_code == 2

    store_path = tmp_path / "store.json"
    doc_path = tmp_path / "guide.html"
    doc_path.write_text("<html><body><h1>POS Layout</h1><p>Touch targets 48dp.</p></body></html>", encoding="utf-8")
    res_learn = runner.invoke(
        ui_app,
        ["learn", "--source", str(doc_path), "--store", str(store_path), "--json"],
    )
    assert res_learn.exit_code == 0
    assert json.loads(res_learn.stdout)["total_trusted"] >= 1

    missing_src = runner.invoke(ui_app, ["learn", "--source", str(tmp_path / "missing.html")])
    assert missing_src.exit_code == 2

    res_know = runner.invoke(ui_app, ["knowledge", "--store", str(store_path), "--json"])
    assert res_know.exit_code == 0
    assert isinstance(json.loads(res_know.stdout), list)


def test_cli_audit_and_generate_smoke(tmp_path: Path) -> None:
    runner = CliRunner()
    contract = _write_contract(tmp_path / "app.udc.json")
    target = tmp_path / "repo"
    target.mkdir()
    report_out = tmp_path / "audit.md"

    res_audit = runner.invoke(
        ui_app,
        ["audit", str(target), "--contract", str(contract), "--format", "markdown", "--output", str(report_out), "--report-only"],
    )
    assert res_audit.exit_code == 0
    assert report_out.is_file()

    bad_fmt = runner.invoke(
        ui_app,
        ["audit", str(target), "--contract", str(contract), "--format", "xml"],
    )
    assert bad_fmt.exit_code == 2

    bad_plat = runner.invoke(
        ui_app,
        ["generate", "--platform", "ios", "--contract", str(contract)],
    )
    assert bad_plat.exit_code == 2

    missing_c = runner.invoke(
        ui_app,
        ["generate", "--contract", str(tmp_path / "missing.udc.json")],
    )
    assert missing_c.exit_code == 2

    gen_out = tmp_path / "android_out"
    res_gen = runner.invoke(
        ui_app,
        ["generate", "--contract", str(contract), "--output", str(gen_out), "--dry-run", "--format", "markdown"],
    )
    assert res_gen.exit_code == 0
    assert "P4 Android Compilation Report" in res_gen.stdout


def test_cli_verify_integrations_and_workflow(tmp_path: Path) -> None:
    runner = CliRunner()

    res_env = runner.invoke(ui_app, ["verify", "environment", "--json"])
    assert res_env.exit_code == 0
    assert "java_available" in json.loads(res_env.stdout)

    img_a = tmp_path / "a.png"
    img_b = tmp_path / "b.png"
    Image.new("RGB", (64, 64), "#FFFFFF").save(img_a, format="PNG")
    Image.new("RGB", (64, 64), "#FFFFFF").save(img_b, format="PNG")
    res_vis_pass = runner.invoke(ui_app, ["verify", "visual", "-s", str(img_a), "-b", str(img_b), "--json"])
    assert res_vis_pass.exit_code == 0

    Image.new("RGB", (64, 64), "#000000").save(img_b, format="PNG")
    res_vis_fail = runner.invoke(ui_app, ["verify", "visual", "-s", str(img_a), "-b", str(img_b), "--json"])
    assert res_vis_fail.exit_code == 1

    res_and_bad = runner.invoke(
        ui_app,
        ["verify", "android", "--project", str(tmp_path / "no_proj"), "--contract", str(tmp_path / "no_c.json")],
    )
    assert res_and_bad.exit_code == 2

    assert runner.invoke(ui_app, ["integrations", "list", "--json"]).exit_code == 0
    assert runner.invoke(ui_app, ["integrations", "health", "--json"]).exit_code == 0
    assert runner.invoke(ui_app, ["integrations", "verify", "--json"]).exit_code == 0
    assert runner.invoke(ui_app, ["integrations", "inspect", "nonexistent_pillar"]).exit_code == 1

    contract = _write_contract(tmp_path / "wf.udc.json")
    res_plan = runner.invoke(ui_app, ["workflow", "plan", "--contract", str(contract), "--governed", "--json"])
    assert res_plan.exit_code == 0
    assert len(json.loads(res_plan.stdout)["stages"]) >= 1

    res_exec_blocked = runner.invoke(
        ui_app,
        [
            "workflow",
            "execute",
            "--contract",
            str(contract),
            "--output",
            str(tmp_path / "wf_out"),
            "--governed",
            "--state-dir",
            str(tmp_path / "wf_state"),
            "--json",
        ],
    )
    assert res_exec_blocked.exit_code == 1
    assert json.loads(res_exec_blocked.stdout)["overall_status"] == "BLOCKED_BY_GOVERNANCE"

    assert runner.invoke(ui_app, ["workflow", "status", "--workflow-id", "missing"]).exit_code == 2
    assert runner.invoke(ui_app, ["workflow", "report", "--workflow-id", "missing"]).exit_code == 2
