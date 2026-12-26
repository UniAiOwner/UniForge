"""Calibrated Future Forecasting & Outcome Evaluation (`UF-TIE-05`)."""

from __future__ import annotations

from datetime import datetime, timezone
import math
from typing import List, Optional, Sequence

from unitie.contracts import Forecast, ForecastOutcome


def _quantile(sorted_vals: Sequence[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    pos = q * (len(sorted_vals) - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    frac = pos - lo
    return float(sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac)


def forecast_metric_with_baseline(
    values: Sequence[float],
    *,
    project_scope: str,
    target_metric: str,
    horizon_days: int = 14,
    evidence_ids: Optional[List[str]] = None,
) -> Forecast:
    """Deterministic rolling-trend forecast paired with a persistence baseline & 80% band."""
    if not values:
        raise ValueError("values must contain at least one historical observation")

    n = len(values)
    baseline_val = float(values[-1])
    recent = list(values[-min(n, 5):])
    alpha = 0.4
    ema = float(values[0])
    residuals: List[float] = []
    for v in values[1:]:
        residuals.append(float(v) - ema)
        ema = alpha * float(v) + (1.0 - alpha) * ema

    predicted = round(ema if n >= 2 else baseline_val, 4)
    if residuals:
        abs_res = sorted(abs(r) for r in residuals)
        margin = max(_quantile(abs_res, 0.8), 1e-6)
    else:
        margin = max(abs(baseline_val) * 0.25, 0.5)

    low = round(max(0.0, predicted - margin), 4)
    high = round(predicted + margin, 4)
    confidence = round(min(0.85, 0.4 + 0.03 * min(n, 15)), 4)

    return Forecast(
        forecast_id=f"fc-{project_scope}-{target_metric}-{horizon_days}d",
        project_scope=project_scope,
        target_metric=target_metric,
        horizon_days=horizon_days,
        baseline_name="persistence_last_observation",
        baseline_value=round(baseline_val, 4),
        predicted_value=predicted,
        uncertainty_interval=(low, high),
        confidence=confidence,
        sample_size=len(recent),
        model_version="ema-quantile-v1",
        issued_at=datetime.now(timezone.utc),
        assumptions=[
            "stationary local trend over rolling window",
            "no unrecorded bulk refactor or migration event",
        ],
        evidence_ids=evidence_ids or [f"series:{project_scope}:{target_metric}"],
    )


def evaluate_forecast_outcome(
    forecast: Forecast,
    *,
    observed_value: float,
    risk_threshold: Optional[float] = None,
    observed_at: Optional[datetime] = None,
) -> ForecastOutcome:
    """Compare a prior Forecast against observed reality (MAE, Brier, 80% coverage, drift)."""
    low, high = forecast.uncertainty_interval
    abs_err = round(abs(float(observed_value) - forecast.predicted_value), 6)
    within = low <= float(observed_value) <= high

    brier: Optional[float] = None
    if risk_threshold is not None:
        pred_prob = 1.0 if forecast.predicted_value >= risk_threshold else 0.2
        actual_event = 1.0 if float(observed_value) >= risk_threshold else 0.0
        brier = round((pred_prob - actual_event) ** 2, 6)

    band_width = max(high - low, 1e-6)
    concept_drift = abs_err > (band_width * 2.5)

    return ForecastOutcome(
        forecast_id=forecast.forecast_id,
        observed_at=observed_at or datetime.now(timezone.utc),
        observed_value=float(observed_value),
        brier_score=brier,
        absolute_error=abs_err,
        within_interval_80=within,
        invalidated_by_concept_drift=concept_drift,
    )
