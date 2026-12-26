"""P5.4 Deterministic Temporal Rule Reasoning (TLogic-inspired) & Recency-Decay Baseline."""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Sequence
from datetime import UTC, datetime

from pydantic import Field

from unimemory.graph_intelligence.contracts import ContractModel, EvidenceReference, GraphEdge, GraphProjection


class TemporalPrediction(ContractModel):
    source_node_id: str = Field(min_length=1)
    target_node_id: str = Field(min_length=1)
    predicate: str = "impacts"
    score: float = Field(ge=0.0)
    rule_id: str = Field(min_length=1)
    evidence: tuple[EvidenceReference, ...] = ()


def _parse_ts(ts: str) -> datetime:
    dt = datetime.fromisoformat(ts)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt


class RecencyBaseline:
    """Recency-weighted neighbor/2-hop proximity baseline with exponential time decay."""

    name = "RecencyBaseline"

    def __init__(self, *, half_life_days: float = 14.0) -> None:
        self.half_life_days = max(1.0, half_life_days)

    def rank_candidates(
        self,
        projection: GraphProjection,
        source_id: str,
        candidates: Sequence[str],
        *,
        as_of: str,
    ) -> list[tuple[str, float]]:
        ref = _parse_ts(as_of)
        decay_lambda = math.log(2.0) / self.half_life_days
        out_edges: dict[str, list[tuple[str, float]]] = defaultdict(list)
        for edge in projection.edges:
            age_days = max(0.0, (ref - _parse_ts(edge.valid_from)).total_seconds() / 86400.0)
            w = math.exp(-decay_lambda * age_days) * edge.confidence
            out_edges[edge.source_node_id].append((edge.target_node_id, w))

        hop2_scores: dict[str, float] = defaultdict(float)
        for mid, w1 in out_edges.get(source_id, ()):
            for dst, w2 in out_edges.get(mid, ()):
                if dst != source_id:
                    hop2_scores[dst] += w1 * w2

        scored = [(c, round(hop2_scores.get(c, 0.0), 6)) for c in candidates]
        scored.sort(key=lambda x: (-x[1], x[0]))
        return scored


class TemporalRuleReasoner:
    """Deterministic time-ordered cyclic path rule reasoner (TLogic-inspired)."""

    name = "TemporalRuleReasoner"

    def __init__(self, *, half_life_days: float = 21.0) -> None:
        self.half_life_days = max(1.0, half_life_days)

    def predict_impacts(
        self,
        projection: GraphProjection,
        *,
        source_id: str,
        candidates: Sequence[str],
        as_of: str,
    ) -> list[TemporalPrediction]:
        ref = _parse_ts(as_of)
        decay_lambda = math.log(2.0) / self.half_life_days
        cand_set = set(candidates)

        first_hop: dict[str, list[GraphEdge]] = defaultdict(list)
        second_hop: dict[str, list[GraphEdge]] = defaultdict(list)
        for edge in projection.edges:
            if edge.source_node_id == source_id and edge.predicate == "depends_on":
                first_hop[edge.target_node_id].append(edge)
            elif edge.predicate == "calls":
                second_hop[edge.source_node_id].append(edge)

        best: dict[str, tuple[float, list[EvidenceReference]]] = {}
        for mid, e1_list in first_hop.items():
            for e1 in e1_list:
                t1 = _parse_ts(e1.valid_from)
                for e2 in second_hop.get(mid, ()):
                    dst = e2.target_node_id
                    if dst == source_id or dst not in cand_set:
                        continue
                    t2 = _parse_ts(e2.valid_from)
                    # Strict temporal ordering: e1 must precede or coincide with e2
                    if t2 < t1:
                        continue
                    age_days = max(0.0, (ref - t2).total_seconds() / 86400.0)
                    rule_score = (1.0 + math.exp(-decay_lambda * age_days)) * min(e1.confidence, e2.confidence)
                    cur_score, cur_evs = best.get(dst, (0.0, []))
                    evs = list(cur_evs) + list(e1.evidence) + list(e2.evidence)
                    best[dst] = (cur_score + rule_score, evs)

        preds: list[TemporalPrediction] = []
        for c in candidates:
            sc, evs = best.get(c, (0.0, []))
            seen_ids: set[str] = set()
            uniq_evs: list[EvidenceReference] = []
            for ev in evs:
                if ev.source_id not in seen_ids:
                    seen_ids.add(ev.source_id)
                    uniq_evs.append(ev)
            preds.append(
                TemporalPrediction(
                    source_node_id=source_id,
                    target_node_id=c,
                    predicate="impacts",
                    score=round(sc, 6),
                    rule_id="rule:depends_on_then_calls->impacts" if sc > 0 else "rule:none",
                    evidence=tuple(uniq_evs[:8]),
                )
            )
        preds.sort(key=lambda p: (-p.score, p.target_node_id))
        return preds

    def rank_candidates(
        self,
        projection: GraphProjection,
        source_id: str,
        candidates: Sequence[str],
        *,
        as_of: str,
    ) -> list[tuple[str, float]]:
        preds = self.predict_impacts(projection, source_id=source_id, candidates=candidates, as_of=as_of)
        return [(p.target_node_id, p.score) for p in preds]
