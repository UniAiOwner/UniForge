# P10 Test & Regression Report

| Check | Scope | Result |
| :--- | :--- | :--- |
| `pytest tests/ui_designer/ tests/test_design_engine.py tests/test_android_engine.py -q` | P1–P9 + P10 (`test_p10_design_adaptation.py`) + UniRetail + UniForge | **112 passed** |
| `ruff check src/uniforge/ui_designer tests/ui_designer` | Lint & imports | **All checks passed!** |
| `uniforge doctor` | 17 diagnostic pillars | **17/17 PASSED** |
| `RMX3998` Adaptive Checks | Portrait, Landscape (`NavigationRail`), `2.0x` Font, Dark Mode | **4/4 PASS, 0 FATAL/ANR** |
| Protected Files SHA-256 | `cli.py`, `sentinel.py`, `P0_P5_COMMIT_CERTIFICATION.md` | **Unchanged** |
