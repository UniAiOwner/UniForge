# UF-MA-02 WP-3 P3 — Bypass Closure Matrix

**Campaign:** `UF-MOTE-ADAPT-01`  
**Workstream:** `UF-MA-02 / WP-3 / Stage P3`

---

## 1. Static & Runtime Bypass Closure Matrix

| Caller / Entry Point | Previous Unchecked Behavior | P3 Remediation | Closure Status |
| :--- | :--- | :--- | :--- |
| `unigov.sentinel.SkillsCatalogSentinelHandler` | Called `sync_skill_to_all_environments()` automatically on `SKILL.md` events | Replaced with alert-only `_record_skill_drift()` (`MODIFIED`/`CREATED`/`DELETED`, `auto_synced=False`) | **CLOSED** (`test_p3a_sentinel_records_drift_without_auto_sync`) |
| `unigov.cli` periodic monitor loop | Called `sync_all_skills_across_environments()` every 10 cycles | Replaced with `PARITY_DRIFT_OBSERVED` warning; zero auto-sync | **CLOSED** (`test_p3b_unigov_monitor_loop_never_auto_syncs`) |
| `uniskill.sync.sync_skill_to_all_environments` | Synced across environments without UniGov authorization | Fails closed with `SYNC_AUTHORIZATION_REQUIRED` without `state_db_path` + `authorization_decision_id`; delegates to `request_environment_sync()` | **CLOSED** (`test_p3c_sync_fails_closed_on_missing_or_human_gated_auth`) |
| `uniskill.sync.sync_all_skills_across_environments` | Bulk-synced all skills without authorization | Fails closed with `SYNC_AUTHORIZATION_REQUIRED` unless `state_db_path` + `authorization_decisions` provided | **CLOSED** (`test_p3c_sync_fails_closed_on_missing_or_human_gated_auth`) |
| `uniskill.cli.sync` | Invoked unauthenticated sync from CLI | Requires `--skill` & `--decision-id`, delegates to `request_environment_sync()`, exits `1` on failure | **CLOSED** (`test_p3d_cli_sync_requires_skill_and_decision_id_and_preserves_learn_cmd`) |
| `uniskill.forge.synthesize_new_skill` | Could overwrite existing skills and auto-sync | Rejects traversal/symlink escape & existing skill overwrite (`EXISTING_SKILL_OVERWRITE_PROHIBITED`); `synced=False` default; `sync=True` requires auth | **CLOSED** (`test_p3e_forge_blocks_overwrite_traversal_and_auto_sync`) |
| `uniskill.upgrader.upgrade_skill_file` | Directly overwrote `SKILL.md` and auto-synced | Validates in memory, submits WP-1 proposal (`uniskill.cli`), stages candidate in `.candidates/`, `promoted=False`, `synced=False` | **CLOSED** (`test_p3f_upgrader_never_direct_writes_and_fails_closed_on_auto_promote`) |
| `uniskill.elevate.elevate_skill_to_100_percent` | Directly overwrote `SKILL.md` and auto-synced | Evaluates projected score in memory, submits WP-1 proposal (`uniskill.cli`), stages candidate in `.candidates/`, `promoted=False`, `synced=False` | **CLOSED** (`test_p3g_elevate_never_direct_writes_and_fails_closed_on_auto_promote`) |

## 2. Static `rg` Audit Confirmation

Static scan across `src/`, `packages/uniskill/src/`, and `packages/unigov/src/` confirmed:
- Zero `sync_skill_to_all_environments` calls in `sentinel.py`, `upgrader.py`, `elevate.py`, or `learner.py`.
- Zero `sync_all_skills_across_environments` calls in `packages/unigov/src/unigov/cli.py`.
- `forge.py` only calls `sync_skill_to_all_environments` inside explicit opt-in `if sync:` with `state_db_path` and `authorization_decision_id` forwarding (failing closed if missing).
