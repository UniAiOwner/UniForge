"""Unit tests for GATE-BENTO-SPAN and GATE-RADIUS-MATH evaluators."""

from __future__ import annotations

from ui_designer.android.ir import BentoGridSpec, SurfaceContainerSpec
from ui_designer.verification.gate_evaluators import (
    evaluate_bento_span_gate,
    evaluate_radius_math_gate,
)


def test_bento_span_gate_passes_valid_specs() -> None:
    # 4 columns, unit=80dp, gutter=12dp -> k=1: 80, k=2: 172, k=4: 356
    spec = BentoGridSpec(
        columns=4,
        unit_dp=80.0,
        gutter_dp=12,
        module_count=4,
        span_widths_dp=[80.0, 172.3, 355.6],  # within 0.5dp tolerance
    )
    ok, errors = evaluate_bento_span_gate(spec)
    assert ok is True
    assert errors == []

    # Empty span_widths_dp is also valid
    spec_no_spans = BentoGridSpec(
        columns=2,
        unit_dp=150.0,
        gutter_dp=0,
        module_count=1,
    )
    ok2, errors2 = evaluate_bento_span_gate(spec_no_spans)
    assert ok2 is True
    assert errors2 == []


def test_bento_span_gate_fails_invalid_module_count_gutter_and_spans() -> None:
    # 1. Non-4dp-multiple gutter and out-of-tolerance span width
    bad_spec = BentoGridSpec(
        columns=4,
        unit_dp=80.0,
        gutter_dp=10,
        module_count=9,
        span_widths_dp=[80.0, 200.0],
    )
    ok, errors = evaluate_bento_span_gate(bad_spec)
    assert ok is False
    assert any("gutter_dp=10" in err for err in errors)
    assert any("span_widths_dp[1]=200.0dp" in err for err in errors)

    # 2. module_count outside [1, 9] (via model_construct)
    bad_count_spec = BentoGridSpec.model_construct(
        columns=3,
        unit_dp=100.0,
        gutter_dp=8,
        module_count=10,
        span_widths_dp=[],
    )
    ok_count, errors_count = evaluate_bento_span_gate(bad_count_spec)
    assert ok_count is False
    assert any("module_count=10" in err for err in errors_count)


def test_radius_math_gate_passes_and_fails() -> None:
    # Exact concentric match: 24 == 12 + 12
    exact_spec = SurfaceContainerSpec(
        surface_id="card_outer",
        outer_radius_dp=24.0,
        inner_radius_dp=12.0,
        padding_dp=12.0,
    )
    ok, errors = evaluate_radius_math_gate(exact_spec)
    assert ok is True
    assert errors == []

    # Within 0.5dp tolerance: |24.5 - (12.0 + 12.0)| == 0.5
    tol_spec = SurfaceContainerSpec(
        surface_id="card_tol",
        outer_radius_dp=24.5,
        inner_radius_dp=12.0,
        padding_dp=12.0,
    )
    ok_tol, errors_tol = evaluate_radius_math_gate(tol_spec)
    assert ok_tol is True
    assert errors_tol == []

    # Exceeds 0.5dp tolerance: |26.0 - (12.0 + 12.0)| == 2.0
    bad_spec = SurfaceContainerSpec(
        surface_id="card_bad",
        outer_radius_dp=26.0,
        inner_radius_dp=12.0,
        padding_dp=12.0,
    )
    ok_bad, errors_bad = evaluate_radius_math_gate(bad_spec)
    assert ok_bad is False
    assert len(errors_bad) == 1
    assert "card_bad" in errors_bad[0]
