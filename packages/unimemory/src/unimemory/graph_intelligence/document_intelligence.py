"""P6 Part B: Document LightRAG Dual-Level Retrieval & Source Traceability."""

from __future__ import annotations

import importlib.util
import math
import re
import time
import tracemalloc
from collections import defaultdict

from pydantic import Field

from unimemory.graph_intelligence.benchmarks.metrics import recall_at_k
from unimemory.graph_intelligence.contracts import (
    ContractModel,
    EvidenceReference,
    GraphProjection,
    ProjectionScope,
)
from unimemory.graph_intelligence.engines.pykeen_adapter import OptionalRuntimeProbe

_TOKEN_RE = re.compile(r"[a-z0-9_]+")


def _tokenize(text: str) -> set[str]:
    return set(_TOKEN_RE.findall(text.casefold()))


class DocumentQuerySample(ContractModel):
    query_id: str = Field(min_length=1)
    query_text: str = Field(min_length=1)
    mode: str = Field(default="hybrid", pattern=r"^(entity|theme|hybrid)$")
    relevant_source_ids: tuple[str, ...] = Field(min_length=1)


class DocumentRetrievalDataset(ContractModel):
    dataset_id: str = Field(min_length=1)
    scope: ProjectionScope
    projection: GraphProjection
    queries: tuple[DocumentQuerySample, ...] = Field(min_length=1)


class DocumentHit(ContractModel):
    source_id: str = Field(min_length=1)
    score: float = Field(ge=0.0)
    retrieval_level: str = Field(pattern=r"^(entity|theme|hybrid)$")
    matched_node_ids: tuple[str, ...] = ()
    evidence: tuple[EvidenceReference, ...] = ()


class DocumentRetrievalResult(ContractModel):
    query_id: str = Field(min_length=1)
    hits: tuple[DocumentHit, ...] = ()
    latency_ms: float = Field(ge=0.0)


class DocumentScorecard(ContractModel):
    """Dedicated document-retrieval scorecard (strictly separate from Link and Node scorecards)."""

    scorecard_kind: str = "DOCUMENT_LIGHTRAG"
    engine_id: str = Field(min_length=1)
    k: int = Field(ge=1)
    recall_at_k: float = Field(ge=0.0, le=1.0)
    evidence_traceability_rate: float = Field(ge=0.0, le=1.0)
    p50_latency_ms: float = Field(ge=0.0)
    peak_ram_mb: float = Field(ge=0.0)
    query_count: int = Field(ge=1)


class LightRAGExternalProbe:
    """Optional external `lightrag` / `lightrag-hku` runtime availability probe."""

    ENGINE_ID = "unimemory-lightrag-external-optional"
    CANDIDATE_PACKAGES = ("lightrag", "lightrag_hku")

    @classmethod
    def probe_runtime(cls) -> OptionalRuntimeProbe:
        found = [pkg for pkg in cls.CANDIDATE_PACKAGES if importlib.util.find_spec(pkg) is not None]
        if not found:
            return OptionalRuntimeProbe(
                engine_id=cls.ENGINE_ID,
                available=False,
                missing_packages=cls.CANDIDATE_PACKAGES,
                error_code="ENGINE_UNAVAILABLE",
                reason="Optional lightrag / lightrag-hku package not installed; using pure-Python LightRAGPatternRetriever.",
            )
        return OptionalRuntimeProbe(
            engine_id=cls.ENGINE_ID,
            available=True,
            missing_packages=(),
            reason=f"External LightRAG package available: {', '.join(found)}",
        )


