# UF-MA-02 WP-3 P4–P8 — Source and Test Impact

**Directive:** `UF-MA-02-WP3-P4-P8-PREAUTH-01`

---

## 1. Expected Source Scope (Zero Production Changes Made in Pre-Auth)

- **Primary Scope:** Verification-heavy (`P4–P8` is `Batch 3`: Compatibility, Adversarial Tests, Static Audit, Regression & Certification).
- **Files Under Audit (Read-Only Unless Compatibility Defect Found in P4):**
  - `packages/uniskill/src/uniskill/`: `learner.py`, `cli.py`, `sync.py`, `forge.py`, `upgrader.py`, `elevate.py`, `learning_lifecycle.py`, `promotion_engine.py`, `ecosystem.py`, `evolution.py`, `contracts/lifecycle.py`.
  - `packages/unigov/src/unigov/`: `sentinel.py`, `cli.py`, `executor.py`, `reflexive_learner.py`, `governance_approvals.py`.
  - `src/uniforge/`: `skill_runtime.py`, `activator.py`, `cli.py`, `task_engine.py`, `workspace.py`.
- **Database / Schema Migrations:** **NONE** (zero schema changes authorized or needed for P4–P8).

## 2. Required Test & Audit Gates

1. **P4 Compatibility:** Cross-check `uniskill` CLI, `unigov` CLI, `uniforge` runtime (`tests/test_skill_runtime.py`), and all existing package callers.
2. **P5 Adversarial Tests:** New/extended `tests/test_uf_ma_02_wp3_p5_adversarial_closure.py` covering symlink escapes, concurrent sync/promotion races, forged governance IDs, and human-gate fail-closed behavior.
3. **P6 Static Audit:** Repository-wide `rg` / AST scan confirming zero unapproved direct `SKILL.md` / `LESSONS_LEARNED.md` writes and zero background auto-sync calls.
4. **P7 Full Regression:** Combined `pytest` run across `tests/test_uf_ma_*`, `packages/uniskill/tests/`, `packages/unigov/tests/`, `packages/univerify/tests/`, `packages/uniexec/tests/`, and `tests/test_skill_runtime.py`.

## 3. Rollback Requirements

- Pre-existing dirty files on `feat/uf-mote-adapt-01-phase1` must remain preserved.
- Any P4 compatibility fix must be scoped strictly to the failing caller and reversible via targeted file revert without `git reset --hard` or `git checkout master`.
