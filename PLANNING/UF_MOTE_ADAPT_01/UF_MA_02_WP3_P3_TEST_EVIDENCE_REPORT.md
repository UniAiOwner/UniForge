# UF-MA-02 WP-3 P3 — Test Evidence Report

**Campaign:** `UF-MOTE-ADAPT-01`  
**Workstream:** `UF-MA-02 / WP-3 / Stage P3`  
**Runner:** `/home/uniai/.local/venv314/bin/pytest`

---

## 1. Executed Test Suites & Exact Observed Results

### 1.1 Full Regression & P3 Adversarial Suite (Latest Run)
Command executed after final edit:
```bash
/home/uniai/.local/venv314/bin/pytest \
  tests/test_uf_ma_02_wp3_p3_sync_and_write_closure.py \
  tests/test_uf_ma_02_wp3_p2_direct_write_elimination.py \
  tests/test_uf_ma_02_wp1_proposals.py \
  tests/test_uf_ma_02_wp2_promotion.py \
  tests/test_uf_ma_01_governance_approval.py \
  tests/test_uf_ma_04_artifact_verification.py \
  packages/uniskill/tests/ \
  packages/unigov/tests/test_unigov_2_organs.py \
  packages/unigov/tests/test_u2_five_organs_integration.py \
  packages/unigov/tests/test_u4_domains_a_b_c.py \
  tests/test_skill_runtime.py -q
```
**Observed Output:**
`176 passed in 13.65s` (exit code `0`, `0` failed, `0` skipped).

### 1.2 P3 Coverage Summary (`tests/test_uf_ma_02_wp3_p3_sync_and_write_closure.py`)
| Test Case | Target | Verified Behavior |
| :--- | :--- | :--- |
| `test_p3a_sentinel_records_drift_without_auto_sync` | `unigov.sentinel.SkillsCatalogSentinelHandler` | `MODIFIED`, `CREATED`, `DELETED` (`observed_digest="MISSING"`) recorded with `auto_synced=False`; zero `sync_skill_to_all_environments` references in module |
| `test_p3b_unigov_monitor_loop_never_auto_syncs` | `unigov.cli` | Zero `sync_all_skills_across_environments` calls; `PARITY_DRIFT_OBSERVED` alert-only |
| `test_p3c_sync_fails_closed_on_missing_or_human_gated_auth` | `uniskill.sync` | Rejects missing auth (`SYNC_AUTHORIZATION_REQUIRED`), path traversal (`PATH_CONFINEMENT_VIOLATION`), digest mismatch (`CANONICAL_DIGEST_MISMATCH`), `require_human_approval=True` (`AUTHORIZATION_PENDING`), forged `decision_id`; records `SyncStatus.SYNCED` in `skill_env_sync_status` on valid machine-scoped decision |
| `test_p3d_cli_sync_requires_skill_and_decision_id_and_preserves_learn_cmd` | `uniskill.cli` | Requires `--skill` & `--decision-id`, exits `1` on forged decision, preserves P2 `learn` command |
| `test_p3e_forge_blocks_overwrite_traversal_and_auto_sync` | `uniskill.forge` | Blocks traversal, creates new skill with `synced=False`, rejects existing skill overwrite (`EXISTING_SKILL_OVERWRITE_PROHIBITED`), fails closed on `sync=True` without auth |
| `test_p3f_upgrader_never_direct_writes_and_fails_closed_on_auto_promote` | `uniskill.upgrader` | Canonical `SKILL.md` untouched, candidate staged in `.candidates/`, `auto_promote=True` fails closed (`MISSING_VERIFICATION_BINDING`), `promoted=False`, `synced=False` |
| `test_p3g_elevate_never_direct_writes_and_fails_closed_on_auto_promote` | `uniskill.elevate` | Canonical `SKILL.md` untouched, candidate staged in `.candidates/`, `auto_promote=True` fails closed (`MISSING_VERIFICATION_BINDING`), `promoted=False`, `synced=False` |

### 1.3 Updated Existing Package Tests
- `packages/uniskill/tests/test_sync.py`: Added fail-closed unauthorized sync check and real UniGov policy decision (`evaluate_governance_approval(..., require_human_approval=False)`).
- `packages/uniskill/tests/test_forge.py`: Removed obsolete `uniskill.upgrader.sync_skill_to_all_environments` mock; verified canonical `SKILL.md` untouched and candidate staged.
- `packages/uniskill/tests/test_elevate.py`: Removed obsolete `uniskill.elevate.sync_skill_to_all_environments` mock; verified canonical `SKILL.md` untouched and blueprint staged.
- `packages/uniskill/tests/security/test_runner_and_sync_security.py`: Added real UniGov policy decision for rollback integrity failure test.
