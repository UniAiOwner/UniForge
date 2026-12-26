"""P7 Part A: Intelligence Task Classifier, Capability-Aware Router & Score Calibration."""

from __future__ import annotations

import time
from enum import StrEnum
from typing import Callable, Protocol

from pydantic import Field

from unimemory.graph_intelligence.contracts import ContractModel, GraphProjection
from unimemory.graph_intelligence.engines.contracts import (
    EngineCapability,
    EngineTaskKind,
    IntelligenceRequest,
    IntelligenceResult,
    PredictionCandidate,
)
from unimemory.graph_intelligence.engines.deterministic import DeterministicGraphEngine
from unimemory.graph_intelligence.engines.registry import (
    EngineCapabilityRegistry,
    validate_request_compatibility,
)


class UnsupportedTaskError(ValueError):
    """Raised when a query or task kind cannot be routed to any supported intelligence domain."""


class IntelligenceDomain(StrEnum):
    LINK_PREDICTION = "LINK_PREDICTION"
    TEMPORAL_REASONING = "TEMPORAL_REASONING"
    NODE_CLASSIFICATION = "NODE_CLASSIFICATION"
    DOCUMENT_RETRIEVAL = "DOCUMENT_RETRIEVAL"


class TaskClassification(ContractModel):
    domain: IntelligenceDomain
    engine_task: EngineTaskKind
    tier: str = "T0"
    rationale: str = ""


class EngineOutputRecord(ContractModel):
    """Preserves one engine's raw, uncalibrated output alongside calibrated values."""

    engine_id: str = Field(min_length=1)
    engine_version: str = Field(min_length=1)
    tier: str = Field(min_length=1)
    fallback_used: bool = False
    calibration_method: str = Field(min_length=1)
    candidates: tuple[PredictionCandidate, ...] = ()
    latency_ms: float = Field(default=0.0, ge=0.0)
    error: str | None = None


class EngineRunner(Protocol):
    CAPABILITY: EngineCapability

    def predict(self, request: IntelligenceRequest, projection: GraphProjection) -> IntelligenceResult: ...


def classify_intelligence_task(query_or_task: str | EngineTaskKind) -> TaskClassification:
    """Classify a string query or EngineTaskKind into a supported intelligence domain."""
    if isinstance(query_or_task, EngineTaskKind):
        if query_or_task in (
            EngineTaskKind.COMMON_NEIGHBORS,
            EngineTaskKind.ADAMIC_ADAR,
            EngineTaskKind.RESOURCE_ALLOCATION,
            EngineTaskKind.LINK_PREDICTION,
        ):
            return TaskClassification(
                domain=IntelligenceDomain.LINK_PREDICTION,
                engine_task=query_or_task,
                tier="T0",
                rationale=f"Direct link-prediction task: {query_or_task.value}",
            )
        if query_or_task == EngineTaskKind.NODE_RANKING:
            return TaskClassification(
                domain=IntelligenceDomain.NODE_CLASSIFICATION,
                engine_task=query_or_task,
                tier="T0",
                rationale="Direct node-ranking task",
            )
        raise UnsupportedTaskError(f"Unsupported EngineTaskKind: {query_or_task}")

    text = str(query_or_task or "").strip().lower()
    if not text:
        raise UnsupportedTaskError("Empty query/task cannot be classified.")

    if any(k in text for k in ("temporal", "as_of", "history", "timeline", "impact over time", "bitemporal")):
        return TaskClassification(
            domain=IntelligenceDomain.TEMPORAL_REASONING,
            engine_task=EngineTaskKind.LINK_PREDICTION,
            tier="T0",
            rationale="Matched temporal reasoning keywords.",
        )
    if any(k in text for k in ("node", "classify", "category", "centrality", "node_ranking")):
        return TaskClassification(
            domain=IntelligenceDomain.NODE_CLASSIFICATION,
            engine_task=EngineTaskKind.NODE_RANKING,
            tier="T0",
            rationale="Matched node classification/ranking keywords.",
        )
    if any(k in text for k in ("document", "lightrag", "chunk", "theme", "rag", "passage")):
        return TaskClassification(
            domain=IntelligenceDomain.DOCUMENT_RETRIEVAL,
            engine_task=EngineTaskKind.COMMON_NEIGHBORS,
            tier="T0",
            rationale="Matched document retrieval keywords.",
        )
    if any(k in text for k in ("link", "neighbor", "adamic", "resource_allocation", "predict", "relation")):
        task = (
            EngineTaskKind.ADAMIC_ADAR
            if "adamic" in text
            else (EngineTaskKind.RESOURCE_ALLOCATION if "resource" in text else EngineTaskKind.COMMON_NEIGHBORS)
        )
        return TaskClassification(
            domain=IntelligenceDomain.LINK_PREDICTION,
            engine_task=task,
            tier="T0",
            rationale="Matched link-prediction keywords.",
        )
    raise UnsupportedTaskError(f"Unsupported or unknown intelligence task/query: '{query_or_task}'")


