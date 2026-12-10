"""UOD-04: Perceived Smoothness Budgets, Loading Policy, Pagination & Frame Pacing."""

from __future__ import annotations

import math
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictFloat,
    StrictInt,
    StrictStr,
)

LoadingIndicatorMode = Literal["none", "subtle_spinner", "skeleton", "progress_indicator"]


class SmoothnessBudgetSpec(BaseModel):
    """Configurable perceived smoothness & responsiveness policy targets."""

    model_config = ConfigDict(extra="forbid")

    tap_feedback_max_ms: StrictInt = Field(default=100, gt=0)
    short_op_no_indicator_max_ms: StrictInt = Field(default=100, ge=0)
    skeleton_threshold_ms: StrictInt = Field(default=300, gt=0)
    max_unpaginated_items: StrictInt = Field(default=50, gt=0)
    min_percentile_samples: StrictInt = Field(default=20, ge=5)
    refresh_rate_budgets_ms: dict[int, float] = Field(
        default_factory=lambda: {60: 16.67, 90: 11.11, 120: 8.33}
    )


class SmoothnessGateViolation(BaseModel):
    """Actionable violation emitted by smoothness verification gates."""

    model_config = ConfigDict(extra="forbid")

    policy: StrictStr
    measured_value: StrictStr
    expected_threshold: StrictStr
    remediation: StrictStr


