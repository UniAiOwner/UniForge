"""Phase U2 & U3 Tests: UniUI Contracts, Reference-Free Inspector, Law ACC-001 & PatternSanitizer."""

from __future__ import annotations

import json
from pathlib import Path

from ui_designer.intelligence.pattern_sanitizer import (
    PatternSanitizer,
    compute_6d_aesthetic_score,
)
from ui_designer.visual_qa.reference_free_inspector import (
    SemanticBox,
    build_baseline_key,
    inspect_layout_bounds,
    write_ui_qa_proof,
)


def test_u2_uniui_package_artifacts_exist() -> None:
    root = Path(__file__).resolve().parents[3]
    assert (root / "sdk/uniui/uniui-tokens/src/commonMain/kotlin/dev/uniforge/uniui/tokens/UniStyleContract.kt").exists()
    assert (root / "sdk/uniui/uniui-components/src/commonMain/kotlin/dev/uniforge/uniui/components/UniComponents.kt").exists()
    assert (root / "sdk/uniui/sdk/web/src/index.ts").exists()


def test_u3_reference_free_inspector_blocks_violations_and_float_currency(tmp_path: Path) -> None:
    bad_boxes = [
        SemanticBox(
            node_id="btn_small",
            left_dp=10.0,
            top_dp=10.0,
            right_dp=42.0,
            bottom_dp=42.0,
            interactive=True,
            fg_hex="#94A3B8",
            bg_hex="#FFFFFF",
        ),
        SemanticBox(
            node_id="bottom_cta",
            left_dp=10.0,
            top_dp=760.0,
            right_dp=200.0,
            bottom_dp=790.0,
            bottom_pinned=True,
            viewport_height_dp=800.0,
        ),
    ]
    bad_kotlin = "fun BillRow(pricePaise: Double) {}"
    report = inspect_layout_bounds(bad_boxes, kotlin_sources=[bad_kotlin])
    assert report.passed is False
    assert report.sub_48dp_count == 1
    assert report.bottom_margin_violations == 1
    assert report.contrast_violations == 1
    assert report.currency_float_violations == 1

    good_boxes = [
        SemanticBox(
            node_id="btn_ok",
            left_dp=16.0,
            top_dp=16.0,
            right_dp=120.0,
            bottom_dp=68.0,
            interactive=True,
            fg_hex="#0F172A",
            bg_hex="#FFFFFF",
        )
    ]
    good_report = inspect_layout_bounds(good_boxes, kotlin_sources=["fun BillRow(pricePaise: Long) {}"])
    assert good_report.passed is True
    proof_path = write_ui_qa_proof(
        tmp_path,
        style_pack_id="pack_bento_grid",
        report=good_report,
        gates={"gate1": "PASS", "gate2": "PASS", "gate5": "PASS"},
    )
    assert json.loads(proof_path.read_text(encoding="utf-8"))["status"] == "PASS"

    k1 = build_baseline_key(
        route="inventory",
        style_pack_id="pack_bento_grid",
        width_dp=360,
        font_scale=2.0,
        theme_mode="dark",
        rtl=True,
        ui_state="content",
    )
    assert k1 == "inventory__pack_bento_grid__w360__fs2.0__dark__rtl__content"


def test_u3_pattern_sanitizer_strips_literals_and_scores_6d() -> None:
    raw = "Shop: Gupta Telecom | Phone: +91 9876543210 | IMEI: 863452026410294 | Price: ₹34,999"
    pack = PatternSanitizer.sanitize_and_score(
        "retail-donut-drilldown",
        "Brand Share Donut + IMEI Sheet",
        raw,
        extra_forbidden_literals=["Gupta Telecom"],
        score_vector=compute_6d_aesthetic_score(touch_target_dp=56.0, contrast_ratio_val=7.5),
    )
    assert pack.sanitization_verified is True
    assert pack.trust_tier == "T2_STAGED"
    assert "Gupta Telecom" not in pack.sanitized_template
    assert "863452026410294" not in pack.sanitized_template
    assert "9876543210" not in pack.sanitized_template
    assert 0.5 <= pack.score_vector.composite_score <= 1.0
