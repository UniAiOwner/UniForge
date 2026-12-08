# UPIS Phase 4 Test Evidence

## 1. Phase 4 Core & Acceptance Tests
| Check / Test | Command | Result |
| :--- | :--- | :--- |
| **Lint & Static Check** | `ruff check packages/unimemory` | `All checks passed!` (exit `0`) |
| **UniMemory + UPIS Phase 1–4 Suite** | `pytest packages/unimemory/tests -v --tb=short` | **`64 passed in 4.12s`** (`0` failed, `0` skipped) |
| **Global DB Protection Test** | `test_p4_disposable_global_db_env_active` | **PASSED** (`UNICORTEX_BRAIN_MEMORY_DB` isolated to temp path) |
| **7-Layer Context, Bitemporal History & Truth Separation** | `test_p4_seven_layer_project_context_historical_and_conflict_awareness` | **PASSED** (L1–L7 paths, open conflicts, unresolved items, repeatability, `as_of_tx_at` historical reconstruction, `explain_project_decision` supersession + proposal approvals) |
| **Zero Leakage (`semantic_triplets` & `GLOBAL` FTS) & Bounds** | `test_p4_zero_cross_project_leakage_even_with_shared_triplets_and_bounds` | **PASSED** (Cross-project triplets & `GLOBAL` FTS denied; `max_graph_hops=2, max_graph_edges=4` enforced) |

## 2. Full Monorepo Regression Baseline Comparison (Global DB Isolated)
| Package / Gate | Result | Notes |
| :--- | :--- | :--- |
| `packages/unibus/tests` | **29 passed** (`4.18s`) | Zero regressions |
| `packages/uniskill/tests` | **53 passed** (`2.57s`) | Zero regressions |
| `packages/uniwatch/tests` | **27 passed** (`2.75s`) | Zero regressions |
| `packages/univerify/tests` | **92 passed** (`3.04s`) | Zero regressions |
| `packages/uniexec/tests` | **178 passed, 18 skipped** (`2.68s`) | Zero failures; 18 skips require `UNIEXEC_LIVE_CGROUP_PARENT` |
| `packages/unigov/tests` | **244 passed** (`36.18s`) | Zero regressions |
| Root `tests/` | **44 passed, 2 failed** (`13.77s`) | Pre-existing `Circular dependency detected: uniexec -> univerify -> uniexec` (Authorization §A baseline defect; zero new failures) |

## 3. Global `~/.unicortex/brain_memory.db` Integrity & SHA-256 Verification
- **Before SHA-256:** `d61a04016e8ba68fe44370e196edf70b376dafcd8d40b3868adabd5f516acc7a`
- **After SHA-256 (post `unimemory` + post full monorepo):** `d61a04016e8ba68fe44370e196edf70b376dafcd8d40b3868adabd5f516acc7a` (**100% Byte-for-Byte Identical**)
