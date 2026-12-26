"""P5.6–P5.7 Multi-Seed Temporal Benchmark Comparison & Future-Leakage Verification."""

from __future__ import annotations

import math
import time
import tracemalloc
from collections import defaultdict
from collections.abc import Sequence
from typing import Protocol

from pydantic import Field

from unimemory.graph_intelligence.benchmarks.metrics import hits_at_k, reciprocal_rank
from unimemory.graph_intelligence.contracts import ContractModel, GraphProjection
from unimemory.graph_intelligence.temporal.adapters import (
    GraphitiPatternAdapter,
    TGNTemporalAdapter,
)
from unimemory.graph_intelligence.temporal.dataset import (
    TemporalDataset,
    generate_temporal_dataset,
    reconstruct_historical_graph,
    verify_no_future_leakage,
)
from unimemory.graph_intelligence.temporal.rule_reasoner import (
    RecencyBaseline,
    TemporalRuleReasoner,
)


class TemporalModelSummary(ContractModel):
    model_name: str = Field(min_length=1)
    available: bool = True
    error_code: str | None = None
    seeds_evaluated: tuple[int, ...] = ()
    mean_mrr: float = 0.0
    mean_hits_at_k: float = 0.0
    p50_latency_ms: float = 0.0
    peak_ram_mb: float = 0.0


class TemporalComparisonReport(ContractModel):
    seeds: tuple[int, ...]
    k: int
    leakage_checks_passed: bool
    best_model: str
    best_mrr: float
    results: tuple[TemporalModelSummary, ...]


def _percentile(values: Sequence[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return round(ordered[idx], 4)


class _TemporalRanker(Protocol):
    def rank_candidates(
        self,
        projection: GraphProjection,
        source_id: str,
        candidates: Sequence[str],
        *,
        as_of: str,
    ) -> list[tuple[str, float]]: ...


def _eval_temporal_ranker(
    ranker: _TemporalRanker,
    dataset: TemporalDataset,
    *,
    k: int = 5,
) -> tuple[float, float, list[float], float]:
    hist_proj = reconstruct_historical_graph(
        dataset,
        as_of_valid=dataset.cutoff_valid_at,
        as_of_tx=dataset.cutoff_tx_at,
    )
    verify_no_future_leakage(
        hist_proj,
        as_of_valid=dataset.cutoff_valid_at,
        as_of_tx=dataset.cutoff_tx_at,
    )
    all_node_ids = [n.node_id for n in dataset.nodes]

    by_source: dict[str, set[str]] = defaultdict(set)
    for ev in dataset.test_events:
        by_source[ev.source_node_id].add(ev.target_node_id)

    mrrs: list[float] = []
    hits: list[float] = []
    latencies_ms: list[float] = []

    tracemalloc.start()
    try:
        for src, relevant in sorted(by_source.items()):
            candidates = [nid for nid in all_node_ids if nid != src]
            t0 = time.perf_counter()
            scored = ranker.rank_candidates(
                hist_proj,
                src,
                candidates,
                as_of=dataset.cutoff_valid_at,
            )
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)
            ranked_ids = [cid for cid, _ in scored]
            mrrs.append(reciprocal_rank(relevant, ranked_ids))
            hits.append(hits_at_k(relevant, ranked_ids, k))
        _, peak_bytes = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    n = float(max(1, len(mrrs)))
    return (
        sum(mrrs) / n,
        sum(hits) / n,
        latencies_ms,
        round(peak_bytes / (1024 * 1024), 4),
    )


def run_temporal_comparison(
    *,
    seeds: tuple[int, ...] = (11, 22, 33),
    k: int = 5,
) -> TemporalComparisonReport:
    """Run multi-seed temporal benchmark with strict anti-future-leakage verification."""
    datasets = [generate_temporal_dataset(seed=s) for s in seeds]
    models: list[tuple[str, _TemporalRanker]] = [
        ("TemporalRuleReasoner", TemporalRuleReasoner()),
        ("RecencyBaseline", RecencyBaseline()),
    ]
    summaries: list[TemporalModelSummary] = []

    for name, ranker in models:
        mrr_vals: list[float] = []
        hit_vals: list[float] = []
        all_lat: list[float] = []
        max_ram = 0.0
        for ds in datasets:
            mrr, h, lats, ram = _eval_temporal_ranker(ranker, ds, k=k)
            mrr_vals.append(mrr)
            hit_vals.append(h)
            all_lat.extend(lats)
            max_ram = max(max_ram, ram)
        summaries.append(
            TemporalModelSummary(
                model_name=name,
                available=True,
                seeds_evaluated=seeds,
                mean_mrr=round(sum(mrr_vals) / len(mrr_vals), 6),
                mean_hits_at_k=round(sum(hit_vals) / len(hit_vals), 6),
                p50_latency_ms=_percentile(all_lat, 50.0),
                peak_ram_mb=max_ram,
            )
        )

    for probe in (TGNTemporalAdapter.probe_runtime(), GraphitiPatternAdapter.probe_runtime()):
        summaries.append(
            TemporalModelSummary(
                model_name=probe.engine_id,
                available=probe.available,
                error_code=probe.error_code,
                seeds_evaluated=seeds if probe.available else (),
            )
        )

    best = max((s for s in summaries if s.available), key=lambda s: (s.mean_mrr, s.mean_hits_at_k))
    return TemporalComparisonReport(
        seeds=seeds,
        k=k,
        leakage_checks_passed=True,
        best_model=best.model_name,
        best_mrr=best.mean_mrr,
        results=tuple(summaries),
    )
