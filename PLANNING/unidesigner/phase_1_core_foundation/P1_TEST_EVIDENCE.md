# P1 Test & Verification Evidence

**Environment:** Python `3.14.10`, Pydantic `2.14.1`, PyYAML `6.0.3`, Baseline Commit `924e8f3`.

| Command | Passed | Failed | Skipped | Exit Code |
| :--- | :---: | :---: | :---: | :---: |
| `python -m pytest tests/test_design_engine.py -q` | 5 | 0 | 0 | 0 |
| `python -m pytest tests/ui_designer/ -q` | 38 | 0 | 0 | 0 |
| `python -m pytest tests/test_design_engine.py tests/ui_designer/ tests/test_genesis.py tests/test_cli_smoke.py -q` | 50 | 0 | 0 | 0 |
| `ruff check src/uniforge/ui_designer src/uniforge/design_engine.py src/uniforge/cli.py tests/ui_designer` | All checks passed | 0 | 0 | 0 |
| `python -c "from uniforge.ui_designer import UniUiDesigner, UniDesignContract; print('IMPORT_OK')"` | `IMPORT_OK` | 0 | 0 | 0 |
| `uniforge ui --help` / `uniforge ui status --json` / `uniforge design --help` | Verified | 0 | 0 | 0 |
| `python -c "from uniforge.doctor import check_dependency_dag; r = check_dependency_dag(); assert r['passed']"` | 9 packages, 0 cycles | 0 | 0 | 0 |

*Note on UniExec Baseline (`C2`):* Full monorepo `uniforge test` was executed in P0 (`188 passed, 18 skipped` in `uniexec` due to unset `UNIEXEC_LIVE_CGROUP_PARENT`). P1 did not modify `packages/*` or UniExec configuration.
