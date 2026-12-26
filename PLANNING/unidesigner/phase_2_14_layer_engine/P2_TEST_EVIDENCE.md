# P2 Test Evidence

| Command | Passed | Failed | Skipped | Exit Code |
| :--- | :---: | :---: | :---: | :---: |
| `python -m pytest tests/ui_designer/ -q` | 48 | 0 | 0 | 0 |
| `python -m pytest tests/test_design_engine.py tests/ui_designer/ tests/test_genesis.py tests/test_cli_smoke.py -q` | 60 | 0 | 0 | 0 |
| `ruff check src/uniforge/ui_designer tests/ui_designer` | All checks passed | 0 | 0 | 0 |
| `python -c "from uniforge.ui_designer.architecture.layers import list_canonical_layers; print('LAYERS:', len(list_canonical_layers()))"` | `LAYERS: 14` | 0 | 0 | 0 |
| `uniforge ui --help` / `uniforge ui audit --help` / `uniforge design --help` | Verified | 0 | 0 | 0 |
| `python -c "from uniforge.doctor import check_dependency_dag; r = check_dependency_dag(); assert r['passed']"` | 9 packages, 0 cycles | 0 | 0 | 0 |
