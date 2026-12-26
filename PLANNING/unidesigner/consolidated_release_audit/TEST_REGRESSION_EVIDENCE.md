# CRA-01 Audit F: Test, Quality & Regression Revalidation

All commands below were freshly executed during this read-only audit using `UNICORTEX_BRAIN_MEMORY_DB=/tmp/uniforge_cra_brain.db` (zero repo mutation):

| Check | Exact Command | Exit Code | Current Result | Historical Result | Modifies Repo? |
| :--- | :--- | :---: | :--- | :--- | :---: |
| UI Designer Full Suite | `python -m pytest tests/ui_designer/ -q` | `0` | **86 passed** (`4.71s`) | 86 passed | No |
| Combined Compatibility & Smoke | `python -m pytest tests/test_design_engine.py tests/ui_designer/ tests/test_genesis.py tests/test_cli_smoke.py -q` | `0` | **98 passed** (`8.53s`) | 98 passed | No |
| Ruff Lint | `ruff check src/uniforge/ui_designer tests/ui_designer` | `0` | **All checks passed!** | All checks passed | No |
| Dependency DAG | `python -c "from uniforge.doctor import check_dependency_dag; print(check_dependency_dag())"` | `0` | **0 cycles across 9 packages** | 0 cycles | No |
| UniForge Doctor | `uniforge doctor` | `0` | **17/17 pillars healthy** | 17/17 healthy | No |
| Legacy `test_phase2_integration.py` | `python -m pytest tests/test_phase2_integration.py -q` | `1` | **2 failed** (`1.86s`, `task_engine.py:458`) | 2 failed (pre-existing) | No |
| Pre-Commit Constitutional Gate | *(Historical from `c80a58e` commit)* | `0` | *Not re-run (read-only)* | 322/322 skills passed | N/A |
