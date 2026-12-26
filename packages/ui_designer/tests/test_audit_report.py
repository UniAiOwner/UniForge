"""Tests for JSON/Markdown audit reports and `uniforge ui audit` CLI."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from uniforge.cli import app
from ui_designer import UniUiDesigner
from ui_designer.artifacts.audit_report import format_audit_json, format_audit_markdown
from ui_designer.core.models import LayerId


def _write_contract_file(path: Path) -> Path:
    payload = {
        "contract_version": "1.0",
        "contract_id": "udc.cli.audit.v1",
        "product_context": {"project_name": "CliAuditApp"},
        "architecture": {
            "applicable_layers": [layer.value for layer in LayerId if layer != LayerId.L11],
            "excluded_layers": {"L11": "No hardware sensors or camera on screen."},
        },
        "states": ["loading", "content"],
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def test_json_and_markdown_report_formatting(tmp_path: Path) -> None:
    target = tmp_path / "proj"
    target.mkdir()
    (target / "Screen.kt").write_text('@Composable fun Screen() { Text("loading content") }', encoding="utf-8")
    contract_file = _write_contract_file(tmp_path / "contract.udc.json")

    report = UniUiDesigner().audit(contract_file, target)
    parsed_json = json.loads(format_audit_json(report))
    assert parsed_json["contract_id"] == "udc.cli.audit.v1"
    assert len(parsed_json["layers"]) == 14

    md = format_audit_markdown(report)
    assert "# UniUiDesigner 14-Layer Audit" in md
    assert "## Layer Summary" in md
    assert "## Runtime Verification Gaps" in md
    assert "NOT_APPLICABLE" in md


def test_cli_ui_audit_formats_and_exit_codes(tmp_path: Path) -> None:
    runner = CliRunner()
    target = tmp_path / "app_src"
    target.mkdir()
    # Missing tokens/Theme.kt triggers L02 FAIL
    (target / "OnlyUi.kt").write_text("@Composable fun OnlyUi() {}", encoding="utf-8")
    contract_file = _write_contract_file(tmp_path / "c.udc.json")

    help_res = runner.invoke(app, ["ui", "audit", "--help"])
    assert help_res.exit_code == 0

    fail_res = runner.invoke(app, ["ui", "audit", str(target), "--contract", str(contract_file), "--format", "json"])
    assert fail_res.exit_code == 1
    assert json.loads(fail_res.stdout)["static_overall_status"] == "FAIL"

    md_out = tmp_path / "report.md"
    ro_res = runner.invoke(
        app,
        [
            "ui",
            "audit",
            str(target),
            "--contract",
            str(contract_file),
            "--format",
            "markdown",
            "--output",
            str(md_out),
            "--report-only",
        ],
    )
    assert ro_res.exit_code == 0
    assert md_out.is_file()
    assert "# UniUiDesigner 14-Layer Audit" in md_out.read_text(encoding="utf-8")

    bad_target = runner.invoke(
        app,
        ["ui", "audit", str(tmp_path / "does_not_exist"), "--contract", str(contract_file)],
    )
    assert bad_target.exit_code == 2
