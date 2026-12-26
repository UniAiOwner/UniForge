# `UF-MA-02` — WP-3 P2 Implementation Report

- **Scope:** Batch 1 (`WP-3 P2` — Direct-Write Elimination) ONLY
- **Branch:** `feat/uf-mote-adapt-01-phase1`
- **Status:** `IMPLEMENTED`, `UNIT_TESTED`, `INTEGRATION_TESTED` (`P3` remains `LOCKED`)

## Implemented Changes
1. **`packages/uniskill/src/uniskill/learner.py`:**
   - Removed `sync_skill_to_all_environments` import and call (zero automatic environment sync).
   - Removed direct `LESSONS_LEARNED.md` file creation/append (`write_text` / `open("a")`).
   - Refactored `distill_lesson_into_skill()` to build `EpisodeObservationRef`, submit through `LearningProposalLedger.create_proposal()` (WP-1 safety/secret/provenance/dedup/conflict screening), and stage candidate bytes via `DurablePromotionEngine.stage_candidate_artifact()` (WP-2). Preserved backward-compatible `(ok, msg, details)` return signature with `promoted=False, synced=False`.
2. **`packages/uniskill/src/uniskill/cli.py` (`learn_cmd`):**
   - Preserved `--project` / `-p` and `--skill` / `-s` flags.
   - Prints `LEARNING SEALED` **only** when `details.get("status") == "PROMOTED" and details.get("promoted") is True`; otherwise reports `PROPOSAL CREATED` with `proposal_id` and `status`, or `PROPOSAL REJECTED` (exit 1).
3. **`packages/unigov/src/unigov/executor.py` (`verify_and_unlock`):**
   - Replaced blind `distill_lesson_into_skill(Path("."))` call with governed proposal submission (`source_component="unigov.executor"`, `state_db_path=resolve_gov_dir(Path(".")) / "state.db"`), reporting `proposal_id` and `promoted=False`.
4. **`packages/unigov/src/unigov/reflexive_learner.py`:**
   - Preserved `ErrorEpisode`, `CandidateInvariantRule`, `record_failure()`, and `cluster_and_synthesize_rules()`.
   - Added `propose_skill_lessons()` bridging `ErrorEpisode` -> `EpisodeObservationRef` -> `LearningProposalLedger.create_proposal(..., source_component="reflexive_learner")` (+ optional `stage_candidate_artifact()`) and `reconcile_rule_statuses()`.
