# `UF-MA-02` — WP-2 Test Evidence Report

## Executed Command
```bash
/home/uniai/.local/venv314/bin/pytest \
  tests/test_uf_ma_02_wp2_promotion.py \
  tests/test_uf_ma_02_wp1_proposals.py \
  tests/test_uf_ma_01_governance_approval.py \
  tests/test_uf_ma_04_artifact_verification.py \
  tests/test_skill_runtime.py \
  packages/uniskill/tests/contracts/ \
  packages/unigov/tests/test_u4_domains_a_b_c.py -v
```
- **Environment:** Python `3.14.10`, pytest `9.2.0`
- **Exit Code:** `0`
- **Result:** **`110 passed, 0 failed, 0 skipped`** in `10.05s`

## Coverage Breakdown
- `tests/test_uf_ma_02_wp2_promotion.py`: `9` test methods (`PASSED`) covering:
  - `test_p01_to_p06_governed_promotion_snapshot_history_and_idempotency`
  - `test_p07_independent_skills_promote_without_cross_blocking`
  - `test_p10_external_sync_failure_leaves_canonical_promoted_intact`
  - `test_n01_to_n17_negative_governance_verification_and_toctou_cases` (human-gated `AUTHORIZATION_PENDING`, forged DB ID rejected, revoked policy rejected, TOCTOU candidate mutation rejected)
  - `test_n18_n19_path_confinement_and_symlink_escape_rejected`
  - `test_c01_crash_before_replace_aborts_or_rolls_back_cleanly`
  - `test_c02_c03_crash_after_replace_before_db_commit_recovers_deterministically`
  - `test_c07_c08_corrupt_snapshot_quarantines_skill_and_blocks_promotion`
  - `test_r01_to_r06_disk_backed_rollback_preserves_history_and_rejects_corrupt_snapshot`
- `tests/test_uf_ma_02_wp1_proposals.py`: `15 passed`
- `tests/test_uf_ma_01_governance_approval.py`: `10 passed`
- `tests/test_uf_ma_04_artifact_verification.py`: `20 passed`
- `tests/test_skill_runtime.py`: `1 passed`
- `packages/uniskill/tests/contracts/`: `18 passed`
- `packages/unigov/tests/test_u4_domains_a_b_c.py`: `37 passed`
