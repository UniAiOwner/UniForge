# UPIS Phase 2 Checkpoints

## Checkpoint 0 — Phase 2 Baseline & Git State
- Branch: `feature/univerify-2.0`; Phase 1 (`53 passed`) + UniGov (`244 passed`) preserved.

## Checkpoint 1 — Workstream 1: Deterministic Plan Understanding Engine
- Extended `authority.py` (`classify_source_category`) to cover all 15 UPIS document categories.
- Extended `extractor.py` (`extract_from_markdown`) for numbered requirements (`REQ-XXX`), Markdown table rows, `UNIGOV_INVARIANT_START/END` JSON blocks, 1-based line provenance (`line_start`, `line_end`, `relative_path`), and `_assess_ambiguity` (`certainty=UNRESOLVED`, `ambiguous=True`, `confidence=0.5`).

## Checkpoint 2 — Workstream 2: Project-Scoped Entity Resolution & Alias Candidates
- Added Migration v8 (`entity_resolution_candidates`) in `db.py`.
- Created `resolution.py` (`EntityResolver`) with exact, alias, normalized-unique, and fuzzy/ambiguous `PENDING` candidate staging (never auto-merges ambiguous entities) + reversible `accept_candidate`/`reject_candidate`.

## Checkpoint 3 — Workstream 3: Strictly Read-Only UniGov Plan Adapter
- Created `unigov_adapter.py` (`UniGovReadOnlyAdapter`, `_open_unigov_readonly` with `?mode=ro` and `PRAGMA query_only = ON`).
- Wired `resolve_project_entity`, `list_entity_candidates`, `accept_entity_candidate`, `reject_entity_candidate`, and `sync_unigov_plan` on `ProjectIntelligenceEngine` & `UniMemoryEngine`.

## Checkpoint 4 — Workstream 4: Golden Corpus & Verification
- Created `packages/unimemory/tests/corpus/` (5 Golden Corpus docs) and `test_upis_phase2_golden_corpus.py`.
- Fixed `numbered_req_re` `REQ-XXX:` prefix stripping in `extractor.py` and `reconcile_source_knowledge` call in `unigov_adapter.py`.
- Final verification: `ruff check` (`All checks passed!`), `unimemory` (`57 passed in 3.50s`), `unigov` (`244 passed in 36.36s`).
