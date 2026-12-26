# P4.1–P4.2 Model Due Diligence & Benchmark Rejection Criteria

**Status:** P4 Benchmark Specification (Offline, Zero Mandatory ML Dependencies)

---

## 1. Candidate Model Due Diligence: PyKEEN vs NeoGFM

| Dimension | **PyKEEN** (TransE / ComplEx / RotatE) | **NeoGFM** (Graph Foundation Model) | **Deterministic Baselines** (CN, AA, RA, PPR, Logistic) |
| :--- | :--- | :--- | :--- |
| **License** | MIT | Research / Apache-2.0 (verify per-checkpoint weights) | Proprietary / Sovereign UniAi (in-repo) |
| **Core Dependencies** | `pykeen`, `torch`, `optuna`, `numpy` | `torch`, `torch_geometric` / custom transformers | **None** (100% pure Python stdlib + Pydantic) |
| **Python 3.13 / 3.14 Compatibility** | Often lags CPython 3.14 (`torch` wheel availability / ABI) | Heavy C++/CUDA wheel lag on 3.14 | **100% native** (Python 3.11–3.14) |
| **Containment Boundary** | Must run in `python -I` isolated worker (`IsolatedWorkerManager`) with `RLIMIT_AS` & `timeout_ms` | Must run in `python -I` isolated worker with strict memory/timeout budget | Runs in-process or isolated worker; zero native extensions |
| **Fallback Behavior** | `ENGINE_UNAVAILABLE` if `pykeen`/`torch` absent; automatic fallback to `DeterministicGraphEngine` | `ENGINE_UNAVAILABLE` if `neogfm`/`torch` absent; automatic fallback to `DeterministicGraphEngine` | Always available (`100%` uptime) |

---

## 2. Security, Anti-Leakage & Rejection Criteria

A candidate ML model (`PyKEEN`, `NeoGFM`, or any future T1–T2 model) is **REJECTED** by default unless it passes **ALL** of the following gates:

1. **Zero Mandatory Dependency Invariant**: Core `unimemory` must import and pass all tests without `torch`, `pykeen`, or `neogfm` installed. Missing runtimes must report honest `ENGINE_UNAVAILABLE` (`available=False`), never simulated/mocked ML metrics.
2. **Strict Anti-Leakage Holdout**:
   - **Temporal holdout**: No validation/test edge has `timestamp <= train_cutoff`; no test edge has `timestamp <= val_cutoff`.
   - **Entity holdout**: Held-out entities are excluded from training-edge supervision.
   - **Zero cross-project leakage**: All projections remain bound to a single `ProjectionScope`.
3. **Multi-Seed Empirical Superiority Gate**:
   - Evaluated across repeated seeds (`seeds=(11, 22, 33)`) against **all 5 deterministic baselines** (`CommonNeighbors`, `AdamicAdar`, `ResourceAllocation`, `PPR`, `GraphFeatureLogisticBaseline`) on the exact same `GraphProjection` and candidate pool.
   - **ADOPT** only if mean `MRR` and `Hits@10` beat the best deterministic baseline with acceptable `P95` latency and `peak_ram_mb` within `ExecutionPolicy` bounds.
   - **REJECT** if runtime is unavailable (`ENGINE_UNAVAILABLE`), fails determinism/provenance checks, or fails to beat the best deterministic baseline.
