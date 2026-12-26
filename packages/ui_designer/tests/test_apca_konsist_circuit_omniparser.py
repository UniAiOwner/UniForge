"""Tests for APCA + CIE Tone, Konsist/Circuit/PreviewScanner (audited by KotlinSpecialist), and OmniParser."""

from pathlib import Path
import pytest

from councils.specialists.kotlin_ast import KotlinSpecialist
from ui_designer.architecture.circuit_gen import generate_circuit_screen_pair
from ui_designer.design_system.color_engine import (
    apca_contrast,
    cie_tonal_palette,
    hex_to_cie_tone,
    meets_apca_body,
    meets_apca_large,
)
from ui_designer.verification.konsist_gen import generate_konsist_architecture_test
from ui_designer.visual_intelligence.omniparser_adapter import (
    OmniParserState,
    parse_omniparser_detections,
    probe_omniparser,
)
from ui_designer.visual_qa.runner_adapters import generate_composable_preview_scanner_test


def test_sapc_apca_and_cie_tonal_palette() -> None:
    lc_bow = apca_contrast("#000000", "#FFFFFF")
    lc_wob = apca_contrast("#FFFFFF", "#000000")
    assert lc_bow > 100.0
    assert lc_wob < -100.0
    assert meets_apca_body("#0F172A", "#FFFFFF") is True
    assert meets_apca_body("#94A3B8", "#CBD5E1") is False
    assert meets_apca_large("#000000", "#FFFFFF") is True

    assert hex_to_cie_tone("#000000") == 0.0
    assert hex_to_cie_tone("#FFFFFF") == 100.0
    palette = cie_tonal_palette("#2563EB")
    assert palette[0] == "#000000"
    assert palette[100] == "#FFFFFF"
    assert abs(hex_to_cie_tone(palette[40]) - 40.0) <= 1.5
    assert abs(hex_to_cie_tone(palette[90]) - 90.0) <= 1.5


def test_kotlin_generators_pass_councils_kotlin_specialist() -> None:
    kt_spec = KotlinSpecialist()

    circuit_kt = generate_circuit_screen_pair(
        "com.uniai.pos.billing",
        "Billing",
        state_fields=[("isLoading", "Boolean"), ("totalPaise", "Long")],
    )
    assert "class BillingPresenter" in circuit_kt
    assert "fun BillingUi" in circuit_kt
    assert kt_spec.audit_code(circuit_kt, "BillingScreen.kt").passed is True

    konsist_kt = generate_konsist_architecture_test("com.uniai.pos")
    assert "ArchitectureInvariantsKonsistTest" in konsist_kt
    assert kt_spec.audit_code(konsist_kt, "ArchitectureInvariantsKonsistTest.kt").passed is True

    scanner_kt = generate_composable_preview_scanner_test("com.uniai.pos.qa", "com.uniai.pos.ui")
    assert "AndroidComposablePreviewScanner" in scanner_kt
    assert kt_spec.audit_code(scanner_kt, "AutoPreviewRoborazziTest.kt").passed is True


def test_omniparser_probe_and_dpi_touch_bounds(tmp_path: Path) -> None:
    probe = probe_omniparser(weights_dir=tmp_path / "missing_weights")
    assert probe.state == OmniParserState.UNAVAILABLE

    # At 420 dpi, 126px = 48.0dp (passes); 84px = 32.0dp (fails 48dp interactive bound)
    screen = parse_omniparser_detections(
        raw_elements=[
            {"id": "btn-ok", "type": "button", "content": "Save", "interactivity": True, "bbox": [0, 0, 126, 126]},
            {"id": "btn-tiny", "type": "icon", "content": "X", "interactivity": True, "bbox": [10, 10, 94, 94]},
            {"id": "lbl", "type": "text", "content": "Title", "interactivity": False, "bbox": [0, 0, 40, 20]},
        ],
        image_width_px=1080,
        image_height_px=2400,
        dpi=420.0,
    )
    assert len(screen.elements) == 3
    assert screen.elements[0].meets_48dp_touch is True
    assert screen.sub_48dp_interactive_ids == ["btn-tiny"]

    with pytest.raises(ValueError):
        parse_omniparser_detections([], dpi=0.0)
