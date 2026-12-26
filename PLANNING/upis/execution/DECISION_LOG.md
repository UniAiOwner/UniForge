# UPIS Decision Log

| Date | ID | Decision | Status | Rationale |
| :--- | :--- | :--- | :--- | :--- |
| 2026-12-08 | `UPIS-ADR-001..012` | Hybrid model, deterministic-first, complete lifecycle, SQLite + FTS5 | Accepted Baseline | Locked by Founder in `UPIS_MASTER_ARCHITECTURE_V1.md` |
| 2026-12-08 | `UPIS-ADR-013` | Evolve `UM-PIE` (`packages/unimemory/.../project_intelligence/`) as deterministic core; thin UPIS registry/coordination; physical per-project SQLite DBs | Approved Baseline | Appendix B audit proved `~/.unicortex/brain_memory.db` leaks across projects via `semantic_triplets`/`entity_aliases`/`memory_fts` `GLOBAL`; `UniMemoryEngine(db_path=...)` already isolates all tiers per DB |
| 2026-12-08 | `P1-DEC-001` | Place `ProjectRegistry` in `unimemory.project_intelligence.registry` for Phase 1 | Selected (Smallest Safe) | Avoids creating a premature `packages/upis/` package during Phase 1 while keeping clean modular boundaries |
