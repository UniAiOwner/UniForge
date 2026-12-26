# UPIS Phase 5 Readiness Specification

**Status:** **READY FOR FOUNDER APPROVAL** (Implementation NOT started per Mandate §E)  
**Prerequisite:** UPIS Phase 4 Complete (`64/64` `unimemory` tests, all sibling packages green, `~/.unicortex/brain_memory.db` SHA-256 unchanged, `ruff` clean)

---

## 1. Phase 5 Objective: Change Impact Intelligence & Architecture Simulation Foundation

Build deterministic change-impact analysis (`UPIS §14`) on top of Phase 1–4's isolated `UM-PIE` database, proposal comparator, and 7-layer `ProjectContextAssembler`:

1. **Deterministic Change Impact Engine (`impact.py`):**
   - Inputs: proposed plan/document/requirement, modified entity, or `proposal_id`.
   - Graph traversal over upstream/downstream dependencies, interfaces, `UNIGOV_INVARIANT` constraints, implementation files/symbols, and verification mappings.
   - Outputs structured `ChangeImpactReport` with direct vs indirect impact classification, 10 UPIS impact dimensions, missing relationship warnings, and `I0`–`I5` severity levels (never reporting unknown impact as zero impact).
2. **Hypothetical Architecture Simulation (Dry-Run Non-Mutating):**
   - Simulate proposed new modules/dependencies against existing module boundaries, invariants, and cycles without mutating `project_knowledge`, `semantic_triplets`, or source code.
3. **Requirement-to-Code-to-Test Traceability Gaps:**
   - Surface approved requirements lacking implementation mappings or passing verification evidence.

## 2. Explicit Scope Boundaries for Phase 5
- No source code or `.unigov/state.db` mutations during impact analysis/simulation.
- Phase 6 live adapters (`UniBus`, `UniWatch`, `UniVerify`, `UniExec`, `UniSkill`) remain deferred.
- Vector search / LLM extensions remain deferred (`UPIS-ADR-012`).
