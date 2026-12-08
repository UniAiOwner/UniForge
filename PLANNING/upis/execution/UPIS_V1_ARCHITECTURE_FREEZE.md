# UPIS v1.0 Architecture & Ownership Freeze (Phase 10)

**Version:** `1.0.0`  
**Status:** **FROZEN** (`UPIS_V1_0_CERTIFIED_AND_FROZEN`)  
**Protocol:** UADP v1.0  
**Roadmap Status:** **FINAL ENDPOINT REACHED** (Maintenance, security patches & backward-compatible fixes only; no Phase 11+)

---

## 1. Frozen Module Ownership Boundaries

| Module | Authoritative Responsibility | Freeze Invariant |
| :--- | :--- | :--- |
| **UniGov** | Plans, WBS, task DAG, approvals, invariants (`.unigov/state.db`) | Accessed strictly read-only by UPIS (`UniGovReadOnlyAdapter`) |
| **UniMemory** | General memory substrate (`~/.unicortex/brain_memory.db`) + SQLite WAL/FTS5/migrations (`v1..v10`) | Isolated from per-project UPIS intelligence DBs |
| **UM-PIE** | Deterministic project intelligence core (`packages/unimemory/src/unimemory/project_intelligence/`) | Per-project isolated `intelligence.db` |
| **UPIS** | Coordination, `ProjectRegistry`, `GlobalIntelligenceLayer`, event security & adapters | Thin coordinator; zero duplicate engines |
| **UniVerify** | Verification & formal proof authority (`Gatekeeper`, `TestRunner`, `UVM-R2`) | One-way dependency `univerify -> uniexec` preserved |
| **UniExec** | Controlled Bubblewrap execution runtime (`packages/uniexec/`) | Zero concrete imports of `univerify` |
| **UniWatch** | Filesystem monitoring & invariant reflex scanning | Optional `on_file_audited` hook; never marks verified |
| **UniBus** | Inter-module WAL/UDS event transport | Single transport; UPIS never duplicates bus |
| **UniForge Composition** | Cross-module wiring (`src/uniforge/composition.py`) & auto-resume (`src/uniforge/resume.py`) | Strict acyclic DAG (`0 cycles` across 9 packages) |

## 2. Frozen Database & Schema Topology
- **Schema Version:** Migration `v10` (`upis_phase6_events`) in `packages/unimemory/src/unimemory/db.py`.
- **Storage Layout:**
  - `.uniforge/registry/project_registry.db`
  - `.uniforge/registry/global_intelligence.db` (sharing disabled by default)
  - `.uniforge/projects/<project_id>/intelligence.db`
  - `.uniforge/checkpoints/active_session.json`
- **Protected Databases:** `~/.unicortex/brain_memory.db` and `.unigov/state.db` remain strictly separate.
