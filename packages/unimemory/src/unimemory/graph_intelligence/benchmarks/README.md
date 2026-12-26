# `unimemory.graph_intelligence.benchmarks`

Deterministic, read-only retrieval and link-prediction benchmark harness for Uni-GIF synthetic and frozen snapshot fixtures.

## Files

- [`__init__.py`](__init__.py) — Exports contracts, metrics, runner, and artifact store.
- [`contracts.py`](contracts.py) — `BenchmarkDatasetManifest`, `BenchmarkSplitManifest`, `BenchmarkRunManifest`, `BenchmarkRunStatus`, `BenchmarkQueryResult`, `BenchmarkResultRecord`, `benchmark_digest`.
- [`metrics.py`](metrics.py) — Deterministic IR/ranking metrics: `hits_at_k`, `reciprocal_rank`, `ndcg_at_k`, `precision_at_k`, `recall_at_k`, `auprc`.
- [`runner.py`](runner.py) — `BenchmarkRunner`, `BenchmarkAdapter` protocol, `BenchmarkQuery`, `CandidateScore`. Accepts only frozen manifests and snapshot references—never authoritative database paths.
- [`artifact_store.py`](artifact_store.py) — `BenchmarkArtifactStore` for immutable benchmark run artifact persistence.
- [`p4_dataset.py`](p4_dataset.py), [`p4_baselines.py`](p4_baselines.py), [`p4_comparison.py`](p4_comparison.py) — P4 synthetic link-prediction dataset, deterministic baselines, and model comparison harness.
