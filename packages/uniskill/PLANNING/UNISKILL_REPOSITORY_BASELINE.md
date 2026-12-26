# UniSkill Repository Baseline (Phase 0.1)

- **Repository:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge`
- **Working Branch:** `feature/uniskill-hardening` (branched from `master` at `1083db6`)
- **Protected Branch:** `master` (`1083db6` — Merge pull request #1 from `UniAiOwner/feature/unigov-2.1-hardening`)
- **Package Path:** `packages/uniskill`
- **Package Version (`pyproject.toml`):** `2026.1.0` (`requires-python >=3.11`)
- **Dependencies:** `typer>=0.12.0`, `rich>=13.7.0`, `pyyaml>=6.0`, `pydantic>=2.7.0`
- **CLI Entrypoint:** `uniskill = "uniskill.cli:app"`
- **CI Workflow:** `.github/workflows/monorepo-ci.yml`
  - Runs `uniforge.doctor.check_packages_integrity()` and `check_dependency_dag()`
  - Runs root `pytest tests/ -q` and all 9 package test suites including `packages/uniskill`
- **Baseline Test Run:** `pytest packages/uniskill/tests -v` -> `26 passed in 0.80s` (Python 3.14.10, pytest 9.2.0)
