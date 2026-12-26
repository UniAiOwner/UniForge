# UPIS Database Ownership & Isolation Report

**Date:** 2026-12-08  
**Evidence Basis:** Read-only inspection of `packages/*` and `src/uniforge/`  

---

## 1. Current Database Inventory in UniForge

| Database / Store | Owner Module | Location | Scope |
| :--- | :--- | :--- | :--- |
| `brain_memory.db` | `unimemory` | `~/.unicortex/brain_memory.db` (`config.py:11-14`) | Global (with partial `project_scope`/`project` columns) |
| `state.db` | `unigov` | `<project>/.unigov/state.db` (`db.py:61-95`) | Per-project governance, tasks, verification_runs, invariants |
| `ast_cache.db` | `unigov` | `<project>/.unigov/ast_cache.db` (`ast_graph.py:359-381`) | Per-project AST cache |
| `events.db` | `unigov` | `<project>/.unigov/error_logs/events.db` (`error_telemetry.py:80-112`) | Per-project error telemetry |
| `registry.json` | `unigov` | `~/.unigov/registry.json` (`db.py:13-14`) | Global project path registry |
| `ecosystem.db` | `unigov` | `~/.antigravity/ecosystem.db` (`ecosystem.py:9-39`) | Global published contracts & subscriptions |
| `unibus.db` | `unibus` | `~/.unicortex/unibus.db` (`config.py:17-18`) | Global event queue & `work_leases` |
| `audit.db` & `revocations.db` | `uniexec` | `~/.unicortex/uniexec/` (`runtime.py:139-160`) | Global execution audit hash-chain & grant revocations |
| *(None)* | `univerify`, `uniwatch` | N/A | Stateless / in-memory |

---

## 2. Why `~/.unicortex/brain_memory.db` Cannot Be Reused As-Is for Multi-Project UPIS

1. **`semantic_triplets` & `entity_aliases` Have No `project_scope` Column (`db.py:189-198, 264-281`):** `KnowledgeReconciler` writes all extracted relationships to `SemanticGraphManager.add_fact()` (`reconciler.py:319-327`), which indexes them into `memory_fts` with hardcoded `project='GLOBAL'` (`semantic.py:194`).
2. **Retrieval Queries Leak `'GLOBAL'` Across Projects (`retriever.py:156-158, 241-259`):** `UnifiedRetriever.recall()` filters `AND (project = ? OR project = 'GLOBAL')`, and HippoRAG PageRank / neighborhood traversal (`semantic.py:300-415`) has zero `project_scope` filter. Project A's relations leak directly into Project B.
3. **`cognitive_beacons` Is Globally Singleton (`db.py:215-243`):** Only one `ACTIVE` beacon can exist per DB.
4. **In-Place Mutations Overwrite History:** `project_sources` uses `INSERT OR REPLACE` (`project_intelligence/engine.py:155-168`) and `reconciler.py:141-152` mutates `project_knowledge` status columns in-place.

---

## 3. Recommended Database Ownership & Isolation Model

1. **Per-Project UPIS / UM-PIE Database (`.uniforge/projects/<project_id>/intelligence.db`):**
   - Instantiated via `UniMemoryEngine(db_path=...)` (`engine.py:33-34`) — **physically isolates** all 6 UniMemory tiers + `project_sources` + `project_knowledge` + `project_conflicts` + `memory_fts` + `semantic_triplets` per project with zero cross-project leakage.
   - Owned exclusively by `UM-PIE` / `UPIS` (never queried directly by another project's DB).
2. **Global Intelligence & Registry DB (`.uniforge/registry/global_intelligence.db` & `project_registry.db`):**
   - Stores only project identity, paths, explicit cross-project dependency declarations, and promoted global patterns (never duplicates per-project graphs).
   - `~/.unicortex/brain_memory.db` remains UniMemory's global/cross-session substrate.
3. **UniGov `.unigov/state.db` Remains Separate & Authoritative:**
   - UniGov retains sole write ownership of `tasks`, `task_dependencies`, `mcp_human_approvals`, and `verification_runs`.
   - UPIS reads `.unigov/state.db` via a read-only/contract adapter and never mutates UniGov tables directly.
4. **Migration Standard:**
   - Adopt `unimemory`'s versioned `MIGRATIONS` runner (`db.py:164-472`) for all UPIS project DBs and the global registry (replacing ad-hoc `ALTER TABLE` checks used in `unibus`/`uniskill`/`uniforge`).
