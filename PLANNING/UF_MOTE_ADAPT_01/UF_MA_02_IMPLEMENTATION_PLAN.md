# `UF-MA-02` — Implementation Plan (Staged Work Packages)

- **Workstream:** `UF-MA-02` (`P1` — Unified Learning Lifecycle)
- **Status:** Stage A & B Complete — **Awaiting Founder Authorization to Unlock Stage C+**

---

## Ordered Work Packages

### WP-1: Canonical Proposal, Classification & Safety Contract
- **Target:** `packages/uniskill/src/uniskill/learning_lifecycle.py` (or extension in `evolution.py`)
- **Scope:** `LearningProposal`, `LearningProposalStatus`, `LearningClassification`, `EpisodeObservationRef` (`UF-MA-03` boundary), deterministic safety/secret/noise filter, `content_hash` deduplication, conflict detection, persistent proposal ledger in `.unigov/state.db` (`skill_learning_proposals` table, additive).
- **Gate:** Unit tests for candidate extraction, classification, duplicate/conflict detection, and malicious/noisy input rejection.

### WP-2: `SkillEvolutionEngine` Promotion, TOCTOU & Transactional Rollback
- **Target:** `packages/uniskill/src/uniskill/evolution.py`
- **Scope:** Wire `verify_execution_artifacts()` + `recheck_artifact_bundle()` (`UF-MA-04`) and `LiveUniGovPort` (`UF-MA-01`) into `SkillEvolutionEngine.evaluate_and_promote()`. Implement staged candidate dir, version snapshot archival, atomic `os.replace()` promotion, and disk-backed `rollback()`.
- **Gate:** Integration & negative tests for TOCTOU invalidation, failed/missing verification, missing human approval, machine impersonation, partial-write recovery, and rollback.

### WP-3: Eliminate Direct-Write Bypasses (`learner.py`, `cli.py`, `executor.py`)
- **Target:** `packages/uniskill/src/uniskill/learner.py`, `packages/uniskill/src/uniskill/cli.py`, `packages/unigov/src/unigov/executor.py`, `packages/unigov/src/unigov/reflexive_learner.py` (candidate proposal adapter only)
- **Scope:** Refactor `distill_lesson_into_skill()` into governed proposal submission; update `uniskill learn` CLI messaging; route `verify_and_unlock` (`executor.py:1505`) through proposal submission; bridge `ReflexiveLearner` candidate rules to `LearningProposal` without modifying `UF-MA-03` persistence.
- **Gate:** End-to-end tests proving zero direct appends to `LESSONS_LEARNED.md` from `uniskill learn`, `verify_and_unlock`, `ReflexiveLearner`, or `UniMemory`.

### WP-4: Full Regression & `UF-MA-02` Certification
- **Target:** `tests/test_uf_ma_02_unified_learning.py` + existing `uniskill` / `unigov` / `univerify` suites
- **Scope:** Execute all 12 acceptance scenarios + full regression; produce `UF_MA_02_IMPLEMENTATION_REPORT.md`, `UF_MA_02_TEST_EVIDENCE_REPORT.md`, `UF_MA_02_SECURITY_REVIEW.md`, and `UF_MA_02_FINAL_CERTIFICATION.md`.
