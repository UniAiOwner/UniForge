"""Reproducible, read-only benchmark contracts for Uni-GIF."""

from unimemory.graph_intelligence.benchmarks.artifact_store import BenchmarkArtifactStore
from unimemory.graph_intelligence.benchmarks.runner import (
    BenchmarkAdapter,
    BenchmarkQuery,
    BenchmarkRunner,
    CandidateScore,
)
from unimemory.graph_intelligence.benchmarks.metrics import (
    auprc,
    hits_at_k,
    ndcg_at_k,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)
from unimemory.graph_intelligence.benchmarks.contracts import (
    BenchmarkDatasetManifest,
    BenchmarkQueryResult,
    BenchmarkResultRecord,
    BenchmarkRunManifest,
    BenchmarkRunStatus,
    BenchmarkSplitManifest,
    benchmark_digest,
)

__all__ = [
    "BenchmarkArtifactStore",
    "BenchmarkAdapter",
    "BenchmarkQuery",
    "BenchmarkRunner",
    "CandidateScore",
    "auprc",
    "hits_at_k",
    "ndcg_at_k",
    "precision_at_k",
    "recall_at_k",
    "reciprocal_rank",
    "BenchmarkDatasetManifest",
    "BenchmarkQueryResult",
    "BenchmarkResultRecord",
    "BenchmarkRunManifest",
    "BenchmarkRunStatus",
    "BenchmarkSplitManifest",
    "benchmark_digest",
]
