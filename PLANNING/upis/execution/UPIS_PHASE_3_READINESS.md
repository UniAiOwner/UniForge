# UPIS Phase 3 Readiness Specification

**Status:** **READY FOR FOUNDER APPROVAL** (Implementation NOT started per UADP v1.0 §10)  
**Prerequisite:** UPIS Phase 2 Complete (`57/57` `unimemory` tests, `244/244` `unigov` tests, `ruff` clean)

---

## 1. Phase 3 Objective: Knowledge Evolution Engine & Proposal Staging

Build controlled, proposal-gated knowledge evolution on top of Phase 1–2's isolated, deterministic `UM-PIE` foundation:

1. **Knowledge Proposal Staging (`knowledge_proposals` & `proposal_operations`):**
   - Lifecycle: `DETECTED -> ANALYZED -> VALIDATED -> PENDING_APPROVAL -> (REJECTED | DEFERRED | APPROVED) -> INTEGRATED -> INDEXED`.
   - High-impact or conflicting plan updates generate reviewable proposals instead of silently auto-committing.
2. **Plan-vs-Plan Comparison & Supersession Engine:**
   - Compare incoming document versions against active `project_knowledge` to classify additions, extensions, replacements, supersessions, and conflicts (`AUTHORITY_VIOLATION`, `CONTRADICTORY_REQUIREMENT`, `REINTRODUCED_SUPERSEDED`).
   - Unresolved relationships remain explicitly `UNRESOLVED`.
3. **Atomic Proposal Integration & Rejection Guarantees:**
   - Rejected/deferred proposals never alter `is_current = 1` project truth.
   - Approved proposals integrate atomically inside `db_transaction`, with full rollback on failure and auditable `approval_records`.

## 2. Explicit Scope Boundaries for Phase 3
- Do **not** implement Phase 5 architecture simulation or Phase 6 `UniBus`/`UniWatch` daemons.
- Continue strict per-project DB isolation and read-only `.unigov/state.db` boundary.
