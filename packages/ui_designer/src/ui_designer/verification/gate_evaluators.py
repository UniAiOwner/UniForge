"""Deterministic geometry gate evaluators for GATE-BENTO-SPAN and GATE-RADIUS-MATH."""

from __future__ import annotations

from typing import List, Tuple

from ui_designer.android.ir import BentoGridSpec, SurfaceContainerSpec


def evaluate_bento_span_gate(spec: BentoGridSpec) -> Tuple[bool, List[str]]:
    """Evaluate GATE-BENTO-SPAN invariants on a BentoGridSpec.

    Checks:
    1. ``1 <= spec.module_count <= 9``
    2. ``spec.gutter_dp % 4 == 0``
    3. If ``spec.span_widths_dp`` is non-empty, each width ``w`` matches
       ``k * spec.unit_dp + (k - 1) * spec.gutter_dp`` for some integer
       ``1 <= k <= spec.columns`` within ``0.5dp`` tolerance.
    """
    errors: List[str] = []

    if not (1 <= spec.module_count <= 9):
        errors.append(
            f"GATE-BENTO-SPAN: module_count={spec.module_count} must be in [1, 9]."
        )

    if spec.gutter_dp % 4 != 0:
        errors.append(
            f"GATE-BENTO-SPAN: gutter_dp={spec.gutter_dp} must be a multiple of 4dp."
        )

    if spec.span_widths_dp:
        valid_spans = [
            k * spec.unit_dp + (k - 1) * spec.gutter_dp
            for k in range(1, spec.columns + 1)
        ]
        for idx, width in enumerate(spec.span_widths_dp):
            if not any(abs(width - expected) <= 0.5 for expected in valid_spans):
                errors.append(
                    f"GATE-BENTO-SPAN: span_widths_dp[{idx}]={width}dp does not match "
                    f"k*unit_dp + (k-1)*gutter_dp for any k in [1, {spec.columns}] within 0.5dp."
                )

    return (len(errors) == 0, errors)


def evaluate_radius_math_gate(spec: SurfaceContainerSpec) -> Tuple[bool, List[str]]:
    """Evaluate GATE-RADIUS-MATH concentric corner radius invariant.

    Enforces ``abs(spec.outer_radius_dp - (spec.inner_radius_dp + spec.padding_dp)) <= 0.5``.
    """
    errors: List[str] = []
    expected_outer = spec.inner_radius_dp + spec.padding_dp
    delta = abs(spec.outer_radius_dp - expected_outer)
    if delta > 0.5:
        errors.append(
            f"GATE-RADIUS-MATH ({spec.surface_id}): outer_radius_dp={spec.outer_radius_dp}dp "
            f"deviates by {delta:.2f}dp from inner_radius_dp + padding_dp={expected_outer:.2f}dp (> 0.5dp)."
        )
    return (len(errors) == 0, errors)
