# `UF-MA-02` — Implementation Plan V1.1 (Amended Work Packages & Gates)

- **Workstream:** `UF-MA-02` (`P1` — Unified Learning Lifecycle)
- **Amends:** `UF_MA_02_IMPLEMENTATION_PLAN.md` (V1.0 preserved untouched)
- **Status:** Design-Only V1.1 — **Implementation NOT Authorized Yet**

---

## Pre-WP-1 Prerequisite: `.unigov/state.db` Ownership & Transaction Contract
Before writing WP-1 code, `.unigov/state.db` extensions must satisfy:
- **Ownership:** `packages/unigov/src/unigov/db.py` / `governance_approvals.py` / `uniskill` additive tables (`skill_learning_proposals`, `skill_env_sync_status`, `skill_version_history`) use `CREATE TABLE IF NOT EXISTS` with `schema_version` tracking.
- **Concurrency:** SQLite `WAL` mode + `busy_timeout >= 5000ms` + `BEGIN IMMEDIATE` for proposal state transitions and version increments.
- **Migration Compatibility:** Strictly additive; zero destructive alterations to existing `tasks`, `audit_logs`, or `governance_human_approvals` tables.

---

## Amended Work Packages (`WP-1` .. `WP-4`)

### WP-1: Canonical Proposal Contract, Classification, Safety, Provenance & Persistent Ledger
- **Scope:**
  - `LearningProposal`, `LearningProposalStatus`, `LearningClassification`, `EpisodeObservationRef` (`UF-MA-03` boundary).
  - Multi-layer safety pipeline (secret detection, structured validation, provenance validation, executable-instruction screening, quarantine).
  - Persistent `.unigov/state.db` proposal ledger with immutable `(proposal_id, candidate_digest, verification_id, verification_bundle_digest, workspace_identity)` binding.
- **Exit Gate:** Deterministic unit & negative tests for proposal creation, classification, safety quarantine, duplicate/conflict handling, and SQLite concurrency/persistence.

### WP-2: Verified Promotion Engine, Authenticated Governance Boundary, Exact-Digest TOCTOU & Failure Recovery
- **Scope:**
  - Wire `verify_execution_artifacts()` + `recheck_artifact_bundle()` (`UF-MA-04`) and `LiveUniGovPort` (`UF-MA-01`) into `SkillEvolutionEngine`.
  - Enforce `AUTHORIZATION_PENDING` fail-closed boundary when authenticated human principal is unavailable.
  - Implement canonical-only atomic promotion (`os.replace()` + version snapshot) separate from tracked cross-environment sync (`skill_env_sync_status`), plus disk-backed `rollback()`.
- **Exit Gate:** Integration & failure-recovery tests covering exact-digest TOCTOU invalidation, crash/partial-write recovery, disk-full/I-O failure rollback, and partial cross-environment sync failure (`PROMOTED` + per-env `SYNC_FAILED`).

### WP-3: Complete Direct-Write & Sync Bypass Elimination (Including `sentinel.py`)
- **Scope:**
  - Cover every caller in `UF_MA_02_WRITE_PATH_INVENTORY.md`: `uniskill/learner.py`, `uniskill/cli.py`, `unigov/executor.py`, `unigov/reflexive_learner.py`, `unigov/sentinel.py:495`, `uniskill/forge.py`, `uniskill/upgrader.py`, `uniskill/elevate.py`, and `unigov/cli.py:725`.
  - Refactor `distill_lesson_into_skill()`, `uniskill learn`, and `verify_and_unlock` into governed proposal submission.
  - Gate `sentinel.py:495` so unpromoted/unverified edits cannot auto-sync across environments.
- **Exit Gate:** Repository-wide `rg` audit + runtime tests proving zero unauthorized direct-write or auto-sync bypass paths remain active.

### WP-4: End-to-End Acceptance, Adversarial Security Tests, Crash Recovery, Regression & Certification
- **Scope:**
  - Execute all 12 scenarios + crash/sync recovery + full `uniskill`, `unigov`, `univerify` regression suites.
  - Produce `UF_MA_02_IMPLEMENTATION_REPORT.md`, `UF_MA_02_TEST_EVIDENCE_REPORT.md`, `UF_MA_02_SECURITY_REVIEW.md`, and `UF_MA_02_FINAL_CERTIFICATION.md`.
- **Exit Gate:** All acceptance criteria independently evidenced; `UF-MA-03` remains `BLOCKED` until Founder unlocks it.
