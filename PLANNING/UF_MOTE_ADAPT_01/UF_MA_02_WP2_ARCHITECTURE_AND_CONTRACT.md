# `UF-MA-02` — WP-2 Architecture & Contract Specification (Phase 1)

- **Workstream:** `UF-MA-02` / `WP-2` (Verified Promotion Engine)
- **Authoritative Specs:** `UF_MA_02_ARCHITECTURE_AMENDMENT_V1_2.md`, `UF_MA_02_PROMOTION_RECOVERY_PROTOCOL_V1_2.md`

---

## 1. Component Ownership
- **`LearningProposalLedger` (WP-1):** Owns `skill_learning_proposals` and append-only `skill_proposal_verifications`.
- **`UniVerify` (`artifact_verifier.py`):** Stages/verifies candidate bytes via `verify_execution_artifacts()` and runs immediate pre-promotion TOCTOU check via `recheck_artifact_bundle()`.
- **`UniGov` (`governance_approvals.py`):** Persists authoritative policy decisions (`governance_policy_decisions`) and human approval requests (`governance_human_approvals`), plus `verify_governance_decision_in_db()` cross-check.
- **`DurablePromotionEngine` (`packages/uniskill/src/uniskill/promotion_engine.py`) & `SkillEvolutionEngine` (`evolution.py`):** Owns per-skill locking, `skill_promotion_journal`, `skill_version_history`, `skill_quarantine_state`, `skill_env_sync_status`, canonical `os.replace()` promotion, deterministic `reconcile_incomplete_promotions()`, and disk-backed `rollback_version()`.

## 2. Additive `.unigov/state.db` Tables (Schema Version -> 2)
1. `governance_policy_decisions` (in `governance_approvals.py`): Authoritative persisted record for `POLICY_ALLOWED` / `POLICY_DENIED` decisions (`decision_id`, `operation_id`, `scope_hash`, `policy_status`, `requires_human_approval`, `human_approved`, `producer_id`, `revoked_at`, `created_at`).
2. `skill_promotion_journal`: `promotion_transaction_id`, `proposal_id`, `skill_id`, `baseline_version`, `baseline_digest`, `candidate_digest`, `transaction_state` (`INTENT_RECORDED`, `SNAPSHOT_READY`, `FS_REPLACED`, `DB_COMMITTED`, `RECOVERED_ROLLED_BACK`, `RECOVERED_COMPLETED`, `ABORTED`), `intent_timestamp`, `filesystem_operation_status`, `database_commit_status`, `canonical_target`, `snapshot_path`, `verification_id`, `verification_bundle_digest`, `governance_decision_id`, `error_code`, `error_summary`, `recovery_attempt_count`, `last_recovery_timestamp`, `schema_version`.
3. `skill_version_history`: `version_record_id`, `skill_id`, `version`, `proposal_id`, `promotion_transaction_id`, `candidate_digest`, `baseline_version`, `baseline_digest`, `verification_id`, `verification_bundle_digest`, `governance_decision_id`, `snapshot_path`, `promoted_at`, `is_active`, `rolled_back_at`.
4. `skill_quarantine_state`: `skill_id PRIMARY KEY`, `status` (`PROMOTION_INCONSISTENT`), `reason`, `promotion_transaction_id`, `quarantined_at`.
5. `skill_env_sync_status`: `sync_id`, `skill_id`, `canonical_version`, `environment_name`, `target_digest`, `sync_status` (`SYNC_PENDING`, `SYNCED`, `SYNC_PARTIAL`, `SYNC_FAILED`), `error_summary`, `attempt_count`, `last_attempt_timestamp`.

## 3. Deterministic Crash Recovery Policy
`reconcile_incomplete_promotions()` runs on engine initialization and before any new promotion on `skill_id`:
- **COMPLETE RECOVERY** iff ALL 7 hold: `actual_canonical_digest == candidate_digest`, baseline snapshot exists & matches `baseline_digest`, Phase A proposal valid, Phase B verification binding valid & non-revoked, authoritative verification record valid, authoritative UniGov decision valid & non-revoked, journal & proposal IDs match -> finalize `skill_version_history`, mark proposal `PROMOTED`, mark journal `RECOVERED_COMPLETED`, write audit log.
- **ROLLBACK RECOVERY** when ANY condition fails: restore baseline snapshot via `os.replace()`, verify `restored_digest == baseline_digest`, mark journal `RECOVERED_ROLLED_BACK`.
- **QUARANTINE (`PROMOTION_INCONSISTENT`)**: If baseline cannot be restored and verified, quarantine `skill_id` in `skill_quarantine_state`, block all further promotions, emit `PROMOTION_INCONSISTENT` error.
