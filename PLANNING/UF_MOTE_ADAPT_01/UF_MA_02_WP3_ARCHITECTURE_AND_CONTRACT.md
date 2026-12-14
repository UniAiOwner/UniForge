# `UF-MA-02` — WP-3 Architecture & Contract Freeze (P1)

- **Scope:** WP-3 (`P0 + P1` Design Freeze — zero code changes)
- **Preserved Contracts:** `LearningProposalLedger` (WP-1), `DurablePromotionEngine` (WP-2), `verify_execution_artifacts()` / `recheck_artifact_bundle()` (UF-MA-04), `evaluate_governance_approval()` / `verify_governance_decision_in_db()` (UF-MA-01 + WP-2).

## Architectural Invariants Frozen for P2/P3
1. **Sole Canonical Promotion Authority:** Only `DurablePromotionEngine` (via `SkillEvolutionEngine`) may write canonical `<skill>/references/LESSONS_LEARNED.md` or promote skill updates.
2. **No Silent Promotion from Learning:** `distill_lesson_into_skill()`, `uniskill learn`, `verify_and_unlock`, `ReflexiveLearner`, and `UniMemory` can at most create `CLASSIFIED` / `AUTHORIZATION_PENDING` proposals.
3. **Sentinel Alert-Only:** `sentinel.py` and `unigov/cli.py:725` never call `sync_skill_to_all_environments()` or `sync_all_skills_across_environments()` automatically.
4. **Explicit Sync Separation:** `sync_skill_to_all_environments()` requires explicit sync authorization/canonical check and records per-environment outcomes in `skill_env_sync_status`.
5. **Human Authentication Fail-Closed:** Human-gated operations stay `AUTHORIZATION_PENDING` until an authenticated human principal mechanism is separately authorized.
