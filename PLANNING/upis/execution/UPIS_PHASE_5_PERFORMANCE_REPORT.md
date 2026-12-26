# UPIS Phase 5 Performance Benchmark Report

**Date:** 2026-12-08  
**Engines Benchmarked:** `ChangeImpactEngine` (`upis-impact-v1.0`), `RequirementTraceabilityEngine` (`upis-trace-v1.0`)

---

## 1. Synthetic Graph Benchmarks (In-Memory / Temp SQLite, Single-Pass Empirical Timing)

| Scenario | Nodes | Edges | Req Count | Impact Time (ms) | Sim Time (ms) | Trace Time (ms) | Completeness / Severity | Sim Result |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | :--- | :--- |
| `small_20n_30e` | 20 | 30 | 5 | 0.77 ms | 0.61 ms | 0.75 ms | `INCOMPLETE` / `I5` (depth bound 4) | `COMPATIBLE` |
| `medium_120n_240e` | 120 | 240 | 30 | 1.83 ms | 3.46 ms | 6.38 ms | `INCOMPLETE` / `I5` (depth bound 4) | `COMPATIBLE` |
| `dense_200n_600e` | 200 | 600 | 50 | 3.26 ms | 8.37 ms | 7.82 ms | `INCOMPLETE` / `I5` (`max_depth=4` / `max_edges=350`) | `COMPATIBLE` |
| `cycle_heavy_50n` | 50 | 120 | 13 | 1.14 ms | 1.55 ms | 1.58 ms | `INCOMPLETE` / `I5` | `COMPATIBLE` |

## 2. Live Project DB Timing (`.uniforge/projects/uniforge_upis/intelligence.db` — 447 Knowledge Items)
- `analyze_change_impact("uniforge_upis", "entity", "UPIS")`: **`64.90 ms`**
- `simulate_architecture_change("uniforge_upis", ...)`: **`15.92 ms`**
- `analyze_requirement_traceability("uniforge_upis")`: **`34.51 ms`** (`9` requirements inspected, `0` mutations)

## 3. Bound & Scaling Guarantees Verified
- `max_depth=4`, `max_nodes=250`, `max_edges=500`, `max_paths=100` defaults prevent unbounded graph walks.
- Simulation DFS cycle scan caps path depth at `12` in-memory to guarantee predictable latency even on dense or cycle-heavy graphs.
- Sub-10ms synthetic latency and `< 65ms` full real UPIS corpus impact analysis confirm zero LLM / zero network / zero vector-index overhead.