class LightRAGPatternRetriever:
    """Pure-Python dual-level (entity-specific + global-theme) retriever over GraphProjection."""

    engine_id = "unimemory-lightrag-pattern-v1"

    def retrieve(
        self,
        projection: GraphProjection,
        query_text: str,
        *,
        mode: str = "hybrid",
        k: int = 5,
    ) -> tuple[DocumentHit, ...]:
        q_tokens = _tokenize(query_text)
        if not q_tokens:
            return ()

        node_map = {n.node_id: n for n in projection.nodes}
        source_evidence: dict[str, list[EvidenceReference]] = defaultdict(list)
        source_scores: dict[str, float] = defaultdict(float)
        source_nodes: dict[str, set[str]] = defaultdict(set)
        source_levels: dict[str, set[str]] = defaultdict(set)

        # Level 1 (Entity-specific): match query tokens against node names, keys, descriptions, and direct edges
        matched_node_ids: set[str] = set()
        if mode in ("entity", "hybrid"):
            for node in projection.nodes:
                n_tokens = _tokenize(f"{node.display_name} {node.canonical_key} {node.description}")
                overlap = q_tokens & n_tokens
                if not overlap:
                    continue
                matched_node_ids.add(node.node_id)
                base_score = len(overlap) / float(len(q_tokens))
                for ev in node.evidence:
                    source_evidence[ev.source_id].append(ev)
                    source_scores[ev.source_id] += base_score
                    source_nodes[ev.source_id].add(node.node_id)
                    source_levels[ev.source_id].add("entity")

            for edge in projection.edges:
                if edge.source_node_id in matched_node_ids or edge.target_node_id in matched_node_ids:
                    for ev in edge.evidence:
                        source_evidence[ev.source_id].append(ev)
                        source_scores[ev.source_id] += 0.75 * edge.confidence
                        source_nodes[ev.source_id].add(edge.source_node_id)
                        source_nodes[ev.source_id].add(edge.target_node_id)
                        source_levels[ev.source_id].add("entity")

        # Level 2 (Global-theme): match query tokens against edge predicates + community neighborhood context
        if mode in ("theme", "hybrid"):
            for edge in projection.edges:
                src_node = node_map.get(edge.source_node_id)
                dst_node = node_map.get(edge.target_node_id)
                theme_text = " ".join(
                    filter(
                        None,
                        (
                            edge.predicate.replace("_", " "),
                            src_node.display_name if src_node else "",
                            dst_node.display_name if dst_node else "",
                            edge.provenance,
                        ),
                    )
                )
                overlap = q_tokens & _tokenize(theme_text)
                if not overlap:
                    continue
                theme_score = (len(overlap) / float(len(q_tokens))) * edge.confidence
                for ev in edge.evidence:
                    source_evidence[ev.source_id].append(ev)
                    source_scores[ev.source_id] += theme_score
                    source_nodes[ev.source_id].add(edge.source_node_id)
                    source_nodes[ev.source_id].add(edge.target_node_id)
                    source_levels[ev.source_id].add("theme")

        hits: list[DocumentHit] = []
        for sid, score in sorted(source_scores.items(), key=lambda item: (-item[1], item[0]))[:k]:
            levels = source_levels[sid]
            level = "hybrid" if len(levels) > 1 else next(iter(levels))
            # Deduplicate evidence references by source_id + provenance
            seen_ev: set[tuple[str, str]] = set()
            uniq_evs: list[EvidenceReference] = []
            for ev in source_evidence[sid]:
                key = (ev.source_id, ev.provenance)
                if key not in seen_ev:
                    seen_ev.add(key)
                    uniq_evs.append(ev)
            hits.append(
                DocumentHit(
                    source_id=sid,
                    score=round(score, 6),
                    retrieval_level=level,
                    matched_node_ids=tuple(sorted(source_nodes[sid])),
                    evidence=tuple(uniq_evs),
                )
            )
        return tuple(hits)

    def evaluate(
        self,
        dataset: DocumentRetrievalDataset,
        *,
        k: int = 5,
    ) -> tuple[list[DocumentRetrievalResult], DocumentScorecard]:
        tracemalloc.start()
        results: list[DocumentRetrievalResult] = []
        recalls: list[float] = []
        latencies: list[float] = []
        total_hits = 0
        traced_hits = 0

        for q in dataset.queries:
            t0 = time.perf_counter()
            hits = self.retrieve(dataset.projection, q.query_text, mode=q.mode, k=k)
            lat_ms = (time.perf_counter() - t0) * 1000.0
            latencies.append(lat_ms)
            ranked_ids = [h.source_id for h in hits]
            recalls.append(recall_at_k(q.relevant_source_ids, ranked_ids, k))
            total_hits += len(hits)
            traced_hits += sum(1 for h in hits if len(h.evidence) > 0)
            results.append(
                DocumentRetrievalResult(
                    query_id=q.query_id,
                    hits=hits,
                    latency_ms=round(lat_ms, 4),
                )
            )

        _, peak_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        ordered_lat = sorted(latencies)
        p50_idx = min(len(ordered_lat) - 1, max(0, math.ceil(0.5 * len(ordered_lat)) - 1))
        trace_rate = (traced_hits / float(total_hits)) if total_hits > 0 else 1.0
        scorecard = DocumentScorecard(
            engine_id=self.engine_id,
            k=k,
            recall_at_k=round(sum(recalls) / float(len(recalls)), 6),
            evidence_traceability_rate=round(trace_rate, 6),
            p50_latency_ms=round(ordered_lat[p50_idx], 4),
            peak_ram_mb=round(peak_bytes / (1024 * 1024), 4),
            query_count=len(dataset.queries),
        )
        return results, scorecard
