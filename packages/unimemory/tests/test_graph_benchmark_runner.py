from __future__ import annotations

from dataclasses import dataclass

import pytest
from pydantic import ValidationError

from unimemory.graph_intelligence.benchmarks.contracts import (
    BenchmarkDatasetManifest,
    BenchmarkRunManifest,
    BenchmarkRunStatus,
    BenchmarkSplitManifest,
    benchmark_digest,
)
from unimemory.graph_intelligence.benchmarks.runner import (
    BenchmarkQuery,
    BenchmarkRunner,
    CandidateScore,
)
from unimemory.graph_intelligence.contracts import (
    GraphNode,
    GraphProjection,
    GraphSnapshotManifest,
    ProjectionScope,
    ScopeKind,
    TemporalSelector,
    projection_content_digest,
    stable_node_id,
    stable_snapshot_id,
)
from unimemory.graph_intelligence.projection.snapshot import GraphSnapshotStore


def _digest(char: str) -> str:
    return char * 64


def _fixtures(tmp_path):
    scope = ProjectionScope(kind=ScopeKind.PROJECT, project_id="synthetic-project")
    node = GraphNode(
        node_id=stable_node_id(scope, "MEMORY", "synthetic-node"),
        scope=scope,
        canonical_key="synthetic-node",
        display_name="Synthetic memory node",
    )
    nodes = (node,)
    edges = ()
    snapshot_digest = projection_content_digest(nodes, edges)
    temporal = TemporalSelector()
    snapshot_id = stable_snapshot_id(scope, temporal, "synthetic-source-revision", snapshot_digest)
    projection = GraphProjection(
        manifest=GraphSnapshotManifest(
            snapshot_id=snapshot_id,
            source_revision="synthetic-source-revision",
            scope=scope,
            temporal=temporal,
            node_count=len(nodes),
            edge_count=len(edges),
            content_digest=snapshot_digest,
        ),
        nodes=nodes,
        edges=edges,
    )
    snapshot_store = GraphSnapshotStore(tmp_path / "snapshots")
    snapshot_store.publish(projection)
    split = BenchmarkSplitManifest(
        split_id="split-v1",
        dataset_id="synthetic-retrieval",
        dataset_version="1.0.0",
        train_ids=("train-1",),
        validation_ids=("validation-1",),
        test_ids=("q1", "q2"),
        holdout_dimensions=("entity", "source_family"),
    )
    dataset = BenchmarkDatasetManifest(
        dataset_id="synthetic-retrieval",
        dataset_version="1.0.0",
        task_id="memory-retrieval",
        snapshot_id=snapshot_id,
        snapshot_digest=snapshot_digest,
        dataset_digest=_digest("b"),
        split_manifest_digest=benchmark_digest(split),
        scope=scope,
        sample_count=4,
        synthetic_only=True,
    )
    manifest = BenchmarkRunManifest(
        benchmark_id="retrieval-smoke",
        benchmark_version="1.0.0",
        task_id="memory-retrieval",
        source_commit="f" * 40,
        snapshot_id=dataset.snapshot_id,
        snapshot_digest=dataset.snapshot_digest,
        dataset_id=dataset.dataset_id,
        dataset_version=dataset.dataset_version,
        dataset_digest=dataset.dataset_digest,
        split_manifest_digest=dataset.split_manifest_digest,
        engine_id="fake-retriever",
        engine_version="1.0",
        engine_config_digest=_digest("c"),
        scope=scope,
        seed=13,
        repetition=1,
        python_version="3.11",
        environment_digest=_digest("d"),
        metric_definitions_version="1.0.0",
    )
    queries = (
        BenchmarkQuery(
            query_id="q1",
            query_text="synthetic alpha",
            relevance_by_candidate={"m1": 3, "m2": 0},
        ),
        BenchmarkQuery(
            query_id="q2",
            query_text="synthetic beta",
            relevance_by_candidate={"m3": 1, "m4": 0},
        ),
    )
    return dataset, split, manifest, queries, snapshot_store


