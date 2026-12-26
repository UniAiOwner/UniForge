"""Deterministic, read-only retrieval benchmark runner for synthetic fixtures.

The runner accepts only frozen manifests and an adapter that receives a
snapshot reference, never an authoritative database path. Production dataset
loading, worker isolation and aggregate-scope execution remain separate gates.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from math import ceil
from statistics import mean
from time import perf_counter
from typing import Protocol

from pydantic import Field, model_validator

from unimemory.graph_intelligence.benchmarks.contracts import (
    BenchmarkDatasetManifest,
    BenchmarkQueryResult,
    BenchmarkResultRecord,
    BenchmarkRunManifest,
    BenchmarkRunStatus,
    BenchmarkSplitManifest,
    benchmark_digest,
)
from unimemory.graph_intelligence.benchmarks.metrics import (
    hits_at_k,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)
from unimemory.graph_intelligence.contracts import ContractModel, ProjectionScope, ScopeKind, SnapshotStatus
from unimemory.graph_intelligence.projection.snapshot import GraphSnapshotStore


class BenchmarkQuery(ContractModel):
    """Evaluation query without copied source-document payloads."""

    query_id: str = Field(min_length=1)
    query_text: str = Field(min_length=1)
    relevance_by_candidate: dict[str, int]

    @model_validator(mode="after")
    def validate_relevance(self) -> "BenchmarkQuery":
        if not self.query_id.strip() or not self.query_text.strip():
            raise ValueError("query ID and query text must be non-empty")
        if any(not key.strip() for key in self.relevance_by_candidate):
            raise ValueError("relevance candidate IDs must be non-empty")
        if any(
            not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 3
            for value in self.relevance_by_candidate.values()
        ):
            raise ValueError("relevance grades must be integers between 0 and 3")
        if not any(value > 0 for value in self.relevance_by_candidate.values()):
            raise ValueError("each benchmark query must have at least one relevant candidate")
        return self


class CandidateScore(ContractModel):
    """Adapter output: opaque candidate identity plus a raw, uncalibrated score."""

    candidate_id: str = Field(min_length=1)
    score: float

    @model_validator(mode="after")
    def validate_score(self) -> "CandidateScore":
        if not self.candidate_id.strip():
            raise ValueError("candidate ID must be non-empty")
        if not math.isfinite(self.score):
            raise ValueError("candidate score must be finite")
        return self


class BenchmarkAdapter(Protocol):
    """Read-only retrieval interface; adapters receive no authoritative DB handle."""

    engine_id: str
    engine_version: str

    def retrieve(
        self,
        query_text: str,
        *,
        snapshot_id: str,
        scope: ProjectionScope,
        top_k: int,
        seed: int,
    ) -> Sequence[CandidateScore]: ...


def _nearest_rank_percentile(values: Sequence[float], percentile: float) -> float:
    ordered = sorted(values)
    if not ordered:
        raise ValueError("percentile requires at least one measurement")
    index = max(0, ceil(percentile * len(ordered)) - 1)
    return ordered[index]


class BenchmarkRunner:
    """Run one frozen retrieval test split and emit an immutable result record."""

    def run(
        self,
        *,
        dataset: BenchmarkDatasetManifest,
        split: BenchmarkSplitManifest,
        manifest: BenchmarkRunManifest,
        queries: Sequence[BenchmarkQuery],
        adapter: BenchmarkAdapter,
        snapshot_store: GraphSnapshotStore,
        top_k: int = 10,
    ) -> BenchmarkResultRecord:
        if isinstance(top_k, bool) or top_k < 1:
            raise ValueError("top_k must be a positive integer")
        if not dataset.synthetic_only:
            raise PermissionError("initial runner accepts synthetic-only datasets")
        if dataset.scope.kind != ScopeKind.PROJECT:
            raise PermissionError("initial runner accepts one explicit PROJECT scope only")
        if manifest.scope != dataset.scope:
            raise ValueError("run scope differs from dataset scope")
        if manifest.task_id != dataset.task_id:
            raise ValueError("run task_id differs from dataset task_id")
        if (
            manifest.snapshot_id != dataset.snapshot_id
            or manifest.snapshot_digest != dataset.snapshot_digest
        ):
            raise ValueError("run snapshot identity differs from dataset snapshot")
        if (
            manifest.dataset_id != dataset.dataset_id
            or manifest.dataset_version != dataset.dataset_version
            or manifest.dataset_digest != dataset.dataset_digest
        ):
            raise ValueError("run dataset identity differs from dataset manifest")
        if (
            manifest.split_manifest_digest != dataset.split_manifest_digest
            or benchmark_digest(split) != dataset.split_manifest_digest
        ):
            raise ValueError("split manifest digest mismatch")
        if split.dataset_id != dataset.dataset_id or split.dataset_version != dataset.dataset_version:
            raise ValueError("split manifest references a different dataset")
        if manifest.engine_id != adapter.engine_id or manifest.engine_version != adapter.engine_version:
            raise ValueError("run engine identity differs from adapter")
        projection = snapshot_store.load(manifest.snapshot_id)
        if projection.manifest.status != SnapshotStatus.COMPLETE:
            raise PermissionError("benchmark runner refuses incomplete graph snapshots")
        if projection.manifest.scope != dataset.scope:
            raise ValueError("loaded snapshot scope differs from dataset scope")
        if projection.manifest.content_digest != manifest.snapshot_digest:
            raise ValueError("loaded snapshot digest differs from run manifest")
        if projection.manifest.snapshot_id != dataset.snapshot_id:
            raise ValueError("loaded snapshot identity differs from dataset manifest")
        if len(split.train_ids) + len(split.validation_ids) + len(split.test_ids) != dataset.sample_count:
            raise ValueError("dataset sample_count differs from split membership count")
        if not split.test_ids:
            raise ValueError("test split must contain at least one query")

        query_by_id = {query.query_id: query for query in queries}
        if len(query_by_id) != len(queries):
            raise ValueError("query IDs must be unique")
        if set(query_by_id) != set(split.test_ids):
            raise ValueError("queries must match the test split IDs exactly")

        query_results: list[BenchmarkQueryResult] = []
        latencies: list[float] = []
        metric_values: dict[str, list[float]] = {
            f"recall@{top_k}": [],
            f"precision@{top_k}": [],
            "mrr": [],
            f"ndcg@{top_k}": [],
            f"hits@{top_k}": [],
        }
        warnings: list[str] = []
        failed = 0

        for query_id in sorted(query_by_id):
            query = query_by_id[query_id]
            started = perf_counter()
            try:
                candidates = tuple(
                    adapter.retrieve(
                        query.query_text,
                        snapshot_id=manifest.snapshot_id,
                        scope=dataset.scope,
                        top_k=top_k,
                        seed=manifest.seed,
                    )
                )
                elapsed_ms = (perf_counter() - started) * 1000.0
                if any(not isinstance(item, CandidateScore) for item in candidates):
                    raise TypeError("adapter must return CandidateScore values")
                candidate_ids = [item.candidate_id for item in candidates]
                if len(candidate_ids) != len(set(candidate_ids)):
                    raise ValueError("adapter returned duplicate candidate IDs")
                ranked = tuple(
                    sorted(candidates, key=lambda item: (-item.score, item.candidate_id))[:top_k]
                )
                ranked_ids = tuple(item.candidate_id for item in ranked)
                raw_scores = tuple(item.score for item in ranked)
                relevant = {
                    candidate_id
                    for candidate_id, grade in query.relevance_by_candidate.items()
                    if grade > 0
                }
                metric_values[f"recall@{top_k}"].append(recall_at_k(relevant, ranked_ids, top_k))
                metric_values[f"precision@{top_k}"].append(precision_at_k(relevant, ranked_ids, top_k))
                metric_values["mrr"].append(reciprocal_rank(relevant, ranked_ids))
                metric_values[f"ndcg@{top_k}"].append(
                    ndcg_at_k(query.relevance_by_candidate, ranked_ids, top_k)
                )
                metric_values[f"hits@{top_k}"].append(hits_at_k(relevant, ranked_ids, top_k))
                query_results.append(
                    BenchmarkQueryResult(
                        query_id=query_id,
                        ranked_candidate_ids=ranked_ids,
                        raw_scores=raw_scores,
                        relevance_by_candidate=query.relevance_by_candidate,
                    )
                )
                latencies.append(elapsed_ms)
            except Exception as exc:
                failed += 1
                warnings.append(f"query {query_id} failed ({type(exc).__name__})")

        completed = len(query_results)
        if completed == 0:
            status = BenchmarkRunStatus.FAILED
        elif failed:
            status = BenchmarkRunStatus.PARTIAL
        else:
            status = BenchmarkRunStatus.SUCCESS

        metrics = {
            name: mean(values)
            for name, values in metric_values.items()
            if values
        }
        return BenchmarkResultRecord(
            run_manifest_digest=benchmark_digest(manifest),
            status=status,
            total_query_count=len(split.test_ids),
            completed_query_count=completed,
            failed_query_count=failed,
            skipped_query_count=0,
            metrics=metrics,
            query_results=tuple(sorted(query_results, key=lambda item: item.query_id)),
            latency_p50_ms=_nearest_rank_percentile(latencies, 0.50) if latencies else None,
            latency_p95_ms=_nearest_rank_percentile(latencies, 0.95) if latencies else None,
            latency_p99_ms=_nearest_rank_percentile(latencies, 0.99) if latencies else None,
            warnings=tuple(warnings),
        )
