# Architecture Decision: UM-PIE vs UPIS Responsibility & Evolution Path

**Decision ID:** `UPIS-ADR-013` (Proposed for Lock)  
**Status:** Proposed — Pending Founder Gate Approval  
**Date:** 2026-12-08  
**Evidence Basis:** [UPIS_APPENDIX_B_COMPATIBILITY_AUDIT.md](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/PLANNING/upis/UPIS_APPENDIX_B_COMPATIBILITY_AUDIT.md)

---

## 1. Context & Problem Statement

UPIS (`UPIS_MASTER_ARCHITECTURE_V1.md`) proposes a project-isolated intelligence system (`packages/upis/` in §27). Meanwhile, `packages/unimemory/src/unimemory/project_intelligence/` (`UM-PIE`) already exists and implements deterministic extraction, 4-dimension truth separation, conflict detection, FTS5 indexing, and crash-safe `project_processing_runs`.

Creating a second standalone extraction/truth/FTS5 engine in `packages/upis/` would violate the **Zero-Dead-Code / Single Superior Source-of-Truth (Anti-Khichdi)** rule and UPIS **Principle 9 (No Ownership Duplication)**.

---

## 2. Decision: Evolve `UM-PIE` as UPIS's Deterministic Core Engine

1. **No Duplicate Knowledge Engine:** Do **not** rewrite `UM-PIE`'s extractor, authority model, reconciler, or FTS5 indexing inside a competing `packages/upis/` engine.
2. **Three-Layer Responsibility Split:**
   - **UniMemory Substrate (`packages/unimemory/` core):** General-purpose cognitive memory tiers (Working, Episodic, Semantic, Codebase VFS, Procedural, Beacon) and SQLite/FTS5 primitives.
   - **UM-PIE (`packages/unimemory/.../project_intelligence/` -> Project Intelligence Core):** The single authoritative deterministic project intelligence engine (document ingestion, entity/claim extraction, truth & evidence model, bitemporal history, conflict detection, proposal lifecycle, impact traversal), **evolved to use per-project isolated SQLite DBs** via `UniMemoryEngine(db_path=...)`.
   - **UPIS Coordination & Global Layer (Thin Orchestration + Adapters):** Project Registry, Global Intelligence Layer (`.uniforge/registry/global_intelligence.db`), cross-project dependency governance, and typed adapters to `UniGov`, `UniVerify`, `UniExec`, `UniWatch`, `UniBus`, and `UniSkill`.
3. **Package Placement Decision:**
   - **Phase 1 Recommendation:** Defer creating a heavy `packages/upis/` until adapters require isolation, OR keep `packages/upis/` strictly as a thin coordination/registry/adapter package that delegates all project-local storage, extraction, bitemporal truth, and retrieval to `UM-PIE` (`unimemory.project_intelligence`) instantiated against `.uniforge/projects/<project_id>/intelligence.db`.
   - **Prohibited:** Duplicating `project_sources`, `project_knowledge`, `project_conflicts`, FTS5 tables, or Markdown/AST extractors in two packages.

---

## 3. Required `UM-PIE` Evolutions (Instead of Rewrite)

To satisfy UPIS v1.0 requirements inside `UM-PIE` without rewriting from scratch:
1. **Per-Project DB Isolation:** Bind `UniMemoryEngine(db_path=project_db_path)` per project so `semantic_triplets`, `entity_aliases`, `cognitive_beacons`, and `memory_fts` are physically isolated per project.
2. **Immutable Document Versions:** Replace `INSERT OR REPLACE INTO project_sources` (`project_intelligence/engine.py:155-168`) with append-only `project_source_versions` (or versioned rows keyed by `content_hash`).
3. **Strict Append-Only Bitemporal Updates:** Replace in-place `UPDATE project_knowledge SET implementation_status = ...` (`reconciler.py:141-152`) with close-out (`tx_to`, `is_current = 0`) + new revision insert, and add `query_state_at(project_scope, valid_at, tx_at)`.
4. **Proposal Staging Lifecycle:** Add `knowledge_proposals` (`PENDING_APPROVAL -> APPROVED -> INTEGRATED`) ahead of `reconciler.py` auto-commit for material/conflicting changes.
5. **FTS5 Rebuild Utility:** Add deterministic `rebuild_fts_index()` from canonical tables (and fix `WorkingMemoryManager.prune_expired()` FTS key bug at `working.py:205-213`).

---

## 4. Consequences

- **Positive:** Preserves all `48` passing `unimemory` tests, avoids dual-DB sync bugs, and reaches UPIS Phase 1 in a fraction of the code.
- **Negative / Trade-off:** `unimemory` remains a core dependency of UPIS coordination; substrate bugs (like `semantic_triplets` lacking `project_scope`) must be mitigated via physical per-project DB isolation rather than relying on `project_scope` SQL filters alone.
