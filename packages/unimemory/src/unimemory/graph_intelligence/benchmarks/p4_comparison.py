"""P4.7–P4.9 Multi-Seed Benchmark Comparison & Formal Adoption/Rejection Gate."""

from __future__ import annotations

import math
import time
import tracemalloc
from collections import defaultdict
from collections.abc import Sequence
from enum import StrEnum
from typing import Protocol

from pydantic import Field

from unimemory.graph_intelligence.benchmarks.metrics import (
    auprc,
    hits_at_k,
    precision_at_k,
    reciprocal_rank,
)
from unimemory.graph_intelligence.benchmarks.p4_baselines import (
    AdamicAdarBaseline,
    CommonNeighborsBaseline,
    GraphFeatureLogisticBaseline,
    PPRBaseline,
    ResourceAllocationBaseline,
)
from unimemory.graph_intelligence.benchmarks.p4_dataset import (
    P4BenchmarkDataset,
    generate_p4_benchmark_dataset,
    verify_anti_leakage,
)
from unimemory.graph_intelligence.contracts import ContractModel, GraphProjection
from unimemory.graph_intelligence.engines.neogfm_adapter import NeoGFMAdapter
from unimemory.graph_intelligence.engines.pykeen_adapter import PyKEENAdapter


class AdoptionVerdict(StrEnum):
    ADOPT = "ADOPT"
    CONDITIONAL = "CONDITIONAL"
    REJECT = "REJECT"


class CandidateBenchmarkSummary(ContractModel):
    model_name: str = Field(min_length=1)
    available: bool = True
    error_code: str | None = None
    seeds_evaluated: tuple[int, ...] = ()
    mean_mrr: float = 0.0
    mrr_std: float = 0.0
    mrr_iqr: float = 0.0
    mrr_ci95_low: float = 0.0
    mrr_ci95_high: float = 0.0
    mean_hits_at_k: float = 0.0
    mean_precision_at_k: float = 0.0
    mean_auprc: float = 0.0
    p50_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    peak_ram_mb: float = 0.0


class ModelAdoptionDecision(ContractModel):
    candidate_name: str = Field(min_length=1)
    verdict: AdoptionVerdict
    best_baseline_name: str = Field(min_length=1)
    best_baseline_mrr: float
    candidate_mrr: float
    mrr_delta: float
    reason: str = Field(min_length=1)


class P4ComparisonReport(ContractModel):
    seeds: tuple[int, ...]
    k: int
    best_deterministic_baseline: str
    best_deterministic_mrr: float
    results: tuple[CandidateBenchmarkSummary, ...]
    decisions: tuple[ModelAdoptionDecision, ...]


