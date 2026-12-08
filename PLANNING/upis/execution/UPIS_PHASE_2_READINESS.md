# UPIS Phase 2 Readiness Specification

**Status:** **READY FOR FOUNDER APPROVAL** (Implementation NOT started per UADP v1.0 §11)  
**Prerequisite:** UPIS Phase 1 Complete (`53/53` `unimemory` tests, `244/244` `unigov` tests, `ruff` clean)

---

## 1. Phase 2 Objective: Plan Understanding Engine & Entity Resolution

Build deterministic plan understanding, entity resolution/alias handling, and read-only UniGov plan ingestion on top of Phase 1's isolated `UM-PIE` foundation:

1. **Deterministic Document Classification & Requirement Extraction:**
   - Extend `extractor.py` to classify all 15 UPIS document categories, extract numbered requirements, tables, invariant blocks (`UNIGOV_INVARIANT_START`), and explicit `supersedes`/`depends_on` references with exact section/line provenance.
2. **Project-Scoped Entity Resolution & Alias Candidates:**
   - Wire `SemanticGraphManager.resolve_entities` and reversible `entity_resolution_candidates` into `UM-PIE` (inside each project's isolated `intelligence.db`) without auto-merging ambiguous entities.
3. **Read-Only UniGov Plan Adapter (`unimemory` / `upis` adapter):**
   - Read `.unigov/state.db` (`project_vision`, `tasks`, `task_dependencies`, `invariants`) in explicit `READ_ONLY` mode to map UniGov tasks/invariants into `project_knowledge` without mutating `.unigov/state.db`.
4. **Golden Corpus Regression Suite:**
   - Version-controlled test corpus covering master plans, revised plans, conflicting plans, superseding ADRs, and ambiguous requirements.

## 2. Explicit Scope Boundaries for Phase 2
- Do **not** implement `knowledge_proposals` auto-staging/approval (Phase 3) or `UniBus`/`UniWatch` live daemons (Phase 6).
- Continue preserving `.unigov/state.db` read-only ownership boundary.
