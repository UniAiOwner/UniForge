# UPIS Phase 1 Checkpoints & Execution Log

## Checkpoint 0 — Baseline Verified
- Branch: `feature/univerify-2.0`; `packages/unimemory/tests`: `48 passed in 2.14s`.

## Checkpoint 1 — Project Registry & Per-Project DB Bootstrap
- Created `packages/unimemory/src/unimemory/project_intelligence/registry.py` (`ProjectRegistry`, `validate_project_id`).
- Supports `.uniforge/registry/project_registry.db`, `.uniforge/registry/global_intelligence.db`, and isolated `.uniforge/projects/<project_id>/intelligence.db`.

## Checkpoint 2 — UM-PIE Immutability, Bitemporal `query_state_at`, & FTS Rebuild
- Added Migration v7 (`project_source_versions` + `idx_pk_bitemporal` + backfill) in `db.py`.
- Updated `project_intelligence/engine.py` for immutable `project_source_versions` tracking, `query_state_at(project_scope, valid_at, tx_at)`, and `get_document_versions()`.
- Updated `reconciler.py` for strict append-only bitemporal revisions (`is_current=0, tx_to=now` + new revision row).
- Exposed `tx_from`/`tx_to` on `ProjectKnowledgeItem` (`models.py`, `retriever.py`, `project_intelligence/engine.py`).
- Fixed `WorkingMemoryManager.prune_expired()` (`working.py`) FTS key bug and added `UniMemoryEngine.rebuild_fts_index()` (`engine.py`).

## Checkpoint 3 — Verification & Final Audit
- `ruff check packages/unimemory` → `All checks passed!`
- `pytest packages/unimemory/tests -v --tb=short` → `53 passed in 3.18s`
- `pytest packages/unigov/tests -q --tb=short` → `244 passed in 71.82s`
