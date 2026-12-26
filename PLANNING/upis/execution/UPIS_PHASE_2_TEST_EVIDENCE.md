# UPIS Phase 2 Test Evidence

| Verification Gate | Command / Test | Exit Code | Result |
| :--- | :--- | :---: | :--- |
| **Lint & Static Check** | `ruff check packages/unimemory` | `0` | `All checks passed!` |
| **UniMemory + UPIS Phase 1 & 2** | `pytest packages/unimemory/tests -v --tb=short` | `0` | **`57 passed in 3.50s`** (`0` failed, `0` skipped) |
| **15 Document Categories** | `test_p2_document_classification_15_categories` | `0` | **PASSED** |
| **Golden Corpus Repeatability, Provenance & Ambiguity** | `test_p2_golden_corpus_extraction_provenance_ambiguity_and_repeatability` | `0` | **PASSED** (2 isolated DBs identical; `FastSync` flagged `ambiguous=True`, `certainty=UNRESOLVED`, `confidence=0.5`, `line_start >= 1`; `03_conflicting_plan.md` triggered `AUTHORITY_VIOLATION`) |
| **Entity Resolution & No Silent Auto-Merge** | `test_p2_entity_resolution_candidates_no_silent_automerge` | `0` | **PASSED** (EXACT, NORMALIZED_UNIQUE, fuzzy `PENDING` candidate, `ACCEPTED`->`ALIAS`, `REJECTED` reversible) |
| **UniGov Read-Only Boundary & Unchanged Hash** | `test_p2_unigov_readonly_adapter_preserves_state_db_hash` | `0` | **PASSED** (`DELETE FROM tasks` raised `OperationalError`; `before_sha256 == after_sha256`; UniGov `COMPLETED` task kept `verification_status=NOT_VERIFIED`) |
| **UniGov Regression Suite** | `pytest packages/unigov/tests -q --tb=short` | `0` | **`244 passed in 36.36s`** (`0` failed, `0` skipped) |