class FramePacingResult(BaseModel):
    """Refresh-rate-aware frame pacing & percentile evaluation result."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["PASS", "FAIL", "CONDITIONAL_UNINSTRUMENTED"]
    refresh_hz: StrictInt
    budget_ms: StrictFloat
    sample_count: StrictInt
    janky_frame_count: StrictInt
    percentiles_reliable: StrictBool
    p50_ms: StrictFloat | None = None
    p95_ms: StrictFloat | None = None
    p99_ms: StrictFloat | None = None
    violations: list[SmoothnessGateViolation] = Field(default_factory=list)


def evaluate_touch_feedback(
    input_ts_ms: int,
    visual_feedback_ts_ms: int,
    budget: SmoothnessBudgetSpec | None = None,
) -> tuple[bool, int, SmoothnessGateViolation | None]:
    """Check immediate visual acknowledgement latency (inclusive <= tap_feedback_max_ms)."""
    spec = budget or SmoothnessBudgetSpec()
    latency = max(0, visual_feedback_ts_ms - input_ts_ms)
    if latency <= spec.tap_feedback_max_ms:
        return True, latency, None
    return (
        False,
        latency,
        SmoothnessGateViolation(
            policy="TOUCH_FEEDBACK_BUDGET",
            measured_value=f"{latency}ms",
            expected_threshold=f"<={spec.tap_feedback_max_ms}ms",
            remediation="Acknowledge tap immediately on UI thread before dispatching background work.",
        ),
    )


def decide_loading_indicator(
    expected_duration_ms: int,
    layout_structure_known: bool,
    budget: SmoothnessBudgetSpec | None = None,
) -> LoadingIndicatorMode:
    """Deterministic loading indicator decision: <=100ms none, 101..300ms spinner, >300ms skeleton/progress."""
    spec = budget or SmoothnessBudgetSpec()
    if expected_duration_ms <= spec.short_op_no_indicator_max_ms:
        return "none"
    if expected_duration_ms <= spec.skeleton_threshold_ms:
        return "subtle_spinner"
    return "skeleton" if layout_structure_known else "progress_indicator"


def evaluate_pagination(
    item_count: int,
    is_paginated: bool,
    has_stable_keys: bool,
    duplicate_page_detected: bool = False,
    budget: SmoothnessBudgetSpec | None = None,
) -> tuple[bool, list[SmoothnessGateViolation]]:
    """Validate bounded collection rendering, stable keys, and duplicate-page guards."""
    spec = budget or SmoothnessBudgetSpec()
    violations: list[SmoothnessGateViolation] = []
    if item_count > spec.max_unpaginated_items and not is_paginated:
        violations.append(
            SmoothnessGateViolation(
                policy="MAX_UNPAGINATED_ITEMS",
                measured_value=str(item_count),
                expected_threshold=f"<={spec.max_unpaginated_items}",
                remediation="Use paginated LazyColumn/PagingSource instead of rendering unbounded list.",
            )
        )
    if item_count > 0 and not has_stable_keys:
        violations.append(
            SmoothnessGateViolation(
                policy="STABLE_ITEM_KEYS",
                measured_value="missing_keys",
                expected_threshold="required",
                remediation="Provide deterministic unique key = { it.id } on LazyColumn items().",
            )
        )
    if duplicate_page_detected:
        violations.append(
            SmoothnessGateViolation(
                policy="DUPLICATE_PAGE_GUARD",
                measured_value="duplicate_page",
                expected_threshold="unique_pages_only",
                remediation="Deduplicate in-flight page requests and append by cursor/page key.",
            )
        )
    return (len(violations) == 0, violations)


def _percentile(sorted_vals: list[float], pct: float) -> float:
    idx = min(len(sorted_vals) - 1, max(0, math.ceil((pct / 100.0) * len(sorted_vals)) - 1))
    return round(sorted_vals[idx], 2)


def evaluate_frame_pacing(
    frame_times_ms: list[float],
    refresh_hz: int,
    runtime_instrumented: bool,
    budget: SmoothnessBudgetSpec | None = None,
) -> FramePacingResult:
    """Evaluate frame times against refresh-rate budget; never fake runtime pass when uninstrumented."""
    spec = budget or SmoothnessBudgetSpec()
    if refresh_hz not in spec.refresh_rate_budgets_ms:
        return FramePacingResult(
            status="FAIL",
            refresh_hz=refresh_hz,
            budget_ms=0.0,
            sample_count=len(frame_times_ms),
            janky_frame_count=0,
            percentiles_reliable=False,
            violations=[
                SmoothnessGateViolation(
                    policy="SUPPORTED_REFRESH_RATE",
                    measured_value=f"{refresh_hz}Hz",
                    expected_threshold=str(sorted(spec.refresh_rate_budgets_ms.keys())),
                    remediation="Configure explicit frame budget for target display refresh rate.",
                )
            ],
        )

    frame_budget = spec.refresh_rate_budgets_ms[refresh_hz]
    if not runtime_instrumented or not frame_times_ms:
        return FramePacingResult(
            status="CONDITIONAL_UNINSTRUMENTED",
            refresh_hz=refresh_hz,
            budget_ms=frame_budget,
            sample_count=len(frame_times_ms),
            janky_frame_count=0,
            percentiles_reliable=False,
        )

    janky = sum(1 for ft in frame_times_ms if ft > frame_budget)
    reliable = len(frame_times_ms) >= spec.min_percentile_samples
    sorted_vals = sorted(frame_times_ms)
    p50 = _percentile(sorted_vals, 50.0) if reliable else None
    p95 = _percentile(sorted_vals, 95.0) if reliable else None
    p99 = _percentile(sorted_vals, 99.0) if reliable else None

    violations: list[SmoothnessGateViolation] = []
    if janky > 0:
        violations.append(
            SmoothnessGateViolation(
                policy="FRAME_PACING_BUDGET",
                measured_value=f"{janky} janky frames (> {frame_budget}ms)",
                expected_threshold=f"0 frames > {frame_budget}ms at {refresh_hz}Hz",
                remediation="Reduce recomposition scope, defer heavy work off main thread, or remove nested blur.",
            )
        )
    return FramePacingResult(
        status="PASS" if not violations else "FAIL",
        refresh_hz=refresh_hz,
        budget_ms=frame_budget,
        sample_count=len(frame_times_ms),
        janky_frame_count=janky,
        percentiles_reliable=reliable,
        p50_ms=p50,
        p95_ms=p95,
        p99_ms=p99,
        violations=violations,
    )
