"""P7 Part B: Evidence-Preserving Multi-Engine Fusion."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence

from pydantic import Field

from unimemory.graph_intelligence.contracts import (
    ContractModel,
    EvidenceReference,
    GraphProjection,
    ProjectionScope,
)
from unimemory.graph_intelligence.engines.contracts import EngineTaskKind, IntelligenceRequest
from unimemory.graph_intelligence.router import EngineOutputRecord


def _authority_weight(authority: str) -> float:
    low = authority.casefold()
    if "revoked" in low:
        return 0.0
    if "verified" in low or "trusted" in low or "human_approved" in low:
        return 1.0
    if "unspecified" in low or "unknown" in low:
        return 0.7
    return 0.85


class FusedCandidate(ContractModel):
    source_node_id: str = Field(min_length=1)
    target_node_id: str = Field(min_length=1)
    predicate: str = "predicted_link"
    fused_confidence: float = Field(ge=0.0, le=1.0)
    supporting_engines: tuple[str, ...] = ()
    evidence_count: int = Field(ge=0)
    evidence: tuple[EvidenceReference, ...] = ()


class FusedIntelligenceResult(ContractModel):
    request_id: str = Field(min_length=1)
    task: EngineTaskKind
    snapshot_id: str = Field(min_length=1)
    source_revision: str = Field(min_length=1)
    scope: ProjectionScope
    fusion_method: str = "evidence_calibrated_weighted_mean"
    fallback_used: bool = False
    candidates: tuple[FusedCandidate, ...] = ()
    raw_engine_outputs: tuple[EngineOutputRecord, ...] = ()


def fuse_engine_results(
    *,
    request: IntelligenceRequest,
    projection: GraphProjection,
    raw_engine_outputs: Sequence[EngineOutputRecord],
) -> FusedIntelligenceResult:
    """Fuse calibrated per-engine candidates without raw-score addition, preserving raw outputs."""
    grouped: dict[tuple[str, str, str], list[tuple[str, float, float, tuple[EvidenceReference, ...]]]] = defaultdict(list)

    for rec in raw_engine_outputs:
        if rec.error is not None:
            continue
        for cand in rec.candidates:
            key = (cand.source_node_id, cand.target_node_id, cand.predicate)
            auth_w = _authority_weight(cand.source_authority)
            ev_bonus = min(1.0, 0.8 + 0.05 * len(cand.evidence)) if cand.evidence else 0.5
            weight = max(0.05, auth_w * ev_bonus)
            grouped[key].append((rec.engine_id, cand.calibrated_confidence, weight, cand.evidence))

    fused: list[FusedCandidate] = []
    for (src, dst, pred), entries in grouped.items():
        # Calibrated weighted mean (strictly bounded in [0, 1], never raw-adding raw_scores)
        total_w = sum(w for _, _, w, _ in entries)
        weighted_conf = sum(conf * w for _, conf, w, _ in entries) / total_w if total_w > 0 else 0.0
        # Small bounded consensus bonus for multi-engine agreement with evidence
        engines = tuple(sorted({eid for eid, _, _, _ in entries}))
        if len(engines) > 1:
            weighted_conf = min(1.0, weighted_conf * (1.0 + 0.04 * (len(engines) - 1)))

        seen_ev: set[tuple[str, str]] = set()
        dedup_evs: list[EvidenceReference] = []
        for _, _, _, evs in entries:
            for ev in evs:
                ev_key = (ev.source_id, ev.provenance)
                if ev_key not in seen_ev:
                    seen_ev.add(ev_key)
                    dedup_evs.append(ev)

        if request.policy.require_evidence and not dedup_evs:
            continue
        conf_rounded = round(max(0.0, min(1.0, weighted_conf)), 6)
        if conf_rounded < request.min_confidence:
            continue

        fused.append(
            FusedCandidate(
                source_node_id=src,
                target_node_id=dst,
                predicate=pred,
                fused_confidence=conf_rounded,
                supporting_engines=engines,
                evidence_count=len(dedup_evs),
                evidence=tuple(dedup_evs),
            )
        )

    fused.sort(key=lambda c: (-c.fused_confidence, -c.evidence_count, c.target_node_id))
    return FusedIntelligenceResult(
        request_id=request.request_id,
        task=request.task,
        snapshot_id=projection.manifest.snapshot_id,
        source_revision=projection.manifest.source_revision,
        scope=projection.manifest.scope,
        fallback_used=any(r.fallback_used for r in raw_engine_outputs),
        candidates=tuple(fused[: request.top_k]),
        raw_engine_outputs=tuple(raw_engine_outputs),
    )
