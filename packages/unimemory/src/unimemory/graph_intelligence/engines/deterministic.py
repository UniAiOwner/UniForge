"""P3.4 Pure-Python Deterministic Graph Intelligence Reference Adapter."""

from __future__ import annotations

import math
import time
from collections import defaultdict

from unimemory.graph_intelligence.contracts import EvidenceReference, GraphProjection
from unimemory.graph_intelligence.engines.contracts import (
    EngineCapability,
    EngineTaskKind,
    IntelligenceRequest,
    IntelligenceResult,
    PredictionCandidate,
)
from unimemory.graph_intelligence.engines.registry import validate_request_compatibility


class DeterministicGraphEngine:
    """Zero-ML-dependency deterministic link prediction over a read-only GraphProjection."""

    ENGINE_ID = "unimemory-deterministic-v1"
    ENGINE_VERSION = "1.0.0"

    CAPABILITY = EngineCapability(
        engine_id=ENGINE_ID,
        engine_version=ENGINE_VERSION,
        supported_tasks=(
            EngineTaskKind.COMMON_NEIGHBORS,
            EngineTaskKind.ADAMIC_ADAR,
            EngineTaskKind.RESOURCE_ALLOCATION,
            EngineTaskKind.LINK_PREDICTION,
        ),
        requires_isolated_worker=False,
        description="Pure-Python deterministic CN / Adamic-Adar / Resource-Allocation engine.",
    )

    @staticmethod
    def _calibrate(raw_score: float, task: EngineTaskKind) -> float:
        if raw_score <= 0.0:
            return 0.0
        scale = 3.0 if task in (EngineTaskKind.COMMON_NEIGHBORS, EngineTaskKind.LINK_PREDICTION) else 1.5
        return round(min(1.0, raw_score / (raw_score + scale)), 6)

    def predict(self, request: IntelligenceRequest, projection: GraphProjection) -> IntelligenceResult:
        t0 = time.perf_counter()
        validate_request_compatibility(request, self.CAPABILITY, projection)

        adj: dict[str, set[str]] = defaultdict(set)
        edge_evidence: dict[tuple[str, str], list[EvidenceReference]] = defaultdict(list)
        existing_pairs: set[tuple[str, str]] = set()
        for edge in projection.edges:
            u, v = edge.source_node_id, edge.target_node_id
            if u == v:
                continue
            adj[u].add(v)
            adj[v].add(u)
            existing_pairs.add((u, v))
            existing_pairs.add((v, u))
            edge_evidence[(u, v)].extend(edge.evidence)
            edge_evidence[(v, u)].extend(edge.evidence)

        known_nodes = [n.node_id for n in projection.nodes]
        sources = (
            [request.source_node_id]
            if request.source_node_id and request.source_node_id in adj
            else ([n for n in known_nodes if n in adj] if request.source_node_id is None else [])
        )
        target_filter = set(request.target_node_ids) if request.target_node_ids else None

        candidates: list[PredictionCandidate] = []
        seen_pairs: set[tuple[str, str]] = set()

        for src in sources:
            src_neighbors = adj[src]
            for cand in known_nodes:
                if cand == src or (src, cand) in existing_pairs or (src, cand) in seen_pairs:
                    continue
                if target_filter is not None and cand not in target_filter:
                    continue
                common = sorted(src_neighbors & adj[cand])
                if not common:
                    continue

                if request.task in (EngineTaskKind.COMMON_NEIGHBORS, EngineTaskKind.LINK_PREDICTION):
                    raw = float(len(common))
                elif request.task == EngineTaskKind.ADAMIC_ADAR:
                    raw = sum(
                        1.0 / math.log(len(adj[w])) if len(adj[w]) > 1 else 1.0
                        for w in common
                    )
                elif request.task == EngineTaskKind.RESOURCE_ALLOCATION:
                    raw = sum(1.0 / float(len(adj[w])) for w in common if len(adj[w]) > 0)
                else:
                    continue

                conf = self._calibrate(raw, request.task)
                if conf < request.min_confidence:
                    continue

                ev_list: list[EvidenceReference] = []
                seen_ev_ids: set[str] = set()
                for w in common:
                    for ev in edge_evidence.get((src, w), ()) + edge_evidence.get((w, cand), ()):
                        if ev.source_id not in seen_ev_ids:
                            seen_ev_ids.add(ev.source_id)
                            ev_list.append(ev)

                if request.policy.require_evidence and not ev_list:
                    continue

                seen_pairs.add((src, cand))
                candidates.append(
                    PredictionCandidate(
                        source_node_id=src,
                        target_node_id=cand,
                        predicate=f"predicted:{request.task.value.lower()}",
                        raw_score=round(raw, 6),
                        calibrated_confidence=conf,
                        source_authority="derived:deterministic_graph_topology",
                        evidence=tuple(ev_list[:10]),
                    )
                )

        candidates.sort(key=lambda c: (-c.raw_score, c.source_node_id, c.target_node_id))
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
        return IntelligenceResult(
            request_id=request.request_id,
            task=request.task,
            snapshot_id=projection.manifest.snapshot_id,
            source_revision=projection.manifest.source_revision,
            scope=projection.manifest.scope,
            engine_id=self.ENGINE_ID,
            engine_version=self.ENGINE_VERSION,
            fallback_used=False,
            candidates=tuple(candidates[: request.top_k]),
            latency_ms=elapsed_ms,
        )
