"""UF-3.0 T2.5 (GAP-10): Temporal forecast calibration, uncertainty preservation & advisory-only boundaries."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError
from unitie.contracts import (
    CurrentSystemModel,
    EngineeringRecommendation,
    Forecast,
    ScenarioResult,
    ScenarioSpec,
)
from unitie.direction import recommend_direction
from unitie.forecasting import evaluate_forecast_outcome, forecast_metric_with_baseline
from unitie.simulation import simulate_scenario


def _sample_current_model() -> CurrentSystemModel:
    return CurrentSystemModel(
        model_id="model-uf3-test",
        project_scope="uf3",
        observed_at=datetime(2026, 12, 27, 0, 0, tzinfo=UTC),
        domain_coverage={"code": 1.0, "test": 1.0},
        drift_findings=[],
        artifacts=[],
        evidence_ids=["ev-model-1"],
    )


def test_forecast_requires_at_least_one_observation() -> None:
    with pytest.raises(ValueError, match="at least one historical observation"):
        forecast_metric_with_baseline([], project_scope="uf3", target_metric="churn")


def test_forecast_single_observation_and_confidence_scaling() -> None:
    fc_single = forecast_metric_with_baseline([10.0], project_scope="uf3", target_metric="churn")
    assert fc_single.baseline_name == "persistence_last_observation"
    assert fc_single.baseline_value == 10.0
    assert fc_single.predicted_value == 10.0
    assert fc_single.sample_size == 1
    assert fc_single.confidence == 0.43
    low, high = fc_single.uncertainty_interval
    assert low < fc_single.predicted_value < high

    fc_five = forecast_metric_with_baseline([2.0, 4.0, 6.0, 8.0, 10.0], project_scope="uf3", target_metric="churn")
    fc_twenty = forecast_metric_with_baseline([float(i) for i in range(20)], project_scope="uf3", target_metric="churn")
    assert fc_five.sample_size == 5
    assert fc_twenty.sample_size == 5
    assert fc_single.confidence < fc_five.confidence < fc_twenty.confidence
    assert fc_twenty.confidence == 0.85


def test_forecast_outcome_brier_calibration_and_concept_drift() -> None:
    fc = forecast_metric_with_baseline([4.0, 5.0, 6.0, 7.0, 8.0], project_scope="uf3", target_metric="risk_events")

    # True positive above threshold -> Brier 0.0
    tp = evaluate_forecast_outcome(fc, observed_value=fc.predicted_value, risk_threshold=fc.predicted_value - 0.5)
    assert tp.brier_score == 0.0
    assert tp.within_interval_80 is True
    assert tp.invalidated_by_concept_drift is False

    # False positive above threshold -> Brier 1.0
    fp = evaluate_forecast_outcome(fc, observed_value=0.0, risk_threshold=fc.predicted_value - 0.5)
    assert fp.brier_score == 1.0

    # True negative below threshold (0.2 vs 0.0) -> Brier 0.04
    tn = evaluate_forecast_outcome(fc, observed_value=fc.predicted_value, risk_threshold=fc.predicted_value + 5.0)
    assert tn.brier_score == 0.04

    # False negative below threshold (0.2 vs 1.0) -> Brier 0.64
    fn = evaluate_forecast_outcome(fc, observed_value=fc.predicted_value + 10.0, risk_threshold=fc.predicted_value + 5.0)
    assert fn.brier_score == 0.64

    # Without threshold -> brier_score is None
    no_thresh = evaluate_forecast_outcome(fc, observed_value=fc.predicted_value)
    assert no_thresh.brier_score is None

    # Concept drift triggers when error > 2.5 * band_width
    low, high = fc.uncertainty_interval
    band_width = max(high - low, 1e-6)
    drift = evaluate_forecast_outcome(fc, observed_value=fc.predicted_value + band_width * 3.0)
    assert drift.within_interval_80 is False
    assert drift.invalidated_by_concept_drift is True


def test_uncertainty_interval_preserved_and_scales_with_volatility() -> None:
    constant = forecast_metric_with_baseline([5.0, 5.0, 5.0, 5.0, 5.0], project_scope="uf3", target_metric="churn")
    low_var = forecast_metric_with_baseline([5.0, 5.1, 4.9, 5.0, 5.0], project_scope="uf3", target_metric="churn")
    volatile = forecast_metric_with_baseline([1.0, 12.0, 2.0, 15.0, 1.0], project_scope="uf3", target_metric="churn")

    constant_width = constant.uncertainty_interval[1] - constant.uncertainty_interval[0]
    low_var_width = low_var.uncertainty_interval[1] - low_var.uncertainty_interval[0]
    volatile_width = volatile.uncertainty_interval[1] - volatile.uncertainty_interval[0]

    assert constant_width >= 0.0
    assert low_var_width > constant_width
    assert volatile_width > low_var_width
    assert constant.uncertainty_interval[0] >= 0.0
    assert volatile.uncertainty_interval[0] >= 0.0
    assert len(constant.assumptions) >= 1
    assert len(constant.evidence_ids) >= 1


def test_forecast_contract_rejects_invalid_uncertainty_or_missing_provenance() -> None:
    now = datetime(2026, 12, 27, 0, 0, tzinfo=UTC)
    base_kwargs = {
        "forecast_id": "fc-invalid",
        "project_scope": "uf3",
        "target_metric": "scc",
        "horizon_days": 7,
        "baseline_name": "persistence",
        "baseline_value": 1.0,
        "predicted_value": 1.0,
        "uncertainty_interval": (0.5, 1.5),
        "confidence": 0.7,
        "sample_size": 5,
        "model_version": "v1",
        "issued_at": now,
        "assumptions": ["stationary"],
        "evidence_ids": ["ev-1"],
    }

    with pytest.raises(ValidationError):
        Forecast(**{**base_kwargs, "uncertainty_interval": (2.0, 1.0)})

    with pytest.raises(ValidationError):
        Forecast(**{**base_kwargs, "horizon_days": 0})

    with pytest.raises(ValidationError):
        Forecast(**{**base_kwargs, "confidence": 1.2})

    with pytest.raises(ValidationError):
        Forecast(**{**base_kwargs, "assumptions": []})

    with pytest.raises(ValidationError):
        Forecast(**{**base_kwargs, "evidence_ids": []})


def test_advisory_only_boundaries_never_auto_authorize() -> None:
    with pytest.raises(ValidationError):
        EngineeringRecommendation(
            recommendation_id="rec-bad",
            project_scope="uf3",
            title="Bypass human gate",
            alternatives_considered=["auto_apply"],
            requires_human_approval=False,  # type: ignore[arg-type]
            evidence_ids=["ev-1"],
        )

    with pytest.raises(ValidationError):
        ScenarioResult(
            scenario_id="sc-bad",
            risk_score=0.0,
            mutated_production_state=True,  # type: ignore[arg-type]
        )

    model = _sample_current_model()
    fc = forecast_metric_with_baseline([1.0, 1.0, 1.0], project_scope="uf3", target_metric="churn")

    class _FailingSandbox:
        def run_readonly_check(self, command, *, cwd: str):
            return 2, "simulated failure"

    sim = simulate_scenario(
        ScenarioSpec(
            scenario_id="safe-port-check",
            project_scope="uf3",
            description="Check non-mutating boundary even on nonzero sandbox rc",
            target_artifacts=["art-1"],
            proposed_changes=["verify"],
            fidelity="test_exec",
        ),
        current_model=model,
        edges=[],
        sandbox=_FailingSandbox(),
        readonly_command=["pytest", "-q"],
        cwd=".",
    )
    assert sim.mutated_production_state is False
    assert sim.risk_score >= 0.25

    rec = recommend_direction(
        project_scope="uf3",
        current_model=model,
        forecasts=[fc],
        scenarios={"zero-risk-option": ScenarioResult(scenario_id="zero-risk-option", risk_score=0.0)},
    )
    assert rec.requires_human_approval is True
    assert fc.forecast_id in rec.evidence_ids
    assert "zero-risk-option" in rec.alternatives_considered
