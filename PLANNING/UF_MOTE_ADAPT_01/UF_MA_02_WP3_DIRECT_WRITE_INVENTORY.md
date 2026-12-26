# `UF-MA-02` — WP-3 P0 Direct-Write Inventory

| File & Line | Function / Caller | Target Written | Classification | Governance / Verify | Target WP-3 Behavior |
| :--- | :--- | :--- | :--- | :---: | :--- |
| `packages/uniskill/src/uniskill/learner.py:78-80` | `distill_lesson_into_skill()` (called by `cli.py:277`, `executor.py:1505`) | `<skill>/references/LESSONS_LEARNED.md` | **Canonical trusted skill mutation (BYPASS)** | None | Route to `LearningProposalLedger.create_proposal()` + `stage_candidate_artifact()`; remove direct append |
| `packages/uniskill/src/uniskill/forge.py:120,144` | `forge_new_skill()` | `<skill>/SKILL.md`, `validate.py` | **Initial skill creation** | Invariant/manifest only | Keep initial creation isolated; forbid overwriting existing canonical skills; separate sync |
| `packages/uniskill/src/uniskill/upgrader.py:130,136` | `upgrade_skill()` | `<skill>/SKILL.md` | **Canonical trusted skill mutation** | SQLite log only | Stage candidate + verify + govern + delegate canonical update or explicit admin gate |
| `packages/uniskill/src/uniskill/elevate.py:300,303,346` | `elevate_skill()` | `<skill>/SKILL.md` | **Canonical trusted skill mutation** | SQLite log only | Stage candidate + verify + govern + delegate canonical update or explicit admin gate |
| `packages/uniskill/src/uniskill/promotion_engine.py:327` | `stage_candidate_artifact()` | `<skill>/.candidates/<prop_id>/LESSONS_LEARNED.md` | **Candidate/proposal staging** | WP-1/WP-2 | Preserve (authorized staging) |
| `packages/uniskill/src/uniskill/promotion_engine.py:641` | `promote_proposal()` | `<skill>/.versions/<ver>/LESSONS_LEARNED.md` | **Snapshot/rollback** | WP-2 | Preserve (authorized snapshot) |
| `packages/uniskill/src/uniskill/promotion_engine.py:692,986,1066` | `promote_proposal()`, `reconcile_incomplete_promotions()`, `rollback_version()` | `<canonical>/<skill>/references/LESSONS_LEARNED.md` | **Canonical trusted skill mutation (GOVERNED)** | UniVerify + UniGov + Journal | Preserve (sole authorized canonical promotion path) |
| `packages/uniskill/src/uniskill/sync.py:114-132` | `_staged_atomic_sync_dir()` | Target env skill dirs | **External environment sync** | None internally | Gate via explicit `request_environment_sync()` + `skill_env_sync_status` |
| `packages/unigov/src/unigov/sentinel.py:247,318,328,388,451` | Sentinel watch logs & state | `.unigov/` logs & project code | **Unrelated / governance log write** | Confined | Preserve |
| `packages/unigov/src/unigov/executor.py:435` | `confined_write_text()` | Task target files | **Unrelated task file write** | Confined | Preserve (separate from `line 1505` learning hook) |
| `packages/uniskill/src/uniskill/contracts/evidence.py:554` | `shutil.copy2()` | Evidence DB backup restore | **Snapshot/rollback (evidence DB)** | Evidence contract | Preserve |
