# `UF-MA-02` — WP-3 P1 Unified Learning Lifecycle API Contract

- **Status:** P1 Contract Freeze (Design Only — **Not Implemented in WP-3 Yet**)

## Logical Operations Mapping to Existing WP-1 & WP-2 Contracts

| Logical Operation | Owning Module | Input -> Output | Persistent State Change | Auth / Failure Mode |
| :--- | :--- | :--- | :--- | :--- |
| `record_observation()` | `ReflexiveLearner` / `EpisodicMemoryManager` | `(category, file, error)` -> `EpisodeObservationRef` | `UniMemory` episodic ledger (and RAM in `ReflexiveLearner` until `UF-MA-03`) | Never writes `SKILL.md` or `LESSONS_LEARNED.md`; never authorizes promotion |
| `create_proposal()` | `uniskill.learning_lifecycle.LearningProposalLedger` | `(skill_id, lesson, source_component, observations)` -> `LearningProposal` | `skill_learning_proposals` (`CLASSIFIED`) | Safety/secret/provenance screen; fails closed on invalid input |
| `classify_proposal()` | `uniskill.learning_lifecycle.screen_candidate_lesson()` | `candidate_lesson` -> `SafetyScreeningResult` | Included in `create_proposal()` | Quarantines `SECURITY_SENSITIVE` & `CONFLICTING` |
| `request_verification()` | `univerify.artifact_verifier.verify_execution_artifacts()` + `LearningProposalLedger.attach_verification_binding()` | `(staged_dir, exec_ctx, task_spec)` -> `VerificationEvidenceBinding` | Append-only `skill_proposal_verifications`; updates proposal to `AUTHORIZATION_PENDING` or `REJECTED` | Fails closed on missing/invalid artifact or test evidence |
| `request_authorization()` | `unigov.governance_approvals.evaluate_governance_approval()` | `(operation_id, scope, require_human_approval)` -> `decision_id` | `governance_human_approvals` or `governance_policy_decisions` + `audit_logs` | Human-gated stays `AUTHORIZATION_PENDING`; never mints fake human approval |
| `promote_proposal()` | `uniskill.promotion_engine.DurablePromotionEngine` (via `SkillEvolutionEngine`) | `(proposal_id, verification_bundle, governance_decision_id)` -> `PromotionResult` | `skill_promotion_journal`, `skill_version_history`, canonical `os.replace()` | Rejects unverified, unauthenticated, or TOCTOU-mutated candidates |
| `request_environment_sync()` | `uniskill.sync` (governed wrapper) | `(skill_id, canonical_version, target_envs, auth_context)` -> `SyncDispatchResult` | `skill_env_sync_status` (`SYNC_PENDING -> SYNCED / SYNC_PARTIAL / SYNC_FAILED`) | Requires explicit sync authorization & canonical digest match; Sentinel forbidden |
| `record_sync_result()` | `DurablePromotionEngine.record_env_sync_status()` | `(skill_id, version, env, digest, status)` -> `EnvSyncStatusRecord` | `skill_env_sync_status` | Never alters canonical `PROMOTED` state on sync failure |
