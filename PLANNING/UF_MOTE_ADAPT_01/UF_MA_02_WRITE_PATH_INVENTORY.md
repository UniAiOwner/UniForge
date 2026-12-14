# `UF-MA-02` — Complete Trusted Knowledge Write-Path Inventory (V1.1)

Every path in `src/` and `packages/` capable of writing or syncing `SKILL.md` or `references/LESSONS_LEARNED.md`:

| Caller / File & Line | Target Written / Synced | Classification | WP-3 Action Required |
| :--- | :--- | :--- | :--- |
| `packages/uniskill/src/uniskill/evolution.py:91-172` (`SkillEvolutionEngine`) | Versioned skill promotion & rollback | **1. Governed Promotion** | Wire `UniVerify` TOCTOU + `UniGov` + atomic canonical disk write + `.unigov/state.db` persistence |
| `packages/uniskill/src/uniskill/forge.py:117,184` (`forge_new_skill`) | New `<skill>/SKILL.md` + `sync_skill_to_all_environments` | **2. Initial Skill Creation** | Enforce `InvariantGuard` + manifest check; separate sync tracking; never overwrite existing promoted lessons |
| `packages/uniskill/src/uniskill/upgrader.py:174` (`upgrade_skill`) | Frontmatter upgrade + `sync_skill_to_all_environments` | **3. Explicit Administrative Update** | Require explicit CLI/admin invocation + before/after SHA-256 + `audit_logs` + tracked sync |
| `packages/uniskill/src/uniskill/elevate.py:356` (`elevate_skill`) | Skill quality upgrade + `sync_skill_to_all_environments` | **3. Explicit Administrative Update** | Require explicit CLI/admin invocation + rollback on SQLite/sync failure + tracked sync |
| `packages/uniskill/src/uniskill/cli.py:105` (`uniskill sync`) | `sync_all_skills_across_environments(source_env="config")` | **3. Explicit Administrative Update** | Record per-env sync status in `skill_env_sync_status`; never promote unverified candidates |
| `packages/unigov/src/unigov/cli.py:725` (`unigov` parity heal) | `sync_all_skills_across_environments()` | **3. Explicit Administrative Update** | Restrict to verified canonical skills; log sync status per environment |
| `packages/uniskill/src/uniskill/learner.py:43-103` (`distill_lesson_into_skill`) | `<skill>/references/LESSONS_LEARNED.md` + `sync_skill_to_all_environments` | **4. Unauthorized Trusted-Knowledge Mutation (BYPASS)** | **Eliminate direct write:** convert to governed `LearningProposal` submission only |
| `packages/uniskill/src/uniskill/cli.py:277` (`uniskill learn`) | Calls `distill_lesson_into_skill()` | **4. Unauthorized Trusted-Knowledge Mutation (BYPASS)** | Route to proposal submission; print exact status (`PROPOSED` / `AUTHORIZATION_PENDING`), never `LEARNING SEALED` unless `PROMOTED` |
| `packages/unigov/src/unigov/executor.py:1505` (`verify_and_unlock`) | Calls `distill_lesson_into_skill(Path("."))` | **4. Unauthorized Trusted-Knowledge Mutation (BYPASS)** | Route to governed proposal submission; zero silent auto-promotion |
| `packages/unigov/src/unigov/sentinel.py:495` (`_sync_skill`) | Auto-calls `sync_skill_to_all_environments(skill_folder)` on any `SKILL.md` save | **4. Unauthorized Trusted-Knowledge Mutation (BYPASS)** | **Gate:** forbid auto-sync of unpromoted/unverified edits; emit drift/proposal alert instead (also fix `Path` vs `str` arg bug) |
| `packages/unigov/src/unigov/reflexive_learner.py:45-105` | `ErrorEpisode` + `CandidateInvariantRule` (`PENDING_APPROVAL`) | **Observation / Candidate Only** | Bridge candidate rules to `LearningProposal` (`WP-3`); persistence owned by `UF-MA-03` |
