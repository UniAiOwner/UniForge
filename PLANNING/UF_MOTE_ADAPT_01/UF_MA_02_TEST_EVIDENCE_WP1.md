# `UF-MA-02` — WP-1 Test Evidence Report

- **Command:** `/home/uniai/.local/venv314/bin/pytest tests/test_uf_ma_02_wp1_proposals.py packages/uniskill/tests/contracts/ -v`
- **Exit Code:** `0`
- **Counts:** **`33 passed, 0 failed, 0 skipped`** in `1.46s`

## All 15 Mandatory WP-1 Acceptance Tests (`PASSED`)
1. `test_01_valid_proposal_creation` — `PASSED`
2. `test_02_empty_candidate_rejection` — `PASSED`
3. `test_03_secret_bearing_candidate_rejection` — `PASSED`
4. `test_04_malformed_structured_content_rejection` — `PASSED`
5. `test_05_untrusted_provenance_rejection` — `PASSED`
6. `test_06_executable_instruction_screening` — `PASSED` (`SECURITY_SENSITIVE`, `HIGH`)
7. `test_07_deterministic_duplicate_detection` — `PASSED` (`DUPLICATE` + `duplicate_of_proposal_id`)
8. `test_08_conflicting_proposal_classification` — `PASSED` (`CONFLICTING` + `conflict_with_proposal_id`)
9. `test_09_proposal_persistence_after_process_restart` — `PASSED`
10. `test_10_sqlite_concurrent_proposal_creation` — `PASSED` (12 concurrent threads under `WAL` + `BEGIN IMMEDIATE`)
11. `test_11_schema_migration_compatibility` — `PASSED` (preserves existing `tasks` rows in legacy DB)
12. `test_12_append_only_verification_evidence_binding` — `PASSED` (rejects mismatched digest; appends `vb-1`, `vb-2` without overwriting)
13. `test_13_no_automatic_promotion_from_proposal_creation` — `PASSED`
14. `test_14_unimemory_observation_does_not_authorize_promotion` — `PASSED`
15. `test_15_human_approval_claims_cannot_transition_to_approved` — `PASSED`

Plus all `18` existing `packages/uniskill/tests/contracts/` tests `PASSED`.
