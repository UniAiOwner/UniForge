"""UniTIE (Temporal Intelligence & Evolution) — ADR-authorized incubation package."""

from unitie.contracts import (
    ArtifactKind,
    ArtifactRef,
    CausalHypothesis,
    CurrentSystemModel,
    EngineeringRecommendation,
    EvidenceRef,
    EvolutionSignal,
    Forecast,
    ForecastOutcome,
    GovernanceReadPort,
    MemoryReadPort,
    SandboxExecPort,
    ScenarioResult,
    ScenarioSpec,
    TemporalEdge,
    TemporalSystemSnapshot,
)
from unitie.current_state import build_current_system_model
from unitie.direction import recommend_direction
from unitie.evolution import analyze_evolution_signals, propose_causal_hypotheses
from unitie.forecasting import evaluate_forecast_outcome, forecast_metric_with_baseline
from unitie.history import HistoryIngestReport, ingest_git_history
from unitie.ledger import TemporalEvidenceLedger
from unitie.redaction import hash_author_identity, scrub_sensitive_text
from unitie.simulation import simulate_scenario

__all__ = [
    "ArtifactKind",
    "ArtifactRef",
    "CausalHypothesis",
    "CurrentSystemModel",
    "EngineeringRecommendation",
    "EvidenceRef",
    "EvolutionSignal",
    "Forecast",
    "ForecastOutcome",
    "GovernanceReadPort",
    "HistoryIngestReport",
    "MemoryReadPort",
    "SandboxExecPort",
    "ScenarioResult",
    "ScenarioSpec",
    "TemporalEdge",
    "TemporalEvidenceLedger",
    "TemporalSystemSnapshot",
    "analyze_evolution_signals",
    "build_current_system_model",
    "evaluate_forecast_outcome",
    "forecast_metric_with_baseline",
    "hash_author_identity",
    "ingest_git_history",
    "propose_causal_hypotheses",
    "recommend_direction",
    "scrub_sensitive_text",
    "simulate_scenario",
]
