# UF-MA-02 WP-3 P7 — Full Monorepo Regression Report

**Directive:** `UF-MA-02-WP3-P4-P8-MASTER-EXEC-01`  
**Campaign:** `UF-MOTE-ADAPT-01`  
**Branch / HEAD:** `feat/uf-mote-adapt-01-phase1` @ `e28efcb6d29e8433dacf7aff35642a7f3e764b73`  
**Phase Status:** `PASS` (`718 passed, 18 skipped in 78.40s`, exit code `0`, `0` failed)

---

## 1. Exact Command & Environment

```bash
PYTHONPATH=. /home/uniai/.local/venv314/bin/pytest \
  tests/test_uf_ma_01_governance_approval.py \
  tests/test_uf_ma_04_artifact_verification.py \
  tests/test_uf_ma_02_wp1_proposals.py \
  tests/test_uf_ma_02_wp2_promotion.py \
  tests/test_uf_ma_02_wp3_p2_direct_write_elimination.py \
  tests/test_uf_ma_02_wp3_p3_sync_and_write_closure.py \
  tests/test_uf_ma_02_wp3_p5_adversarial_closure.py \
  tests/test_repo_anatomy_ingestion.py \
  tests/test_skill_runtime.py \
  packages/uniskill/tests/ \
  packages/unigov/tests/ \
  packages/univerify/tests/ \
  packages/uniexec/tests/ -q -rs
```

- **Python:** `Python 3.14.10`
- **Pytest:** `pytest 9.2.0`
- **Result:** `718 passed, 18 skipped in 78.40s` (exit code `0`)

## 2. Diagnostic Note on `PYTHONPATH=.`

Running `pytest` without `PYTHONPATH=.` caused 2 `multiprocessing.spawn` tests in `packages/uniexec/tests/test_ue11_key_and_workspace.py` (`test_adv11_08_multiprocess_signing_key_converges`, `test_adv11_10_cross_gateway_and_multiprocess_quota_enforced`) to fail with `ModuleNotFoundError: No module named 'packages'` in spawned child processes. Running with `PYTHONPATH=.` resolves package discovery in spawned workers and passes cleanly (`4 passed in 1.04s` standalone, `718 passed` full suite).

## 3. Skipped Tests Disclosure (`18 skipped`)

All 18 skipped tests are in `packages/uniexec/tests/` and skip cleanly due to missing delegated host cgroup v2 parent (`set UNIEXEC_LIVE_CGROUP_PARENT to an explicitly delegated cgroup v2 parent`):
- `packages/uniexec/tests/integration/test_adversarial_security.py` (8 skipped)
- `packages/uniexec/tests/integration/test_linux_sandbox_live.py` (6 skipped)
- `packages/uniexec/tests/test_adapters_and_compat.py` (1 skipped)
- `packages/uniexec/tests/test_runtime_and_cli.py` (2 skipped)
- `packages/uniexec/tests/test_ue_scc_remediations.py` (1 skipped)

Zero `UF-MA-*`, `uniskill`, `unigov`, or `univerify` tests were skipped.
