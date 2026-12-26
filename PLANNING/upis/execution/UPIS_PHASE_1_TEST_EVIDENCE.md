# UPIS Phase 1 Test Evidence

| Criterion | Description | Test / Command | Result |
| :--- | :--- | :--- | :--- |
| **1** | Two projects initialize separate `intelligence.db` | `test_p1_01_to_03_project_isolation_and_zero_cross_leakage` | **PASSED** |
| **2** | Project A cannot retrieve Project B's knowledge | `test_p1_01_to_03_project_isolation_and_zero_cross_leakage` | **PASSED** |
| **3** | Zero leakage via triplets, aliases, beacons, working, FTS | `test_p1_01_to_03_project_isolation_and_zero_cross_leakage` | **PASSED** |
| **4** | Re-ingesting unchanged document is idempotent | `test_p1_04_and_05_idempotent_sync_and_immutable_document_versions` | **PASSED** |
| **5** | Changed documents preserve immutable version chain | `test_p1_04_and_05_idempotent_sync_and_immutable_document_versions` | **PASSED** |
| **6** | Updates close prior `tx_to` & create new revision | `test_p1_06_and_07_append_only_bitemporal_and_point_in_time_queries` | **PASSED** |
| **7** | Point-in-time `query_state_at` reconstructs history | `test_p1_06_and_07_append_only_bitemporal_and_point_in_time_queries` | **PASSED** |
| **8** | FTS5 indexes rebuild deterministically from canonical tables | `test_p1_08_and_09_fts_rebuild_and_working_memory_prune_cleanup` | **PASSED** |
| **9** | Working-memory pruning cleans `memory_fts` entries | `test_p1_08_and_09_fts_rebuild_and_working_memory_prune_cleanup` | **PASSED** |
| **10** | Failed ingestion rolls back without corrupting valid state | `test_p1_10_failed_ingestion_preserves_last_valid_state` | **PASSED** |
| **11** | Existing UniMemory regression tests pass | `pytest packages/unimemory/tests -v --tb=short` (48 existing + 5 new) | **53 PASSED** |
| **12** | Existing UniGov task & invariant ownership unaffected | `pytest packages/unigov/tests -q --tb=short` | **244 PASSED** |
| **Lint** | Zero lint errors in `packages/unimemory` | `ruff check packages/unimemory` | **All checks passed!** |
