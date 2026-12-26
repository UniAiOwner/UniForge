"""Tests for UniUiDesigner canonical entrypoint, import isolation, and Genesis compatibility."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from uniforge.genesis import VisionGenesisArchitect
from ui_designer import UniDesignContract, UniUiDesigner
from ui_designer.core.models import CapabilityStatus, LayerId


def test_designer_health_and_honest_capabilities() -> None:
    designer = UniUiDesigner()
    status = designer.health()
    assert status.pillar == "UniUiDesigner"
    assert status.pillar_number == 10
    assert status.phase == "P6"
    assert status.status == "READY"

    by_name = {cap.name: cap for cap in status.capabilities}
    assert by_name["udc_v1_validation"].status == CapabilityStatus.IMPLEMENTED
    assert by_name["wcag_color_engine"].status == CapabilityStatus.IMPLEMENTED
    assert by_name["14_layer_audit_engine"].status == CapabilityStatus.IMPLEMENTED
    assert by_name["static_accessibility_analysis"].status == CapabilityStatus.IMPLEMENTED
    assert by_name["audit_report_generation"].status == CapabilityStatus.IMPLEMENTED
    assert by_name["android_compose_compiler"].status == CapabilityStatus.IMPLEMENTED


def test_designer_validates_contract_mapping() -> None:
    designer = UniUiDesigner()
    res = designer.validate_contract(
        {
            "contract_version": "1.0",
            "contract_id": "udc.unimed.batch.v1",
            "product_context": {"project_name": "UniMed", "domain": "PHARMACY"},
            "architecture": {
                "applicable_layers": [layer.value for layer in LayerId],
                "excluded_layers": {},
            },
            "states": ["loading", "content", "empty", "error"],
        }
    )
    assert res.valid is True
    assert res.contract_id == "udc.unimed.batch.v1"
    assert UniDesignContract.__name__ == "UniDesignContract"


def test_import_isolation_has_no_external_side_effects(tmp_path: Path) -> None:
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import sys; "
                "from ui_designer import UniUiDesigner, UniDesignContract; "
                "blocked = [m for m in ('unimemory', 'univerify', 'uniexec', 'unibus', 'uniwatch', 'sqlite3') if m in sys.modules]; "
                "assert not blocked, f'Unexpected imports: {blocked}'; "
                "d = UniUiDesigner(); assert d.health().status == 'READY'"
            ),
        ],
        cwd=str(tmp_path),
        env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")},
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert list(tmp_path.iterdir()) == []


def test_genesis_suggest_ui_ux_compatibility() -> None:
    architect = VisionGenesisArchitect()
    bp = architect.generate_blueprint(
        "Offline mobile pharmacy inventory and billing app",
        project_name="UniMed",
    )
    assert "Primary" in bp.ui_ux.color_palette
    assert len(bp.ui_ux.screens) >= 1
