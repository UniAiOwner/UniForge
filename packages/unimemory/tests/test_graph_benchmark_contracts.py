from __future__ import annotations

import math

import pytest
from pydantic import ValidationError

from unimemory.graph_intelligence.benchmarks.contracts import (
    BenchmarkDatasetManifest,
    BenchmarkQueryResult,
    BenchmarkResultRecord,
    BenchmarkRunManifest,
    BenchmarkRunStatus,
    BenchmarkSplitManifest,
    benchmark_digest,
)
from unimemory.graph_intelligence.contracts import ProjectionScope, ScopeKind


def _scope() -> ProjectionScope:
    return ProjectionScope(kind=ScopeKind.PROJECT, project_id="benchmark-project")


def _digest(char: str = "a") -> str:
    return char * 64


def _run_manifest() -> BenchmarkRunManifest:
    return BenchmarkRunManifest(
        benchmark_id="retrieval-smoke",
        benchmark_version="1.0.0",
        task_id="memory-retrieval",
        source_commit="d" * 40,
        snapshot_id="gif_snapshot_001",
        snapshot_digest=_digest("a"),
        dataset_id="synthetic-retrieval",
        dataset_version="1.0.0",
        dataset_digest=_digest("b"),
        split_manifest_digest=_digest("c"),
        engine_id="fts5-baseline",
        engine_version="sqlite-builtin",
        engine_config_digest=_digest("d"),
        scope=_scope(),
        seed=7,
        repetition=1,
        python_version="3.11",
        environment_digest=_digest("e"),
        metric_definitions_version="1.0.0",
    )


def test_split_manifest_rejects_overlap_between_splits() -> None:
    with pytest.raises(ValidationError, match="more than one split"):
        BenchmarkSplitManifest(
            split_id="split-1",
            dataset_id="synthetic",
            dataset_version="1.0.0",
            train_ids=("q1", "q2"),
            validation_ids=("q2",),
            test_ids=("q3",),
            holdout_dimensions=("entity", "source_family"),
        )


def test_split_manifest_requires_a_holdout_dimension_and_examples() -> None:
    with pytest.raises(ValidationError):
        BenchmarkSplitManifest(
            split_id="split-1",
            dataset_id="synthetic",
            dataset_version="1.0.0",
            holdout_dimensions=(),
        )


def test_dataset_manifest_binds_digest_snapshot_and_scope() -> None:
    dataset = BenchmarkDatasetManifest(
        dataset_id="synthetic-retrieval",
        dataset_version="1.0.0",
        task_id="memory-retrieval",
        snapshot_id="gif_snapshot_001",
        snapshot_digest=_digest("a"),
        dataset_digest=_digest("b"),
        split_manifest_digest=_digest("c"),
        scope=_scope(),
        sample_count=3,
        synthetic_only=True,
        language_slices=("en", "hi", "hinglish"),
    )
    assert dataset.scope.project_id == "benchmark-project"
    assert dataset.synthetic_only is True


def test_dataset_manifest_rejects_malformed_digest() -> None:
    with pytest.raises(ValidationError):
        BenchmarkDatasetManifest(
            dataset_id="synthetic",
            dataset_version="1.0.0",
            task_id="retrieval",
            snapshot_id="snapshot",
            snapshot_digest="not-a-digest",
            dataset_digest=_digest(),
            split_manifest_digest=_digest(),
            scope=_scope(),
            sample_count=1,
        )


def test_run_manifest_is_reproducibly_digestible() -> None:
    manifest = _run_manifest()
    assert benchmark_digest(manifest) == benchmark_digest(manifest.model_dump(mode="json"))


def test_query_result_rejects_unaligned_or_non_finite_scores() -> None:
    with pytest.raises(ValidationError, match="align one-to-one"):
        BenchmarkQueryResult(
            query_id="q1",
            ranked_candidate_ids=("a", "b"),
            raw_scores=(0.8,),
        )
    with pytest.raises(ValidationError, match="finite"):
        BenchmarkQueryResult(
            query_id="q1",
            ranked_candidate_ids=("a",),
            raw_scores=(math.nan,),
        )


def test_result_record_enforces_query_accounting_and_latency_order() -> None:
    query = BenchmarkQueryResult(
        query_id="q1",
        ranked_candidate_ids=("m1", "m2"),
        raw_scores=(0.9, 0.4),
        relevance_by_candidate={"m1": 3, "m2": 0},
    )
    record = BenchmarkResultRecord(
        run_manifest_digest=benchmark_digest(_run_manifest()),
        status=BenchmarkRunStatus.PARTIAL,
        total_query_count=2,
        completed_query_count=1,
        failed_query_count=0,
        skipped_query_count=1,
        metrics={"mrr": 1.0, "recall_at_5": 1.0},
        query_results=(query,),
        latency_p50_ms=1.0,
        latency_p95_ms=2.0,
        latency_p99_ms=3.0,
        peak_memory_bytes=1024,
    )
    assert record.completed_query_count == 1
    with pytest.raises(ValidationError, match="sum to total_query_count"):
        BenchmarkResultRecord(
            run_manifest_digest=benchmark_digest(_run_manifest()),
            status=BenchmarkRunStatus.PARTIAL,
            total_query_count=2,
            completed_query_count=1,
            failed_query_count=2,
            skipped_query_count=0,
            query_results=(query,),
        )
    with pytest.raises(ValidationError, match="monotonically"):
        BenchmarkResultRecord(
            run_manifest_digest=benchmark_digest(_run_manifest()),
            status=BenchmarkRunStatus.PARTIAL,
            total_query_count=1,
            completed_query_count=1,
            failed_query_count=0,
            skipped_query_count=0,
            query_results=(query,),
            latency_p50_ms=4.0,
            latency_p95_ms=2.0,
        )


def test_success_and_failed_statuses_are_not_ambiguous() -> None:
    query = BenchmarkQueryResult(query_id="q1")
    with pytest.raises(ValidationError, match="SUCCESS status"):
        BenchmarkResultRecord(
            run_manifest_digest=_digest(),
            status=BenchmarkRunStatus.SUCCESS,
            total_query_count=1,
            completed_query_count=0,
            failed_query_count=1,
            skipped_query_count=0,
        )
    with pytest.raises(ValidationError, match="FAILED status"):
        BenchmarkResultRecord(
            run_manifest_digest=_digest(),
            status=BenchmarkRunStatus.FAILED,
            total_query_count=1,
            completed_query_count=1,
            failed_query_count=0,
            skipped_query_count=0,
            query_results=(query,),
        )
