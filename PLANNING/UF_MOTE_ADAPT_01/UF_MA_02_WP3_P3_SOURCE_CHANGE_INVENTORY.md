# UF-MA-02 WP-3 P3 — Source Change Inventory

**Campaign:** `UF-MOTE-ADAPT-01`  
**Workstream:** `UF-MA-02 / WP-3 / Stage P3`  
**Branch:** `feat/uf-mote-adapt-01-phase1`

---

## 1. P3 Production Files Modified

| File | Change Summary |
| :--- | :--- |
| `packages/unigov/src/unigov/sentinel.py` | Replaced `SkillsCatalogSentinelHandler._sync_skill()` auto-sync with alert-only `_record_skill_drift()` (`MODIFIED`/`CREATED`/`DELETED`, SHA-256 digest comparison, deduplicated `drift_alerts`). |
| `packages/unigov/src/unigov/cli.py` | Removed `sync_all_skills_across_environments()` from 10-cycle monitor loop; replaced with `PARITY_DRIFT_OBSERVED` alert. |
| `packages/uniskill/src/uniskill/sync.py` | Added `EnvironmentSyncRequest` & `request_environment_sync()` with canonical digest, UniGov DB verification, fail-closed human gate, TOCTOU re-check, and per-env `SyncStatus` tracking; made legacy wrappers fail closed without auth. |
| `packages/uniskill/src/uniskill/cli.py` | Updated `sync` CLI to require `--skill` and `--decision-id` and delegate to `request_environment_sync()`. P2 `learn_cmd` preserved untouched. |
| `packages/uniskill/src/uniskill/forge.py` | Enforced path/symlink confinement, `EXISTING_SKILL_OVERWRITE_PROHIBITED`, `synced=False` default, and gated optional `sync=True` on `state_db_path` + `authorization_decision_id`. |
| `packages/uniskill/src/uniskill/upgrader.py` | Removed direct `skill_path.write_text(...)` and `sync_skill_to_all_environments(...)`; routed upgrades through WP-1 `LearningProposalLedger` and WP-2 `DurablePromotionEngine.stage_candidate_artifact()`. |
| `packages/uniskill/src/uniskill/elevate.py` | Removed direct `skill_file.write_text(...)` and `sync_skill_to_all_environments(...)`; routed elevations through WP-1 `LearningProposalLedger` and WP-2 `DurablePromotionEngine.stage_candidate_artifact()`. |

## 2. Test Files Added / Updated

| File | Purpose |
| :--- | :--- |
| `tests/test_uf_ma_02_wp3_p3_sync_and_write_closure.py` | New P3 adversarial & regression suite (`P3-A` through `P3-G`, 7 test functions). |
| `packages/uniskill/tests/test_sync.py` | Updated to test fail-closed auth and authorized UniGov policy sync. |
| `packages/uniskill/tests/test_forge.py` | Updated to verify staged upgrade candidate and canonical `SKILL.md` preservation. |
| `packages/uniskill/tests/test_elevate.py` | Updated to verify staged elevation candidate and canonical `SKILL.md` preservation. |
| `packages/uniskill/tests/security/test_runner_and_sync_security.py` | Updated rollback integrity test to supply UniGov policy decision. |

## 3. Pre-Existing Untouched Files

- `packages/uniskill/src/uniskill/learner.py`, `packages/unigov/src/unigov/executor.py`, `packages/unigov/src/unigov/reflexive_learner.py` (P2 preserved).
- All unrelated pre-existing dirty files on `feat/uf-mote-adapt-01-phase1` were preserved untouched.
