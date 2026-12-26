"""Canonical typed contracts and read-only Protocol ports for UniTIE (`UF-TIE-01`)."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Dict, List, Literal, Optional, Protocol, Tuple, runtime_checkable

from pydantic import BaseModel, Field, field_validator, model_validator

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

ArtifactKind = Literal[
    "code",
    "module",
    "api",
    "schema",
    "ui_token",
    "ui_screen",
    "doc",
    "test",
    "infra",
]


def _validate_sha256(value: str) -> str:
    normalized = value.lower().removeprefix("sha256:")
    if not _SHA256_RE.match(normalized):
        raise ValueError("sha256 must be a full 64-character lowercase hex digest")
    return normalized


class ArtifactRef(BaseModel):
    """Canonical identity preserving rename/refactor lineage across commits and domains."""

    artifact_id: str
    artifact_kind: ArtifactKind
    project_scope: str
    path: str
    symbol_signature: Optional[str] = None
    sha256: str
    renamed_from: Optional[str] = None
    supersedes: Optional[str] = None

    @field_validator("sha256")
    @classmethod
    def _check_full_sha256(cls, value: str) -> str:
        return _validate_sha256(value)


class EvidenceRef(BaseModel):
    """Immutable pointer to an observed source artifact or telemetry record."""

    evidence_id: str
    source_kind: str
    source_uri: str
    sha256: str
    authority: str
    event_time: datetime
    observed_at: datetime
    project_scope: str

    @field_validator("sha256")
    @classmethod
    def _check_full_sha256(cls, value: str) -> str:
        return _validate_sha256(value)


class TemporalEdge(BaseModel):
    """Bi-temporal typed relationship preserving valid-time and transaction-time."""

    source_id: str
    target_id: str
    relation: str
    event_time: datetime
    valid_from: datetime
    valid_to: Optional[datetime] = None
    tx_from: datetime
    tx_to: Optional[datetime] = None
    evidence_ids: List[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_temporal_windows(self) -> TemporalEdge:
        if self.valid_to is not None and self.valid_to < self.valid_from:
            raise ValueError("valid_to cannot precede valid_from")
        if self.tx_to is not None and self.tx_to < self.tx_from:
            raise ValueError("tx_to cannot precede tx_from")
        return self


class TemporalSystemSnapshot(BaseModel):
    """Reconstructed historical state (`What was it?`) with explicit coverage gaps."""

    snapshot_id: str
    project_scope: str
    commit_sha: Optional[str] = None
    as_of_time: datetime
    partial_history: bool = False
    coverage_ratio: float = Field(ge=0.0, le=1.0)
    artifacts: List[ArtifactRef] = Field(default_factory=list)
    edges: List[TemporalEdge] = Field(default_factory=list)
    missing_domains: List[str] = Field(default_factory=list)
    evidence_ids: List[str] = Field(default_factory=list)


class CurrentSystemModel(BaseModel):
    """Cross-domain current-state model (`What is it?`) and documented-vs-actual drift."""

    model_id: str
    project_scope: str
    observed_at: datetime
    domain_coverage: Dict[str, float] = Field(default_factory=dict)
    drift_findings: List[str] = Field(default_factory=list)
    artifacts: List[ArtifactRef] = Field(default_factory=list)
    evidence_ids: List[str] = Field(default_factory=list)


class EvolutionSignal(BaseModel):
    """Measured longitudinal trend signal derived from historical evidence."""

    signal_id: str
    project_scope: str
    metric_name: str
    direction: Literal["improving", "stable", "degrading", "volatile"]
    magnitude: float
    window_start: datetime
    window_end: datetime
    method: str
    evidence_ids: List[str] = Field(default_factory=list)


class CausalHypothesis(BaseModel):
    """Candidate causal explanation separating correlation from intervention support."""

    hypothesis_id: str
    cause_ref: str
    effect_ref: str
    confounders: List[str] = Field(default_factory=list)
    falsification_criteria: List[str] = Field(min_length=1)
    confidence: float = Field(ge=0.0, le=1.0)
    evidence_ids: List[str] = Field(min_length=1)


class Forecast(BaseModel):
    """Calibrated future projection (`What could it become?`) with mandatory baseline."""

    forecast_id: str
    project_scope: str
    target_metric: str
    horizon_days: int = Field(gt=0)
    baseline_name: str
    baseline_value: float
    predicted_value: float
    uncertainty_interval: Tuple[float, float]
    confidence: float = Field(ge=0.0, le=1.0)
    sample_size: int = Field(ge=1)
    model_version: str
    issued_at: datetime
    assumptions: List[str] = Field(min_length=1)
    evidence_ids: List[str] = Field(min_length=1)

    @model_validator(mode="after")
    def _check_interval(self) -> Forecast:
        low, high = self.uncertainty_interval
        if low > high:
            raise ValueError("uncertainty_interval lower bound cannot exceed upper bound")
        return self


class ScenarioSpec(BaseModel):
    """Explicit non-mutating what-if perturbation specification."""

    scenario_id: str
    project_scope: str
    description: str
    target_artifacts: List[str] = Field(min_length=1)
    proposed_changes: List[str] = Field(min_length=1)
    fidelity: Literal["static", "dependency", "test_exec", "load", "architecture"]


class ScenarioResult(BaseModel):
    """Deterministic/simulated outcome of a ScenarioSpec."""

    scenario_id: str
    predicted_effects: List[str] = Field(default_factory=list)
    risk_score: float = Field(ge=0.0, le=1.0)
    mutated_production_state: Literal[False] = False
    evidence_ids: List[str] = Field(default_factory=list)


class EngineeringRecommendation(BaseModel):
    """Constrained recommendation (`What should it become?`) awaiting governance approval."""

    recommendation_id: str
    project_scope: str
    title: str
    alternatives_considered: List[str] = Field(min_length=1)
    objective_scores: Dict[str, float] = Field(default_factory=dict)
    trade_offs: List[str] = Field(default_factory=list)
    requires_human_approval: Literal[True] = True
    evidence_ids: List[str] = Field(min_length=1)


class ForecastOutcome(BaseModel):
    """Actual observed outcome linked to a prior Forecast for calibration."""

    forecast_id: str
    observed_at: datetime
    observed_value: float
    brier_score: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    absolute_error: float = Field(ge=0.0)
    within_interval_80: bool
    invalidated_by_concept_drift: bool = False


@runtime_checkable
class MemoryReadPort(Protocol):
    """Read-only port to UniMemory/UPIS without writing to frozen tables."""

    def get_project_facts(self, project_scope: str, *, limit: int = 100) -> List[Dict[str, Any]]: ...


@runtime_checkable
class GovernanceReadPort(Protocol):
    """Read-only port to UniGov AST/drift/approval records."""

    def get_governance_summary(self, project_scope: str) -> Dict[str, Any]: ...


@runtime_checkable
class SandboxExecPort(Protocol):
    """Port to UniExec for non-mutating scenario verification."""

    def run_readonly_check(self, command: List[str], *, cwd: str) -> Tuple[int, str]: ...
