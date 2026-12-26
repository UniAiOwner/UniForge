"""Direct contract tests for modularized ui_designer submodules."""

from __future__ import annotations

from pathlib import Path

from ui_designer.android.camera_generator import CameraGenerator
from ui_designer.android.camera_permission_templates import (
    render_gs1_parser_kt,
    render_permission_fsm_kt,
)
from ui_designer.android.camera_scanner_template import render_scanner_pane_kt
from ui_designer.cli import ui_app
from ui_designer.cli_ops import integrations_app, verify_app, workflow_app
from ui_designer.core.designer import UniUiDesigner
from ui_designer.core.designer_capabilities import get_canonical_capabilities
from ui_designer.core.designer_visual_mixin import DesignerVisualAndAutonomousMixin
from ui_designer.core.models import LayerFinding, LayerId, LayerStatus
from ui_designer.verification.layer_audit import LayerAuditEngine
from ui_designer.verification.layer_audit_corpus import (
    _SourceCorpus,
    _aggregate_static_status,
    _sha256_bytes,
)
from ui_designer.verification.layer_audit_evaluators import LayerEvaluatorsMixin


def test_layer_audit_submodules_contract(tmp_path: Path) -> None:
    (tmp_path / "MainActivity.kt").write_text("class MainActivity", encoding="utf-8")
    corpus = _SourceCorpus(tmp_path, max_file_bytes=65536)
    assert len(corpus.kt_files) == 1
    assert len(_sha256_bytes(b"ui_designer")) == 16
    assert _aggregate_static_status([], LayerStatus.PASS) == LayerStatus.PASS
    assert issubclass(LayerAuditEngine, LayerEvaluatorsMixin)
    findings, unsupported, _ = LayerAuditEngine()._eval_l01(corpus)
    assert isinstance(findings, list) and all(isinstance(f, LayerFinding) for f in findings)
    assert unsupported == []
    assert LayerId.L01.value == "L01"


def test_designer_submodules_contract() -> None:
    caps = get_canonical_capabilities()
    assert len(caps) >= 15
    assert any(c.name == "14_layer_audit_engine" for c in caps)
    assert issubclass(UniUiDesigner, DesignerVisualAndAutonomousMixin)
    assert UniUiDesigner().get_capabilities() == caps


def test_camera_template_submodules_contract() -> None:
    pkg = "com.example.pharmacy"
    fsm_kt = render_permission_fsm_kt(pkg)
    gs1_kt = render_gs1_parser_kt(pkg)
    pane_kt = render_scanner_pane_kt(pkg, app_name="MedPOS")
    assert f"package {pkg}.camera" in fsm_kt
    assert "class CameraPermissionStateMachine" in fsm_kt
    assert "object Gs1DataMatrixParser" in gs1_kt
    assert "fun CameraScannerPane(" in pane_kt
    assert "MedPOS uses your rear camera" in pane_kt
    emitted = CameraGenerator().emit_files(pkg, app_name="MedPOS")
    assert [content for _, content in emitted] == [fsm_kt, gs1_kt, pane_kt]


def test_cli_ops_submodule_contract() -> None:
    registered_groups = {group.name for group in ui_app.registered_groups}
    assert {"verify", "integrations", "workflow"}.issubset(registered_groups)
    assert verify_app.info.name == "verify"
    assert integrations_app.info.name == "integrations"
    assert workflow_app.info.name == "workflow"