def _percentile(values: Sequence[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return round(ordered[idx], 4)


class _CandidateRanker(Protocol):
    def rank_candidates(
        self,
        projection: GraphProjection,
        source_id: str,
        candidates: Sequence[str],
    ) -> list[tuple[str, float]]: ...


def _evaluate_ranker_on_dataset(
    ranker: _CandidateRanker,
    dataset: P4BenchmarkDataset,
    *,
    k: int = 5,
) -> tuple[float, float, float, float, list[float], float]:
    proj = dataset.train_projection
    train_pairs = {(e.source_node_id, e.target_node_id) for e in dataset.train_edges}
    by_source: dict[str, set[str]] = defaultdict(set)
    for edge in dataset.test_edges:
        by_source[edge.source_node_id].add(edge.target_node_id)

    mrrs: list[float] = []
    hits: list[float] = []
    precs: list[float] = []
    auprcs: list[float] = []
    latencies_ms: list[float] = []

    tracemalloc.start()
    try:
        for src, relevant in sorted(by_source.items()):
            candidates = [
                nid for nid in dataset.all_node_ids if nid != src and (src, nid) not in train_pairs
            ]
            t0 = time.perf_counter()
            scored = ranker.rank_candidates(proj, src, candidates)
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)
            ranked_ids = [cid for cid, _ in scored]
            score_map = {cid: float(sc) for cid, sc in scored}
            label_map = {cid: (1 if cid in relevant else 0) for cid in candidates}

            mrrs.append(reciprocal_rank(relevant, ranked_ids))
            hits.append(hits_at_k(relevant, ranked_ids, k))
            precs.append(precision_at_k(relevant, ranked_ids, k))
            auprcs.append(auprc(score_map, label_map))
        _, peak_bytes = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    n = float(max(1, len(mrrs)))
    return (
        sum(mrrs) / n,
        sum(hits) / n,
        sum(precs) / n,
        sum(auprcs) / n,
        latencies_ms,
        round(peak_bytes / (1024 * 1024), 4),
    )


def evaluate_adoption_gate(
    candidate: CandidateBenchmarkSummary,
    *,
    best_baseline_name: str,
    best_baseline_mrr: float,
    min_mrr_gain: float = 0.01,
) -> ModelAdoptionDecision:
    """Formal ADOPT / CONDITIONAL / REJECT gate against the best deterministic baseline."""
    delta = round(candidate.mean_mrr - best_baseline_mrr, 6)
    if not candidate.available:
        return ModelAdoptionDecision(
            candidate_name=candidate.model_name,
            verdict=AdoptionVerdict.REJECT,
            best_baseline_name=best_baseline_name,
            best_baseline_mrr=round(best_baseline_mrr, 6),
            candidate_mrr=0.0,
            mrr_delta=round(-best_baseline_mrr, 6),
            reason=f"Runtime unavailable ({candidate.error_code or 'ENGINE_UNAVAILABLE'}); deterministic baseline retained.",
        )
    if candidate.mean_mrr <= best_baseline_mrr:
        return ModelAdoptionDecision(
            candidate_name=candidate.model_name,
            verdict=AdoptionVerdict.REJECT,
            best_baseline_name=best_baseline_name,
            best_baseline_mrr=round(best_baseline_mrr, 6),
            candidate_mrr=round(candidate.mean_mrr, 6),
            mrr_delta=delta,
            reason=f"Did not beat best deterministic baseline '{best_baseline_name}' (delta={delta:+.4f}).",
        )
    if delta < min_mrr_gain:
        return ModelAdoptionDecision(
            candidate_name=candidate.model_name,
            verdict=AdoptionVerdict.CONDITIONAL,
            best_baseline_name=best_baseline_name,
            best_baseline_mrr=round(best_baseline_mrr, 6),
            candidate_mrr=round(candidate.mean_mrr, 6),
            mrr_delta=delta,
            reason=f"Marginal MRR gain ({delta:+.4f} < {min_mrr_gain:.4f}); requires isolated canary.",
        )
    return ModelAdoptionDecision(
        candidate_name=candidate.model_name,
        verdict=AdoptionVerdict.ADOPT,
        best_baseline_name=best_baseline_name,
        best_baseline_mrr=round(best_baseline_mrr, 6),
        candidate_mrr=round(candidate.mean_mrr, 6),
        mrr_delta=delta,
        reason=f"Exceeded best deterministic baseline '{best_baseline_name}' by {delta:+.4f} MRR.",
    )


def run_p4_multi_seed_comparison(
    *,
    seeds: tuple[int, ...] = (11, 22, 33, 44, 55, 66, 77, 88, 99, 110),
    k: int = 5,
    extra_candidates: Sequence[CandidateBenchmarkSummary] = (),
) -> P4ComparisonReport:
    """Run repeated-seed P4 evaluation across all deterministic baselines and optional ML probes."""
    datasets = [generate_p4_benchmark_dataset(seed=s) for s in seeds]
    for ds in datasets:
        verify_anti_leakage(ds)

    baseline_names = (
        "CommonNeighbors",
        "AdamicAdar",
        "ResourceAllocation",
        "PPR",
        "GraphFeatureLogisticBaseline",
    )
    summaries: list[CandidateBenchmarkSummary] = []

    for b_name in baseline_names:
        mrr_vals: list[float] = []
        hit_vals: list[float] = []
        prec_vals: list[float] = []
        auprc_vals: list[float] = []
        all_lat: list[float] = []
        max_ram = 0.0

        for ds in datasets:
            if b_name == "CommonNeighbors":
                ranker: _CandidateRanker = CommonNeighborsBaseline()
            elif b_name == "AdamicAdar":
                ranker = AdamicAdarBaseline()
            elif b_name == "ResourceAllocation":
                ranker = ResourceAllocationBaseline()
            elif b_name == "PPR":
                ranker = PPRBaseline()
            else:
                clf = GraphFeatureLogisticBaseline(seed=ds.seed)
                clf.fit(ds.train_projection, ds.train_edges)
                ranker = clf

            mrr, h, p, ap, lats, ram = _evaluate_ranker_on_dataset(ranker, ds, k=k)
            mrr_vals.append(mrr)
            hit_vals.append(h)
            prec_vals.append(p)
            auprc_vals.append(ap)
            all_lat.extend(lats)
            max_ram = max(max_ram, ram)

        mean_mrr = sum(mrr_vals) / len(mrr_vals)
        var_mrr = sum((v - mean_mrr) ** 2 for v in mrr_vals) / max(1, len(mrr_vals))
        std_mrr = math.sqrt(var_mrr)
        q25 = _percentile(mrr_vals, 25.0)
        q75 = _percentile(mrr_vals, 75.0)
        ci_half = 1.96 * (std_mrr / math.sqrt(max(1, len(mrr_vals))))
        summaries.append(
            CandidateBenchmarkSummary(
                model_name=b_name,
                available=True,
                seeds_evaluated=seeds,
                mean_mrr=round(mean_mrr, 6),
                mrr_std=round(std_mrr, 6),
                mrr_iqr=round(q75 - q25, 6),
                mrr_ci95_low=round(mean_mrr - ci_half, 6),
                mrr_ci95_high=round(mean_mrr + ci_half, 6),
                mean_hits_at_k=round(sum(hit_vals) / len(hit_vals), 6),
                mean_precision_at_k=round(sum(prec_vals) / len(prec_vals), 6),
                mean_auprc=round(sum(auprc_vals) / len(auprc_vals), 6),
                p50_latency_ms=_percentile(all_lat, 50.0),
                p95_latency_ms=_percentile(all_lat, 95.0),
                peak_ram_mb=max_ram,
            )
        )

    best_base = max(summaries, key=lambda s: (s.mean_mrr, s.mean_auprc))

    for probe in (PyKEENAdapter.probe_runtime(), NeoGFMAdapter.probe_runtime()):
        summaries.append(
            CandidateBenchmarkSummary(
                model_name=probe.engine_id,
                available=probe.available,
                error_code=probe.error_code,
                seeds_evaluated=seeds if probe.available else (),
            )
        )

    summaries.extend(extra_candidates)

    decisions = tuple(
        evaluate_adoption_gate(
            s,
            best_baseline_name=best_base.model_name,
            best_baseline_mrr=best_base.mean_mrr,
        )
        for s in summaries
        if s.model_name != best_base.model_name
    )

    return P4ComparisonReport(
        seeds=seeds,
        k=k,
        best_deterministic_baseline=best_base.model_name,
        best_deterministic_mrr=best_base.mean_mrr,
        results=tuple(summaries),
        decisions=decisions,
    )
