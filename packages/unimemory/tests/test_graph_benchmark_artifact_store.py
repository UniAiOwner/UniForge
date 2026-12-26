from __future__ import annotations

import json

import pytest

from unimemory.graph_intelligence.benchmarks.artifact_store import BenchmarkArtifactStore
from unimemory.graph_intelligence.benchmarks.contracts import (
    BenchmarkQueryResult,
    BenchmarkResultRecord,
    BenchmarkRunStatus,
)


def _result() -> BenchmarkResultRecord:
    return BenchmarkResultRecord(
        run_manifest_digest="a" * 64,
        status=BenchmarkRunStatus.SUCCESS,
        total_query_count=1,
        completed_query_count=1,
        failed_query_count=0,
        skipped_query_count=0,
        metrics={"recall@5": 1.0, "mrr": 1.0},
        query_results=(
            BenchmarkQueryResult(
                query_id="q1",
                ranked_candidate_ids=("memory-1",),
                raw_scores=(0.95,),
                relevance_by_candidate={"memory-1": 3},
            ),
        ),
        latency_p50_ms=1.0,
        latency_p95_ms=1.0,
        latency_p99_ms=1.0,
        peak_memory_bytes=2048,
    )


def test_publish_is_atomic_idempotent_and_reloadable(tmp_path) -> None:
    store = BenchmarkArtifactStore(tmp_path / "results")
    result = _result()
    artifact_id = store.publish(result)
    assert store.publish(result) == artifact_id
    assert store.load(artifact_id) == result
    assert store.list_artifact_ids() == (artifact_id,)
    assert list((tmp_path / "results").glob("*.tmp")) == []


def test_load_detects_tampered_result_content(tmp_path) -> None:
    store = BenchmarkArtifactStore(tmp_path / "results")
    artifact_id = store.publish(_result())
    path = tmp_path / "results" / f"{artifact_id}.json"
    envelope = json.loads(path.read_text(encoding="utf-8"))
    envelope["result"]["metrics"]["mrr"] = 0.25
    path.write_text(json.dumps(envelope), encoding="utf-8")
    with pytest.raises(ValueError, match="content digest mismatch"):
        store.load(artifact_id)


def test_load_rejects_corrupt_envelope_and_invalid_ids(tmp_path) -> None:
    store = BenchmarkArtifactStore(tmp_path / "results")
    with pytest.raises(ValueError, match="64-character"):
        store.load("../outside")
    with pytest.raises(ValueError, match="invalid benchmark artifact envelope"):
        store._path_for("a" * 64).write_text("[]", encoding="utf-8")
        store.load("a" * 64)


def test_delete_is_digest_confined_and_idempotent(tmp_path) -> None:
    store = BenchmarkArtifactStore(tmp_path / "results")
    artifact_id = store.publish(_result())
    assert store.delete(artifact_id) is True
    assert store.delete(artifact_id) is False
    assert store.list_artifact_ids() == ()
    with pytest.raises(ValueError, match="64-character"):
        store.delete("../../anything")


def test_store_refuses_symlinked_artifact(tmp_path) -> None:
    store = BenchmarkArtifactStore(tmp_path / "results")
    artifact_id = store.publish(_result())
    target = tmp_path / "outside.json"
    target.write_text("{}", encoding="utf-8")
    path = tmp_path / "results" / f"{artifact_id}.json"
    path.unlink()
    path.symlink_to(target)
    with pytest.raises(PermissionError, match="symlinked"):
        store.load(artifact_id)
