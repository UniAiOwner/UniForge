# UPIS Phase 1 Readiness & Decision Gate Report

**Date:** 2026-12-08  
**Evidence Basis:** Appendix B Read-Only Forensic Audit (`packages/*`, `src/uniforge/`)  

---

## 1. Phase 1 Gate Status

| Gate Criterion | Current Status | Evidence / Blocker |
| :--- | :--- | :--- |
| **UM-PIE vs UPIS ownership finalized** | **READY FOR LOCK** | `UPIS-ADR-013` ([UM_PIE_UPIS_ARCHITECTURE_DECISION.md](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/PLANNING/upis/UM_PIE_UPIS_ARCHITECTURE_DECISION.md)): Evolve `UM-PIE` as deterministic core; thin UPIS coordination/registry layer; zero duplicate engines. |
| **Database ownership finalized** | **READY FOR LOCK** | Per-project `.uniforge/projects/<id>/intelligence.db` via `UniMemoryEngine(db_path=...)` + `.uniforge/registry/` global index; `.unigov/state.db` remains UniGov's sole authority. |
| **Project isolation strategy verified** | **GAP IDENTIFIED** | Shared `~/.unicortex/brain_memory.db` leaks via `semantic_triplets`, `entity_aliases`, `cognitive_beacons`, and `memory_fts` `project='GLOBAL'`. **Resolution:** Physical per-project SQLite DBs. |
| **Existing UniForge API compatibility documented** | **COMPLETE** | Documented in [UPIS_APPENDIX_B_COMPATIBILITY_AUDIT.md](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/PLANNING/upis/UPIS_APPENDIX_B_COMPATIBILITY_AUDIT.md) & [UNIFORGE_MODULE_INTEGRATION_MATRIX.md](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/PLANNING/upis/UNIFORGE_MODULE_INTEGRATION_MATRIX.md). |
| **Missing contracts clearly identified** | **COMPLETE** | Documented in [UPIS_API_AND_EVENT_CONTRACT_GAP_REPORT.md](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/PLANNING/upis/UPIS_API_AND_EVENT_CONTRACT_GAP_REPORT.md). |
| **Phase 1 minimum implementation scope frozen** | **PENDING APPROVAL** | Proposed minimal scope below awaits Founder Shoeb Ahmad's sign-off. |

---

## 2. Proposed Frozen Minimum Scope for Phase 1

**Objective:** Turn `UM-PIE` into a physically project-isolated, strictly immutable, rebuildable Project Knowledge Foundation — **without** touching `UniExec`, `UniWatch`, `UniBus`, `UniSkill`, or vector/LLM layers yet.

1. **Project Registry & Per-Project DB Bootstrap:**
   - Registry mapping `project_id -> project_root, intelligence.db` (`.uniforge/registry/project_registry.db`).
   - Instantiate `UM-PIE` / `UniMemoryEngine(db_path=.uniforge/projects/<project_id>/intelligence.db)` per project.
2. **UM-PIE Immutability & Bitemporal Hardening (Migration v7 in `unimemory`):**
   - Immutable `project_source_versions` (stop overwriting `project_sources` via `INSERT OR REPLACE`).
   - Append-only `project_knowledge` updates (close `tx_to`, `is_current=0`, insert new revision instead of in-place `UPDATE` in `reconciler.py:141-152`).
   - Expose `tx_from`/`tx_to` on `ProjectKnowledgeItem` and add `query_state_at(project_scope, valid_at, tx_at)`.
3. **FTS5 Rebuild & Bug Fix:**
   - Add `rebuild_fts_index()` from canonical tables and fix `WorkingMemoryManager.prune_expired()` (`working.py:205-213`).
4. **Isolation & Integrity Acceptance Tests:**
   - Prove 2 projects initialized in separate DBs have zero cross-project leakage across `project_knowledge`, `semantic_triplets`, `entity_aliases`, and `memory_fts`, plus idempotent re-ingestion, immutable version history, and crash rollback.

*(Deferred to Phase 2–6: Proposal staging `PENDING_APPROVAL -> APPROVED -> INTEGRATED`, UniBus `schema_version`/`idempotency_key`, UniWatch general file-change stream, UniVerify manifest export, UniExec revision context, and UniSkill `ProjectContext`.)*
