# UPIS Phase 7 Performance & Scale Benchmark Report

**Protocol:** UADP v1.0  
**Benchmark Suite:** `packages/unimemory/tests/test_upis_phase7_production_readiness.py::test_p7_scale_1k_10k_benchmarks`  
**Environment:** Isolated temporary SQLite WAL database (`UNICORTEX_BRAIN_MEMORY_DB=/tmp/uniforge_phase7_disposable.db`)

---

## 1. Empirical Phase 7 Scale Measurements

| Workload | Scale | Measured Runtime | Per-Op Latency / Throughput |
| :--- | :--- | :--- | :--- |
| Batched Knowledge + FTS5 + Triplets Seed | `1,000` nodes + `999` edges | **`25.90 ms`** | `~0.026 ms/node` |
| `recall_project_context` (7-layer retrieval) | `1,000`-node graph | **`20.68 ms`** | Sub-25ms query |
| `analyze_change_impact` (bounded graph walk) | `1,000`-node / `999`-edge graph (`depth=4`) | **`18.14 ms`** | Sub-20ms impact analysis |
| `process_event` (`HMAC-SHA256` verify + persist) | `1,000` distinct signed events | **`695.02 ms`** | `~0.695 ms/event` (`~1,439 events/sec`) |
| `process_event` (`Ed25519` verify + persist) | `100` distinct signed events | **`97.14 ms`** | `~0.971 ms/event` (`~1,029 events/sec`) |
| Idempotent `DUPLICATE` deduplication | `10,000` event lookups | **`328.49 ms`** | `~0.033 ms/check` (`~30,442 checks/sec`) |
| `backup_database` (online SQLite backup + `quick_check`) | `2,031,616 bytes` (`1k` nodes + `1.1k` events) | **`43.17 ms`** | `~47 MB/sec` |
| `restore_database` (staged atomic restore + `quick_check`) | `2,031,616 bytes` | **`48.53 ms`** | `~42 MB/sec` |

## 2. Assessment
- All read/write, cryptographic verification, duplicate filtering, and backup/restore operations operate well below production latency budgets on single-host SQLite WAL storage without memory bloat or lock contention.