@dataclass
class FakeAdapter:
    engine_id: str = "fake-retriever"
    engine_version: str = "1.0"
    fail_query: str | None = None

    def retrieve(self, query_text, *, snapshot_id, scope, top_k, seed):
        assert snapshot_id.startswith("gif_")
        assert scope.project_id == "synthetic-project"
        assert seed == 13
        if self.fail_query and query_text == self.fail_query:
            raise RuntimeError("private source content must not leak into warnings")
        if query_text.endswith("alpha"):
            return (CandidateScore(candidate_id="m2", score=0.2), CandidateScore(candidate_id="m1", score=0.9))
        return (CandidateScore(candidate_id="m4", score=0.1), CandidateScore(candidate_id="m3", score=0.8))


def test_runner_produces_deterministic_rankings_and_macro_metrics(tmp_path) -> None:
    dataset, split, manifest, queries, snapshot_store = _fixtures(tmp_path)
    runner = BenchmarkRunner()
    result = runner.run(
        dataset=dataset,
        split=split,
        manifest=manifest,
        snapshot_store=snapshot_store,
        queries=queries,
        adapter=FakeAdapter(),
        top_k=2,
    )
    assert result.status == BenchmarkRunStatus.SUCCESS
    assert result.completed_query_count == 2
    assert result.query_results[0].ranked_candidate_ids == ("m1", "m2")
    assert result.metrics["recall@2"] == pytest.approx(1.0)
    assert result.metrics["precision@2"] == pytest.approx(0.5)
    assert result.metrics["mrr"] == pytest.approx(1.0)
    assert result.metrics["ndcg@2"] == pytest.approx(1.0)
    assert result.metrics["hits@2"] == pytest.approx(1.0)


def test_runner_is_repeatable_for_same_frozen_inputs(tmp_path) -> None:
    dataset, split, manifest, queries, snapshot_store = _fixtures(tmp_path)
    runner = BenchmarkRunner()
    first = runner.run(dataset=dataset, split=split, manifest=manifest, snapshot_store=snapshot_store, queries=queries, adapter=FakeAdapter())
    second = runner.run(dataset=dataset, split=split, manifest=manifest, snapshot_store=snapshot_store, queries=queries, adapter=FakeAdapter())
    assert first.metrics == second.metrics
    assert first.query_results == second.query_results


def test_runner_records_query_failures_without_leaking_exception_text(tmp_path) -> None:
    dataset, split, manifest, queries, snapshot_store = _fixtures(tmp_path)
    result = BenchmarkRunner().run(
        dataset=dataset,
        split=split,
        manifest=manifest,
        snapshot_store=snapshot_store,
        queries=queries,
        adapter=FakeAdapter(fail_query="synthetic alpha"),
    )
    assert result.status == BenchmarkRunStatus.PARTIAL
    assert result.failed_query_count == 1
    assert result.completed_query_count == 1
    assert "private source content" not in " ".join(result.warnings)


def test_runner_rejects_non_synthetic_and_aggregate_scope_datasets(tmp_path) -> None:
    dataset, split, manifest, queries, snapshot_store = _fixtures(tmp_path)
    with pytest.raises(PermissionError, match="synthetic-only"):
        BenchmarkRunner().run(
            dataset=dataset.model_copy(update={"synthetic_only": False}),
            split=split,
            manifest=manifest,
            snapshot_store=snapshot_store,
            queries=queries,
            adapter=FakeAdapter(),
        )
    aggregate_scope = ProjectionScope(
        kind=ScopeKind.APPROVED_AGGREGATE,
        aggregate_id="aggregate-1",
        approval_reference="approval-1",
    )
    aggregate_dataset = dataset.model_copy(update={"scope": aggregate_scope})
    with pytest.raises(PermissionError, match="one explicit PROJECT scope"):
        BenchmarkRunner().run(
            dataset=aggregate_dataset,
            split=split,
            manifest=manifest,
            snapshot_store=snapshot_store,
            queries=queries,
            adapter=FakeAdapter(),
        )


