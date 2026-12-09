# UPIS Phase 5 Baseline (Stage A)

- **Date:** 2026-12-08
- **Branch:** `feature/univerify-2.0`
- **Global DB `~/.unicortex/brain_memory.db` SHA-256:** `d61a04016e8ba68fe44370e196edf70b376dafcd8d40b3868adabd5f516acc7a` (`PRAGMA integrity_check == ok`, `1` source, `42` knowledge items)
- **UPIS Spec Reference:** `UPIS_MASTER_ARCHITECTURE_V1.md` line 266 names the 10 impact dimensions (`Functional`, `Architectural`, `Interface`, `Dependency`, `Data`, `Security`, `Execution`, `Verification`, `Migration`, `Operational`) and `I0`..`I5` severity levels without detailed sub-schemas; Phase 5 formalizes deterministic sub-rules while preserving all canonical names.

## Pre-Phase 5 Test Baseline
- `packages/unimemory/tests`: `64 passed in 4.12s`
- `packages/unigov/tests`: `244 passed in 36.18s`
- `packages/unibus/tests`: `29 passed in 4.18s`
- `packages/uniskill/tests`: `53 passed in 2.57s`
- `packages/uniwatch/tests`: `27 passed in 2.75s`
- `packages/univerify/tests`: `92 passed in 3.04s`
- `packages/uniexec/tests`: `178 passed, 18 skipped` (`2.68s`)
- Root `tests/`: `44 passed, 2 failed` (`13.77s`; pre-existing `uniexec -> univerify -> uniexec` DAG cycle)

## Existing Capability Reuse Inventory
| Capability | Existing Module | Phase 5 Action |
| :--- | :--- | :--- |
| Project Knowledge & Truth | `project_intelligence/engine.py`, `authority.py`, `db.py` | Reuse |
| Hybrid Retrieval & Scoping | `context_retriever.py` (`ProjectContextAssembler`) | Reuse `_project_scoped_triplets`, `_tokenize_query`, truth extraction |
| Entity Resolution | `resolution.py` (`EntityResolver`) | Reuse without auto-merge |
| Proposals & Supersession | `proposals.py`, `comparison.py` | Reuse read-only |
| UniGov Invariants & Tasks | `unigov_adapter.py` | Consume read-only via `UM-PIE` |