def calibrate_candidate_scores(
    candidates: tuple[PredictionCandidate, ...] | list[PredictionCandidate],
    *,
    engine_id: str,
    calibration_method: str = "evidence_weighted_minmax",
) -> tuple[tuple[PredictionCandidate, ...], str]:
    """Normalize scores per-engine into [0, 1] calibrated_confidence with evidence weighting.

    Never raw-adds scores across engines; preserves each candidate's original raw_score.
    """
    if not candidates:
        return (), calibration_method
    max_raw = max((c.raw_score for c in candidates), default=0.0)
    denom = max_raw if max_raw > 0.0 else 1.0
    calibrated: list[PredictionCandidate] = []
    for c in candidates:
        norm = c.raw_score / denom if max_raw > 0.0 else c.calibrated_confidence
        ev_factor = min(1.0, 0.75 + 0.05 * len(c.evidence)) if c.evidence else 0.65
        cal_conf = round(max(0.0, min(1.0, norm * ev_factor)), 6)
        calibrated.append(
            c.model_copy(
                update={
                    "calibrated_confidence": cal_conf,
                    "source_authority": f"{c.source_authority}|{engine_id}:{calibration_method}",
                }
            )
        )
    return tuple(calibrated), calibration_method


class IntelligenceRouter:
    """Routes intelligence requests across registered T0/T1/T2 engines with safe deterministic fallback."""

    def __init__(
        self,
        *,
        registry: EngineCapabilityRegistry | None = None,
        fallback_engine: DeterministicGraphEngine | None = None,
    ) -> None:
        self.registry = registry or EngineCapabilityRegistry()
        self.fallback_engine = fallback_engine or DeterministicGraphEngine()
        self._runners: dict[str, tuple[str, Callable[[IntelligenceRequest, GraphProjection], IntelligenceResult]]] = {}

        if self.fallback_engine.ENGINE_ID not in {c.engine_id for c in self.registry.list_capabilities()}:
            self.registry.register(self.fallback_engine.CAPABILITY)
        self._runners[self.fallback_engine.ENGINE_ID] = ("T0", self.fallback_engine.predict)

    def register_engine(
        self,
        capability: EngineCapability,
        runner: Callable[[IntelligenceRequest, GraphProjection], IntelligenceResult],
        *,
        tier: str = "T1",
    ) -> None:
        self.registry.register(capability)
        self._runners[capability.engine_id] = (tier, runner)

    def route(
        self,
        request: IntelligenceRequest,
        projection: GraphProjection,
        *,
        preferred_engine_ids: tuple[str, ...] | None = None,
    ) -> list[EngineOutputRecord]:
        """Execute compatible engines for `request` with automatic deterministic fallback."""
        if preferred_engine_ids:
            selected_ids = [eid for eid in preferred_engine_ids if eid in self._runners]
        else:
            caps = self.registry.find_for_task(request.task)
            selected_ids = [c.engine_id for c in caps if c.engine_id in self._runners]
            # Prefer higher-tier engines first, keeping T0 deterministic fallback
            selected_ids.sort(key=lambda eid: self._runners[eid][0], reverse=True)

        records: list[EngineOutputRecord] = []
        any_succeeded = False

        for eid in selected_ids:
            tier, runner = self._runners[eid]
            cap = self.registry.get(eid)
            t0 = time.perf_counter()
            try:
                validate_request_compatibility(request, cap, projection)
                res = runner(request, projection)
                cal_cands, cal_method = calibrate_candidate_scores(res.candidates, engine_id=eid)
                records.append(
                    EngineOutputRecord(
                        engine_id=res.engine_id,
                        engine_version=res.engine_version,
                        tier=tier,
                        fallback_used=res.fallback_used,
                        calibration_method=cal_method,
                        candidates=cal_cands,
                        latency_ms=res.latency_ms,
                    )
                )
                any_succeeded = True
            except Exception as exc:
                records.append(
                    EngineOutputRecord(
                        engine_id=eid,
                        engine_version=cap.engine_version,
                        tier=tier,
                        fallback_used=False,
                        calibration_method="none",
                        candidates=(),
                        latency_ms=round((time.perf_counter() - t0) * 1000.0, 3),
                        error=str(exc),
                    )
                )

        if not any_succeeded:
            if not request.policy.allow_fallback:
                raise RuntimeError("All selected intelligence engines failed and allow_fallback=False.")
            fb = self.fallback_engine
            fb_res = fb.predict(request, projection)
            cal_cands, cal_method = calibrate_candidate_scores(fb_res.candidates, engine_id=fb.ENGINE_ID)
            records.append(
                EngineOutputRecord(
                    engine_id=fb.ENGINE_ID,
                    engine_version=fb.ENGINE_VERSION,
                    tier="T0",
                    fallback_used=True,
                    calibration_method=cal_method,
                    candidates=cal_cands,
                    latency_ms=fb_res.latency_ms,
                )
            )
        return records

    def route_and_fuse(
        self,
        request: IntelligenceRequest,
        projection: GraphProjection,
        *,
        preferred_engine_ids: tuple[str, ...] | None = None,
    ):
        """Route across engines and fuse results while preserving raw outputs and evidence."""
        from unimemory.graph_intelligence.fusion import fuse_engine_results

        outputs = self.route(request, projection, preferred_engine_ids=preferred_engine_ids)
        return fuse_engine_results(request=request, projection=projection, raw_engine_outputs=outputs)