def test_runner_rejects_manifest_or_test_split_mismatch_before_execution(tmp_path) -> None:
    dataset, split, manifest, queries, snapshot_store = _fixtures(tmp_path)
    bad_manifest = manifest.model_copy(update={"snapshot_id": "other-snapshot"})
    with pytest.raises(ValueError, match="snapshot identity"):
        BenchmarkRunner().run(
            dataset=dataset,
            split=split,
            manifest=bad_manifest,
            snapshot_store=snapshot_store,
            queries=queries,
            adapter=FakeAdapter(),
        )
    with pytest.raises(ValueError, match="match the test split"):
        BenchmarkRunner().run(
            dataset=dataset,
            split=split,
            manifest=manifest,
            snapshot_store=snapshot_store,
            queries=queries[:1],
            adapter=FakeAdapter(),
        )


def test_runner_rejects_adapter_identity_mismatch(tmp_path) -> None:
    dataset, split, manifest, queries, snapshot_store = _fixtures(tmp_path)
    with pytest.raises(ValueError, match="engine identity"):
        BenchmarkRunner().run(
            dataset=dataset,
            split=split,
            manifest=manifest,
            snapshot_store=snapshot_store,
            queries=queries,
            adapter=FakeAdapter(engine_version="2.0"),
        )


def test_query_requires_non_empty_relevant_ground_truth() -> None:
    with pytest.raises(ValidationError, match="at least one relevant"):
        BenchmarkQuery(
            query_id="q",
            query_text="synthetic",
            relevance_by_candidate={"m1": 0},
        )



def test_runner_marks_all_duplicate_candidate_queries_as_failed(tmp_path) -> None:
    dataset, split, manifest, queries, snapshot_store = _fixtures(tmp_path)

    @dataclass
    class DuplicateAdapter:
        engine_id: str = "fake-retriever"
        engine_version: str = "1.0"

        def retrieve(self, query_text, *, snapshot_id, scope, top_k, seed):
            return (
                CandidateScore(candidate_id="duplicate", score=0.9),
                CandidateScore(candidate_id="duplicate", score=0.8),
            )

    result = BenchmarkRunner().run(
        dataset=dataset,
        split=split,
        manifest=manifest,
        snapshot_store=snapshot_store,
        queries=queries,
        adapter=DuplicateAdapter(),
    )
    assert result.status == BenchmarkRunStatus.FAILED
    assert result.completed_query_count == 0
    assert result.failed_query_count == 2
    assert len(result.warnings) == 2


def test_runner_rejects_split_digest_and_sample_count_tampering(tmp_path) -> None:
    dataset, split, manifest, queries, snapshot_store = _fixtures(tmp_path)
    bad_digest_dataset = dataset.model_copy(update={"split_manifest_digest": _digest("e")})
    with pytest.raises(ValueError, match="split manifest digest"):
        BenchmarkRunner().run(
            dataset=bad_digest_dataset,
            split=split,
            manifest=manifest,
            snapshot_store=snapshot_store,
            queries=queries,
            adapter=FakeAdapter(),
        )

    bad_count_dataset = dataset.model_copy(update={"sample_count": 99})
    with pytest.raises(ValueError, match="sample_count"):
        BenchmarkRunner().run(
            dataset=bad_count_dataset,
            split=split,
            manifest=manifest,
            snapshot_store=snapshot_store,
            queries=queries,
            adapter=FakeAdapter(),
        )


def test_runner_rejects_snapshot_digest_mismatch_and_missing_snapshot(tmp_path) -> None:
    dataset, split, manifest, queries, snapshot_store = _fixtures(tmp_path)
    wrong_digest = _digest("e")
    bad_dataset = dataset.model_copy(update={"snapshot_digest": wrong_digest})
    bad_manifest = manifest.model_copy(update={"snapshot_digest": wrong_digest})
    with pytest.raises(ValueError, match="loaded snapshot digest"):
        BenchmarkRunner().run(
            dataset=bad_dataset,
            split=split,
            manifest=bad_manifest,
            snapshot_store=snapshot_store,
            queries=queries,
            adapter=FakeAdapter(),
        )

    with pytest.raises(FileNotFoundError, match="graph snapshot not found"):
        BenchmarkRunner().run(
            dataset=dataset,
            split=split,
            manifest=manifest,
            snapshot_store=GraphSnapshotStore(tmp_path / "empty-snapshot-store"),
            queries=queries,
            adapter=FakeAdapter(),
        )
