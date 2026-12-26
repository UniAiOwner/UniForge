# UPIS Phase 4 Readiness Specification

**Status:** **READY FOR FOUNDER APPROVAL** (Implementation NOT started per Mandate §13)  
**Prerequisite:** UPIS Phase 3 Complete (`61/61` `unimemory` tests, `244/244` `unigov` tests, `ruff` clean)

---

## 1. Phase 4 Objective: Hybrid Retrieval & Structured Project Reasoning (`ProjectContext`)

Evolve retrieval over `UM-PIE`'s isolated project DBs from candidate lists into explainable, evidence-aware **`ProjectContext`** assembly:

1. **7-Layer Deterministic Project Context Assembler:**
   - Combine L1 Exact Identifiers, L2 FTS5 Lexical, L3 Project-Scoped Entities/Aliases, L4 Bounded Graph Traversal, L5 Bitemporal `as_of` History, L6 Implementation & Verification Truth State, and L7 Upstream/Downstream Dependency Paths.
2. **Structured `ProjectContext` Contract (`models.py` / `retriever.py`):**
   - Return `project_id`, `query`, `selected_entities`, `relevant_claims`, `relevant_documents`, `module_relationships`, `dependency_paths`, `historical_context`, `implementation_state`, `verification_state`, `conflicts`, `unresolved_items`, and exact `provenance`.
3. **Explainable Deterministic Ranking & Conflict Awareness:**
   - Surface conflicted or unverified items with explicit tags (`CONFLICTED` / `NOT_VERIFIED` / `PROPOSED`) — retrieval score is never conflated with project truth.
4. **Cross-Module Historical & "Why Did X Change?" Queries:**
   - Reconstruct decision/supersession chains (including Phase 3 `knowledge_proposals`, `approval_records`, and `project_source_versions`) deterministically offline without requiring vector search or external LLMs.

## 2. Explicit Scope Boundaries for Phase 4
- Do **not** implement Phase 5 change-impact simulation or Phase 6 live `UniBus`/`UniWatch` daemons.
- Vector retrieval remains strictly optional/deferred (`UPIS-ADR-012`).
