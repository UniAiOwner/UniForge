# UPIS Phase 4 Checkpoints

## Checkpoint 0 — Global DB Protection & Test Isolation
- Before SHA-256 of `~/.unicortex/brain_memory.db`: `d61a04016e8ba68fe44370e196edf70b376dafcd8d40b3868adabd5f516acc7a`.
- Updated `UniMemoryEngine.__init__` and `get_engine()` to dynamically respect `UNICORTEX_BRAIN_MEMORY_DB` and created `packages/unimemory/tests/conftest.py` (`autouse=True`).

## Checkpoint 1 — `ProjectContext` Models & 7-Layer `ProjectContextAssembler`
- Added `ProjectContextItem`, `DependencyPath`, and `ProjectContext` to `packages/unimemory/src/unimemory/models.py`.
- Created `packages/unimemory/src/unimemory/project_intelligence/context_retriever.py` implementing L1–L7 deterministic hybrid retrieval, versioned ranking (`upis-det-rank-v1.0`), `semantic_triplets` provenance scoping (eliminating `um_pie:<other>:` / `GLOBAL` leaks), bitemporal `as_of` recall, conflict/truth notices, and `explain_decision_history()`.

## Checkpoint 2 — Append-Only Supersession Preservation & Integration
- Updated `proposals.py` (`SUPERSEDE` op) to close prior revision (`superseded_by`, `is_current=0`, `valid_to`, `tx_to`) while preserving its historical `plan_status` (`APPROVED`), and insert a closed supersession revision (`plan_status='SUPERSEDED'`) so point-in-time historical recall returns accurate status.
- Wired `recall_project_context()` and `explain_project_decision()` into `ProjectIntelligenceEngine` and `UniMemoryEngine`.

## Checkpoint 3 — Verification & Global DB Check
- `ruff check packages/unimemory`: `All checks passed!`
- `pytest packages/unimemory/tests -v --tb=short`: `64 passed in 4.12s`
- Full monorepo regression run with disposable global DB: `unibus` 29, `uniskill` 53, `uniwatch` 27, `univerify` 92, `uniexec` 178 passed + 18 skipped, `unigov` 244, root `tests/` 44 passed + 2 pre-existing `uniexec <-> univerify` DAG cycle failures.
- After SHA-256 of `~/.unicortex/brain_memory.db`: `d61a04016e8ba68fe44370e196edf70b376dafcd8d40b3868adabd5f516acc7a` (**MATCHED 100%**).
