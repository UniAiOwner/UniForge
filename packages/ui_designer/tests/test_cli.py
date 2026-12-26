"""CLI integration and adversarial tests for `uniforge ui` and preserved `uniforge design`."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from uniforge.cli import app
from ui_designer.core.models import LayerId


def _valid_contract_dict() -> dict:
    return {
        "contract_version": "1.0",
        "contract_id": "udc.uniforge.dashboard.v1",
        "product_context": {"project_name": "UniForge", "domain": "DEV_TOOLING"},
        "architecture": {
            "applicable_layers": [layer.value for layer in LayerId if layer != LayerId.L11],
            "excluded_layers": {"L11": "Developer console has no camera hardware."},
        },
        "states": ["loading", "content", "empty", "error"],
    }


def test_root_ui_and_legacy_design_help() -> None:
    runner = CliRunner()
    root_res = runner.invoke(app, ["--help"])
    assert root_res.exit_code == 0
    assert "ui" in root_res.stdout
    assert "design" in root_res.stdout

    ui_help = runner.invoke(app, ["ui", "--help"])
    assert ui_help.exit_code == 0
    assert "contract" in ui_help.stdout
    assert "status" in ui_help.stdout

    design_help = runner.invoke(app, ["design", "--help"])
    assert design_help.exit_code == 0
    assert "generate" in design_help.stdout
    assert "audit" in design_help.stdout


def test_ui_status_json() -> None:
    runner = CliRunner()
    res = runner.invoke(app, ["ui", "status", "--json"])
    assert res.exit_code == 0
    payload = json.loads(res.stdout)
    assert payload["pillar"] == "UniUiDesigner"
    assert payload["phase"] == "P6"
    assert payload["status"] == "READY"


def test_contract_validate_json_and_yaml_without_mutating_source(tmp_path: Path) -> None:
    runner = CliRunner()
    json_file = tmp_path / "screen.udc.json"
    original_json = json.dumps(_valid_contract_dict(), indent=2)
    json_file.write_text(original_json, encoding="utf-8")

    res_json = runner.invoke(app, ["ui", "contract", "validate", str(json_file), "--json"])
    assert res_json.exit_code == 0
    assert json.loads(res_json.stdout)["valid"] is True
    assert json_file.read_text(encoding="utf-8") == original_json

    yaml_file = tmp_path / "screen.udc.yaml"
    yaml_file.write_text(
        "\n".join(
            [
                'contract_version: "1.0"',
                'contract_id: "udc.uniforge.yaml.v1"',
                "product_context:",
                '  project_name: "UniForge"',
                "architecture:",
                "  applicable_layers:",
                *[f"    - {layer.value}" for layer in LayerId],
                "states:",
                "  - loading",
                "  - content",
            ]
        ),
        encoding="utf-8",
    )
    res_yaml = runner.invoke(app, ["ui", "contract", "validate", str(yaml_file), "--json"])
    assert res_yaml.exit_code == 0
    assert json.loads(res_yaml.stdout)["valid"] is True


def test_contract_validate_rejects_invalid_and_hostile_files(tmp_path: Path) -> None:
    runner = CliRunner()

    missing = tmp_path / "missing.json"
    assert runner.invoke(app, ["ui", "contract", "validate", str(missing)]).exit_code != 0

    bad_ext = tmp_path / "contract.txt"
    bad_ext.write_text("{}", encoding="utf-8")
    assert runner.invoke(app, ["ui", "contract", "validate", str(bad_ext)]).exit_code != 0

    bad_json = tmp_path / "broken.json"
    bad_json.write_text("{broken", encoding="utf-8")
    assert runner.invoke(app, ["ui", "contract", "validate", str(bad_json)]).exit_code != 0

    bad_yaml = tmp_path / "broken.yaml"
    bad_yaml.write_text("contract_version: [unclosed", encoding="utf-8")
    assert runner.invoke(app, ["ui", "contract", "validate", str(bad_yaml)]).exit_code != 0

    invalid_udc = tmp_path / "invalid.udc.json"
    invalid_udc.write_text(json.dumps({"contract_version": "9.0"}), encoding="utf-8")
    res = runner.invoke(app, ["ui", "contract", "validate", str(invalid_udc), "--json"])
    assert res.exit_code != 0
    assert json.loads(res.stdout)["valid"] is False
