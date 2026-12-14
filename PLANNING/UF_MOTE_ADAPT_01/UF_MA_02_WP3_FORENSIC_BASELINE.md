# `UF-MA-02` — WP-3 P0 Forensic Baseline

- **Campaign:** `UF-MOTE-ADAPT-01` | **Workstream:** `UF-MA-02` / `WP-3` (**P0 + P1 Only**)
- **Branch / HEAD:** `feat/uf-mote-adapt-01-phase1` @ `e28efcb`
- **Production Source Edits:** **0** (Design & Forensics Only)

## Existing WP-1 & WP-2 Contracts Inspected
1. **`packages/uniskill/src/uniskill/learning_lifecycle.py` (WP-1):** `LearningProposalLedger`, `LearningProposal`, `LearningProposalStatus`, `LearningClassification`, `EpisodeObservationRef`, `VerificationEvidenceBinding`, `screen_candidate_lesson()`.
2. **`packages/uniskill/src/uniskill/promotion_engine.py` (WP-2):** `DurablePromotionEngine`, `stage_candidate_artifact()`, `promote_proposal()`, `reconcile_incomplete_promotions()`, `rollback_version()`, `record_env_sync_status()`, `list_env_sync_status()`.
3. **`packages/uniskill/src/uniskill/evolution.py` (WP-2):** `SkillEvolutionEngine` (wired to `DurablePromotionEngine` when `db_path` and `canonical_root` are supplied).
4. **`packages/unigov/src/unigov/governance_approvals.py` (UF-MA-01 + WP-2):** `evaluate_governance_approval()`, `verify_governance_decision_in_db()`.
5. **`packages/univerify/src/univerify/artifact_verifier.py` (UF-MA-04):** `verify_execution_artifacts()`, `recheck_artifact_bundle()`.

## Key P0 Discoveries
- **100% of live learning & sync entry points still bypass WP-1/WP-2:**
  - `uniskill/learner.py:43-103` (`distill_lesson_into_skill`), `uniskill/cli.py:277`, and `unigov/executor.py:1505` directly append to `references/LESSONS_LEARNED.md` and call `sync_skill_to_all_environments()`.
  - `unigov/sentinel.py:495` auto-syncs `SKILL.md` edits (and passes `Path` `skill_folder` instead of `str` name).
  - `unigov/cli.py:715-727` runs a periodic background parity loop every 10 cycles that silently calls `sync_all_skills_across_environments()` without governance or promotion checks.
  - `uniskill/forge.py:120,184`, `upgrader.py:130,174`, `elevate.py:300,356` directly call `write_text()` on `SKILL.md` and `sync_skill_to_all_environments()`.
  - `unigov/reflexive_learner.py` remains RAM-only (`self.episodes`) with no bridge to `LearningProposalLedger`.
