# P8.2 Regression & Repository Integrity

| Check | Result |
| :--- | :--- |
| `tests/ui_designer/` | **91 passed in 5.97s** |
| Combined (`test_design_engine.py`, `tests/ui_designer/`, `test_genesis.py`, `test_cli_smoke.py`) | **103 passed in 9.97s** |
| `ruff check src/uniforge/ui_designer tests/ui_designer` | **All checks passed!** |
| `check_dependency_dag()` | **Strict acyclic DAG verified across 9 packages (0 cycles)** |
| `uniforge doctor` | **ALL 17 DIAGNOSTIC PILLARS PASSED** |

- **Protected Entries Preserved (Identical SHA-256):**
  - `packages/unigov/src/unigov/cli.py`: `ff8175e2cba9987acf5a1bf42591a678fbff3afaea53532587d32374f288df93`
  - `packages/unigov/src/unigov/sentinel.py`: `ea49993731a74a28441c4641c3c7d535cae706c52c15cf695f7cca0d8692a6ad`
  - `PLANNING/unidesigner/release_checkpoint/P0_P5_COMMIT_CERTIFICATION.md`: `ee78fefeced6548cda6b813ba2d0da8eb2289bad29e8396a81b9609baed91e3e`
