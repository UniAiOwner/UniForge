"""P3.1 Contracts for Graph Intelligence Engines, Capabilities, Requests & Predictions."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from pydantic import Field

from unimemory.graph_intelligence.contracts import (
    ContractModel,
    EvidenceReference,
    ProjectionScope,
    ScopeKind,
)


class EngineTaskKind(StrEnum):
    COMMON_NEIGHBORS = "COMMON_NEIGHBORS"
    ADAMIC_ADAR = "ADAMIC_ADAR"
    RESOURCE_ALLOCATION = "RESOURCE_ALLOCATION"
    LINK_PREDICTION = "LINK_PREDICTION"
    NODE_RANKING = "NODE_RANKING"


class EngineCapability(ContractModel):
    engine_id: str = Field(min_length=1)
    engine_version: str = Field(min_length=1)
    supported_tasks: tuple[EngineTaskKind, ...] = Field(min_length=1)
    supported_scopes: tuple[ScopeKind, ...] = (
        ScopeKind.GLOBAL,
        ScopeKind.PROJECT,
        ScopeKind.APPROVED_AGGREGATE,
    )
    requires_isolated_worker: bool = False
    max_nodes: int = Field(default=100_000, ge=1)
    max_edges: int = Field(default=500_000, ge=1)
    description: str = ""


class ExecutionPolicy(ContractModel):
    timeout_ms: int = Field(default=5000, ge=10, le=300_000)
    max_memory_mb: int = Field(default=512, ge=32, le=16_384)
    allow_fallback: bool = True
    require_evidence: bool = True
    seed: int = 42


class IntelligenceRequest(ContractModel):
    request_id: str = Field(min_length=1)
    task: EngineTaskKind
    snapshot_id: str = Field(min_length=1)
    source_revision: str = Field(min_length=1)
    scope: ProjectionScope
    source_node_id: str | None = None
    target_node_ids: tuple[str, ...] = ()
    top_k: int = Field(default=10, ge=1, le=1000)
    min_confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    policy: ExecutionPolicy = Field(default_factory=ExecutionPolicy)


class PredictionCandidate(ContractModel):
    source_node_id: str = Field(min_length=1)
    target_node_id: str = Field(min_length=1)
    predicate: str = "predicted_link"
    raw_score: float = Field(ge=0.0)
    calibrated_confidence: float = Field(ge=0.0, le=1.0)
    source_authority: str = Field(min_length=1)
    evidence: tuple[EvidenceReference, ...] = ()


class IntelligenceResult(ContractModel):
    request_id: str = Field(min_length=1)
    task: EngineTaskKind
    snapshot_id: str = Field(min_length=1)
    source_revision: str = Field(min_length=1)
    scope: ProjectionScope
    engine_id: str = Field(min_length=1)
    engine_version: str = Field(min_length=1)
    fallback_used: bool = False
    candidates: tuple[PredictionCandidate, ...] = ()
    warnings: tuple[str, ...] = ()
    latency_ms: float = Field(default=0.0, ge=0.0)


class WorkerHealthStatus(ContractModel):
    engine_id: str = Field(min_length=1)
    healthy: bool
    pid: int | None = None
    rss_mb: float | None = None
    detail: str = ""
    checked_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
