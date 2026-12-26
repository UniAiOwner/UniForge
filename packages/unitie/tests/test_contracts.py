"""Contract tests for UF-TIE-01 incubation schemas and governance invariants."""

from __future__ import annotations

from datetime import datetime, timezone
import pytest
from pydantic import ValidationError

from unitie import (
    ArtifactRef,
    CausalHypothesis,
    EngineeringRecommendation,
    Forecast,
    ForecastOutcome,
    GovernanceReadPort,
    MemoryReadPort,
    SandboxExecPort,
    ScenarioResult,
    TemporalEdge,
)


def test_artifact_ref_enforces_full_64_char_sha256_and_lineage() -> None:
    with pytest.raises(ValidationError):
        ArtifactRef(
            artifact_id="art-1",
            artifact_kind="ui_screen",
            project_scope="demo",
            path="screens/home.kt",
            sha256="abcdef0123456789",  # 16-char truncated hash must fail
        )

    full_hash = "a" * 64
    ref = ArtifactRef(
        artifact_id="art-1",
        artifact_kind="module",
        project_scope="demo",
        path="src/new_name.py",
        sha256=f"sha256:{full_hash}",
        renamed_from="src/old_name.py",
    )
    assert ref.sha256 == full_hash
    assert ref.renamed_from == "src/old_name.py"


def test_temporal_edge_rejects_inverted_bitemporal_windows() -> None:
    t1 = datetime(2026, 12, 20, 10, 0, tzinfo=timezone.utc)
    t0 = datetime(2026, 12, 19, 10, 0, tzinfo=timezone.utc)
    with pytest.raises(ValidationError):
        TemporalEdge(
            source_id="a",
            target_id="b",
            relation="depends_on",
            event_time=t1,
            valid_from=t1,
            valid_to=t0,
            tx_from=t1,
        )


def test_forecast_recommendation_and_outcome_calibration_contracts() -> None:
    now = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)
    forecast = Forecast(
        forecast_id="fc-1",
        project_scope="uniforge",
        target_metric="tarjan_scc_count",
        horizon_days=14,
        baseline_name="persistence_last_window",
        baseline_value=0.0,
        predicted_value=0.0,
        uncertainty_interval=(0.0, 1.0),
        confidence=0.8,
        sample_size=20,
        model_version="baseline-v1",
        issued_at=now,
        assumptions=["no unreviewed circular imports"],
        evidence_ids=["ev-1"],
    )
    outcome = ForecastOutcome(
        forecast_id=forecast.forecast_id,
        observed_at=now,
        observed_value=0.0,
        brier_score=0.04,
        absolute_error=0.0,
        within_interval_80=True,
    )
    rec = EngineeringRecommendation(
        recommendation_id="rec-1",
        project_scope="uniforge",
        title="Keep protocol ports decoupled",
        alternatives_considered=["direct_import", "protocol_port"],
        objective_scores={"maintainability": 0.95},
        evidence_ids=["ev-1"],
    )
    hyp = CausalHypothesis(
        hypothesis_id="hyp-1",
        cause_ref="art-1",
        effect_ref="art-2",
        falsification_criteria=["revert commit and re-measure SCC count"],
        confidence=0.7,
        evidence_ids=["ev-1"],
    )
    scen = ScenarioResult(scenario_id="sc-1", risk_score=0.1)

    assert outcome.within_interval_80 is True
    assert rec.requires_human_approval is True
    assert scen.mutated_production_state is False
    assert hyp.confidence == 0.7


def test_readonly_protocol_ports_are_runtime_checkable() -> None:
    class _Mem:
        def get_project_facts(self, project_scope: str, *, limit: int = 100):
            return []

    class _Gov:
        def get_governance_summary(self, project_scope: str):
            return {}

    class _Exec:
        def run_readonly_check(self, command, *, cwd: str):
            return 0, "ok"

    assert isinstance(_Mem(), MemoryReadPort)
    assert isinstance(_Gov(), GovernanceReadPort)
    assert isinstance(_Exec(), SandboxExecPort)
