# `UF-MA-02` — WP-3 P0 Sync Caller Inventory

| File & Line | Trigger / Caller | Env Targets | Auth Check | Existing Sync Tracking | Auto? | Target WP-3 Behavior |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| `packages/uniskill/src/uniskill/learner.py:84` | `distill_lesson_into_skill()` | All non-source envs | None | `skill_lifecycle_events` only | **Yes** | **Remove** auto-sync from `learner.py` completely |
| `packages/unigov/src/unigov/sentinel.py:495` | `on_modified` / `on_created` on `SKILL.md` | All envs (bug: passes `Path` `skill_folder`) | None | None | **Yes** | **Alert-only:** canonical checksum check + `OBSERVED` drift alert; zero auto-sync |
| `packages/unigov/src/unigov/cli.py:725` | Periodic monitor loop every 10 cycles | All skills across all envs | None | None | **Yes** | **Disable silent auto-sync** in loop; emit drift alert / require explicit authorized sync |
| `packages/uniskill/src/uniskill/cli.py:105` | Explicit `uniskill sync` CLI command | All skills from `config` | Operator CLI | `skill_lifecycle_events` | Explicit | Route through explicit `request_environment_sync()` + `skill_env_sync_status` |
| `packages/uniskill/src/uniskill/forge.py:184` | `forge_new_skill()` | All envs from `config` | None | `skill_lifecycle_events` | **Yes** | Require explicit sync flag/auth + record in `skill_env_sync_status` |
| `packages/uniskill/src/uniskill/upgrader.py:174` | `upgrade_skill()` | All envs from `config` | None | `skill_lifecycle_events` | **Yes** | Separate explicit sync request + record in `skill_env_sync_status` |
| `packages/uniskill/src/uniskill/elevate.py:356` | `elevate_skill()` | All envs from `config` | None | `skill_lifecycle_events` | **Yes** | Separate explicit sync request + record in `skill_env_sync_status` |
| `packages/uniskill/src/uniskill/sync.py:142,195,210` | `sync_skill_to_all_environments()` / `sync_all_skills_across_environments()` | Non-source `ENVIRONMENTS` | None | `skill_lifecycle_events` | Helper | Enforce explicit sync authorization / canonical digest check + record `skill_env_sync_status` |
