"""Offline unit tests for ui_designer.visual_intelligence coverage."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

from ui_designer.core.intelligence_models import MeasurementMethod
from ui_designer.core.models import AuditSeverity
from ui_designer.visual_intelligence.accessibility import VisualAccessibilityAnalyzer
from ui_designer.visual_intelligence.design_mapping import (
    VisualDesignMapper,
    _hex_to_rgb,
    _rgb_distance,
)
from ui_designer.visual_intelligence.evaluation import VisualQualityEvaluator, _boxes_overlap
from ui_designer.visual_intelligence.ingestion import (
    MAX_IMAGE_BYTES,
    VisualIngestionEngine,
    VisualIngestionError,
)
from ui_designer.visual_intelligence.models import (
    BoundingBox,
    DesignTokenMapping,
    VerificationScope,
    VisualAssetMetadata,
    VisualDocument,
    VisualElement,
    VisualElementRole,
    VisualFindingCategory,
    VisualInput,
    VisualSourceKind,
)
from ui_designer.visual_intelligence.structure import (
    VisualStructureExtractor,
    _classify_box,
    _parse_uiautomator_xml,
    rgb_to_hex,
)


def _meta(width: int = 1080, height: int = 2400, dpi: int = 420, flag_secure: bool = False) -> VisualAssetMetadata:
    return VisualAssetMetadata(
        asset_id="vis-test0001",
        source_path="/tmp/mock.png",
        source_kind=VisualSourceKind.RENDERED_PREVIEW,
        format_name="PNG",
        sha256="0" * 64,
        byte_size=1024,
        width=width,
        height=height,
        aspect_ratio=round(width / height, 4),
        density_dpi=dpi,
        has_alpha=False,
        flag_secure_active=flag_secure,
        ingested_at="2026-01-01T00:00:00+00:00",
    )


def _elem(
    eid: str,
    role: VisualElementRole,
    box: BoundingBox,
    *,
    fg: str = "#111827",
    bg: str = "#FFFFFF",
    contrast: float = 12.0,
    parent_region_id: str | None = None,
    xml_class_name: str | None = None,
) -> VisualElement:
    return VisualElement(
        element_id=eid,
        role=role,
        bounds=box,
        parent_region_id=parent_region_id,
        dominant_fg_hex=fg,
        dominant_bg_hex=bg,
        contrast_ratio=contrast,
        xml_class_name=xml_class_name,
        confidence=0.9,
    )


# ---------------------------------------------------------------------------
# 1. Ingestion tests
# ---------------------------------------------------------------------------


def test_ingestion_valid_png_rgba_jpeg_and_svg(tmp_path: Path) -> None:
    engine = VisualIngestionEngine(allowed_root=tmp_path)

    png_path = tmp_path / "alpha.png"
    Image.new("RGBA", (120, 240), (15, 118, 110, 200)).save(png_path, format="PNG")
    meta_png, arr_png = engine.ingest(VisualInput(screen_id="s-png", image_path=str(png_path)))
    assert meta_png.format_name == "PNG"
    assert meta_png.has_alpha is True
    assert (meta_png.width, meta_png.height) == (120, 240)
    assert arr_png.shape == (240, 120, 3)
    assert arr_png.dtype == np.uint8

    jpg_path = tmp_path / "photo.jpeg"
    Image.new("RGB", (200, 100), (240, 240, 240)).save(jpg_path, format="JPEG")
    meta_jpg, arr_jpg = engine.ingest(VisualInput(screen_id="s-jpg", image_path=str(jpg_path)))
    assert meta_jpg.format_name == "JPEG"
    assert meta_jpg.has_alpha is False
    assert arr_jpg.shape == (100, 200, 3)

    svg_sized = tmp_path / "sized.svg"
    svg_sized.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="400px" height="800px"><rect/></svg>', encoding="utf-8")
    meta_svg, arr_svg = engine.ingest(
        VisualInput(screen_id="s-svg", image_path=str(svg_sized), source_kind=VisualSourceKind.SVG_DIAGRAM)
    )
    assert meta_svg.format_name == "SVG"
    assert (meta_svg.width, meta_svg.height) == (400, 800)
    assert arr_svg.shape == (800, 400, 3)

    svg_default = tmp_path / "default.svg"
    svg_default.write_text('<svg xmlns="http://www.w3.org/2000/svg"></svg>', encoding="utf-8")
    meta_def, arr_def = engine.ingest(
        VisualInput(screen_id="s-svg2", image_path=str(svg_default), source_kind=VisualSourceKind.SVG_DIAGRAM)
    )
    assert (meta_def.width, meta_def.height) == (360, 640)
    assert arr_def.shape == (640, 360, 3)


def test_ingestion_error_paths(tmp_path: Path) -> None:
    engine = VisualIngestionEngine(allowed_root=tmp_path)

    sub_dir = tmp_path / "folder"
    sub_dir.mkdir()
    with pytest.raises(VisualIngestionError, match="not a regular file"):
        engine.ingest(VisualInput(screen_id="dir", image_path=str(sub_dir)))

    empty = tmp_path / "empty.png"
    empty.write_bytes(b"")
    with pytest.raises(VisualIngestionError, match="empty"):
        engine.ingest(VisualInput(screen_id="empty", image_path=str(empty)))

    oversized = tmp_path / "huge.png"
    oversized.write_bytes(b"\x00" * (MAX_IMAGE_BYTES + 1))
    with pytest.raises(VisualIngestionError, match="exceeds"):
        engine.ingest(VisualInput(screen_id="huge", image_path=str(oversized)))

    bad_ext = tmp_path / "pic.bmp"
    bad_ext.write_bytes(b"BM123")
    with pytest.raises(VisualIngestionError, match="Unsupported visual format"):
        engine.ingest(VisualInput(screen_id="bmp", image_path=str(bad_ext)))

    bad_jpg = tmp_path / "bad.jpg"
    bad_jpg.write_bytes(b"NOT_JPEG")
    with pytest.raises(VisualIngestionError, match="magic bytes"):
        engine.ingest(VisualInput(screen_id="badjpg", image_path=str(bad_jpg)))

    non_utf8_svg = tmp_path / "bad_enc.svg"
    non_utf8_svg.write_bytes(b"\xff\xfe\x00\x00")
    with pytest.raises(VisualIngestionError, match="valid UTF-8"):
        engine.ingest(VisualInput(screen_id="enc", image_path=str(non_utf8_svg)))

    ext_svg = tmp_path / "ext.svg"
    ext_svg.write_text('<svg xmlns="http://www.w3.org/2000/svg"><image href="https://evil.example/a.png"/></svg>', encoding="utf-8")
    with pytest.raises(VisualIngestionError, match="external resource"):
        engine.ingest(VisualInput(screen_id="ext", image_path=str(ext_svg)))

    malformed_svg = tmp_path / "broken.svg"
    malformed_svg.write_text("<svg><unclosed></svg>", encoding="utf-8")
    with pytest.raises(VisualIngestionError, match="Malformed SVG"):
        engine.ingest(VisualInput(screen_id="mal", image_path=str(malformed_svg)))


# ---------------------------------------------------------------------------
# 2. Structure extraction tests
# ---------------------------------------------------------------------------


def test_rgb_to_hex_and_classify_box() -> None:
    assert rgb_to_hex((-10, 300, 15)) == "#00FF0F"

    assert _classify_box(BoundingBox(x1=0, y1=0, x2=1080, y2=140), 1080, 2400)[0] == VisualElementRole.TOP_BAR
    assert _classify_box(BoundingBox(x1=0, y1=2200, x2=1080, y2=2380), 1080, 2400)[0] == VisualElementRole.NAVIGATION
    assert _classify_box(BoundingBox(x1=40, y1=300, x2=1040, y2=900), 1080, 2400)[0] == VisualElementRole.CARD
    assert _classify_box(BoundingBox(x1=40, y1=950, x2=1040, y2=1100), 1080, 2400)[0] == VisualElementRole.LIST_ITEM
    assert _classify_box(BoundingBox(x1=40, y1=1200, x2=340, y2=1320), 1080, 2400)[0] == VisualElementRole.BUTTON
    assert _classify_box(BoundingBox(x1=40, y1=1400, x2=110, y2=1470), 1080, 2400)[0] == VisualElementRole.ICON
    assert _classify_box(BoundingBox(x1=40, y1=1500, x2=240, y2=1540), 1080, 2400)[0] == VisualElementRole.TEXT_BLOCK


def test_structure_extractor_with_uiautomator_xml_and_flag_secure(tmp_path: Path) -> None:
    img_path = tmp_path / "screen.png"
    img = Image.new("RGB", (720, 1280), "#F8FAFC")
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, 720, 96), fill="#0F766E")
    d.rectangle((40, 160, 680, 560), fill="#FFFFFF", outline="#1E293B", width=4)
    d.rectangle((80, 240, 320, 310), fill="#0F766E")
    d.rectangle((0, 1160, 720, 1280), fill="#1E293B")
    img.save(img_path, format="PNG")

    xml_path = tmp_path / "hierarchy.xml"
    xml_path.write_text(
        '<hierarchy rotation="0">'
        '<node bounds="[80,240][320,310]" text="Pay Now" resource-id="com.app:id/btn_pay" '
        'class="android.widget.Button" clickable="true" />'
        "</hierarchy>",
        encoding="utf-8",
    )

    ingestor = VisualIngestionEngine(allowed_root=tmp_path)
    vin = VisualInput(screen_id="checkout", image_path=str(img_path), ui_hierarchy_xml_path=str(xml_path))
    meta, arr = ingestor.ingest(vin)

    extractor = VisualStructureExtractor()
    regions, elements, xml_count, ocr_used, limitations = extractor.extract(
        visual_input=vin, metadata=meta, rgb_array=arr, enable_ocr=False
    )
    assert xml_count == 1
    assert ocr_used is False
    assert len(regions) >= 2
    assert any(el.xml_resource_id == "com.app:id/btn_pay" and el.ocr_text == "Pay Now" for el in elements)
    assert any(el.parent_region_id is not None for el in elements)
    assert not any("No UIAutomator XML" in lim for lim in limitations)

    # Blank screen with FLAG_SECURE active
    blank = np.full((1280, 720, 3), 0, dtype=np.uint8)
    _, sec_els, _, _, sec_lims = extractor.extract(
        visual_input=VisualInput(screen_id="sec", image_path=str(img_path), flag_secure_active=True),
        metadata=_meta(720, 1280, flag_secure=True),
        rgb_array=blank,
    )
    assert sec_els == []
    assert any("FLAG_SECURE" in lim for lim in sec_lims)

    bad_xml = tmp_path / "xxe.xml"
    bad_xml.write_text("<!DOCTYPE hierarchy><hierarchy/>", encoding="utf-8")
    with pytest.raises(ValueError, match="DOCTYPE"):
        _parse_uiautomator_xml(str(bad_xml))


# ---------------------------------------------------------------------------
# 3. Design mapping tests
# ---------------------------------------------------------------------------


def test_design_mapper_palette_spacing_radius_and_typography() -> None:
    assert _hex_to_rgb("#F0A") == (255, 0, 170)
    assert _rgb_distance("#000000", "#FFFFFF") > 400.0

    arr = np.full((200, 200, 3), 248, dtype=np.uint8)
    arr[:50, :, :] = (15, 118, 110)

    els = [
        _elem("e1", VisualElementRole.TOP_BAR, BoundingBox(x1=0, y1=0, x2=200, y2=48)),
        _elem("e2", VisualElementRole.TEXT_BLOCK, BoundingBox(x1=16, y1=60, x2=180, y2=84)),
        _elem("e3", VisualElementRole.BUTTON, BoundingBox(x1=16, y1=96, x2=140, y2=128)),
    ]

    mapper = VisualDesignMapper()
    mapped = mapper.map_to_tokens(
        screen_id="s1",
        rgb_array=arr,
        elements=els,
        expected_token_colors={"color.bg": "#F8F8F8", "color.primary": "#0F766E", "bad": "invalid"},
        expected_spacing_grid_px=8,
    )
    assert mapped.token_alignment_score == 1.0
    assert mapped.estimated_base_spacing_px == 12
    assert mapped.estimated_corner_radius_px == 8  # button height 32 < 40
    assert mapped.estimated_heading_to_body_ratio == 2.0
    assert any("off the 8px baseline grid" in n for n in mapped.notes)

    neutral = mapper.map_to_tokens(
        screen_id="s2",
        rgb_array=arr,
        elements=[],
        expected_token_colors={},
    )
    assert neutral.token_alignment_score == 0.5
    assert neutral.estimated_corner_radius_px is None
    assert neutral.estimated_heading_to_body_ratio is None


# ---------------------------------------------------------------------------
# 4. Evaluation tests
# ---------------------------------------------------------------------------


def test_quality_evaluator_single_and_suite() -> None:
    evaluator = VisualQualityEvaluator()

    empty_doc = VisualDocument(document_id="d-empty", screen_id="empty", metadata=_meta())
    empty_rep = evaluator.evaluate_single(empty_doc)
    assert empty_rep.hierarchy_score == 0.0
    assert any(f.category == VisualFindingCategory.HIERARCHY for f in empty_rep.findings)

    # Overlapping siblings, edge clipping, missing top bar, misaligned left edges, token drift
    els = [
        _elem("e1", VisualElementRole.CARD, BoundingBox(x1=0, y1=200, x2=600, y2=500)),
        _elem("e2", VisualElementRole.CARD, BoundingBox(x1=12, y1=220, x2=612, y2=520)),
        _elem("e3", VisualElementRole.LIST_ITEM, BoundingBox(x1=24, y1=560, x2=700, y2=660)),
        _elem("e4", VisualElementRole.BUTTON, BoundingBox(x1=36, y1=700, x2=300, y2=780)),
        _elem("e5", VisualElementRole.TEXT_BLOCK, BoundingBox(x1=48, y1=820, x2=400, y2=880)),
    ]
    assert _boxes_overlap(els[0], els[1]) is True
    assert _boxes_overlap(
        _elem("p", VisualElementRole.CARD, BoundingBox(x1=0, y1=0, x2=100, y2=100)),
        _elem("c", VisualElementRole.BUTTON, BoundingBox(x1=10, y1=10, x2=80, y2=50), parent_region_id="p"),
    ) is False

    drift_doc = VisualDocument(
        document_id="d-drift",
        screen_id="drift",
        metadata=_meta(width=1080, height=2400),
        elements=els,
        token_mapping=DesignTokenMapping(
            screen_id="drift",
            unmatched_colors=["#FF00FF"],
            token_alignment_score=0.2,
            measurement_method=MeasurementMethod.STRUCTURALLY_INFERRED,
        ),
    )
    drift_rep = evaluator.evaluate_single(drift_doc)
    cats = {f.category for f in drift_rep.findings}
    assert {
        VisualFindingCategory.HIERARCHY,
        VisualFindingCategory.CLIPPING,
        VisualFindingCategory.CROWDING,
        VisualFindingCategory.ALIGNMENT,
        VisualFindingCategory.TOKEN_DRIFT,
    }.issubset(cats)

    # Empty suite
    empty_suite = evaluator.evaluate_suite([])
    assert empty_suite.overall_score == 0.0
    assert VerificationScope.UNVERIFIED in empty_suite.verification_scopes

    # Cross-screen top-bar color & height variance
    pairs = []
    for idx, (bg, h) in enumerate([("#111111", 80), ("#222222", 100), ("#333333", 130)]):
        d = VisualDocument(
            document_id=f"d-{idx}",
            screen_id=f"s-{idx}",
            metadata=_meta(width=1080, height=2400),
            elements=[_elem(f"tb-{idx}", VisualElementRole.TOP_BAR, BoundingBox(x1=0, y1=0, x2=1080, y2=h), bg=bg)],
        )
        pairs.append((d, evaluator.evaluate_single(d)))

    suite = evaluator.evaluate_suite(pairs)
    suite_ids = {f.finding_id for f in suite.findings}
    assert "vq-suite-topbar-color" in suite_ids
    assert "vq-suite-topbar-height" in suite_ids


# ---------------------------------------------------------------------------
# 5. Accessibility tests
# ---------------------------------------------------------------------------


def test_accessibility_analyzer_contrast_and_touch_targets() -> None:
    doc = VisualDocument(
        document_id="d-a11y",
        screen_id="a11y",
        metadata=_meta(width=1080, height=2400, dpi=320),  # 48dp = 96px
        elements=[
            _elem("btn_bad", VisualElementRole.BUTTON, BoundingBox(x1=20, y1=100, x2=90, y2=160), contrast=2.1, xml_class_name="android.widget.Button"),
            _elem("icon_med", VisualElementRole.ICON, BoundingBox(x1=20, y1=200, x2=140, y2=320), contrast=3.8),
            _elem("card_small", VisualElementRole.CARD, BoundingBox(x1=20, y1=400, x2=70, y2=450), contrast=10.0),
        ],
    )
    findings = VisualAccessibilityAnalyzer().analyze(doc)
    by_id = {f.finding_id: f for f in findings}

    assert by_id["va-contrast-a11y-btn_bad"].severity == AuditSeverity.HIGH
    assert by_id["va-contrast-a11y-icon_med"].severity == AuditSeverity.MEDIUM
    assert by_id["va-touch-a11y-btn_bad"].verification_scope == VerificationScope.UI_HIERARCHY_XML
    assert "va-touch-a11y-icon_med" not in by_id
    assert "va-touch-a11y-card_small" not in by_id
