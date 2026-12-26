# P1 Risk and Deviation Register

## 1. Deviations & Terminology Corrections Applied
- **`C1` (`NOT_APPLICABLE`):** Standardized on `LayerStatus.NOT_APPLICABLE` across models, contracts, and tests; `N_A` is not used.
- **`C2` (`UniExec` Skips):** Baseline `18` skipped live cgroup tests in `uniexec` are explicitly preserved and never reported as executed.
- **`C3` (`P2`/`P3` Parallelism):** `P2` and `P3` both depend on `P1`; `P4` requires both `P2` and `P3`.
- **`C4` (No Premature Pillar Integration):** External pillar adapters (`UniVerify`, `UniGov`, `UniMemory`, `UniExec`, `UniBus`, `UniWatch`, `UniSkill`, `Triad`, `Deliberation`, `UniReview`) are omitted in P1 (`PLANNED`).

## 2. Residual P1 Risks
- **R-P1-01 (Optional YAML Absence):** If `PyYAML` is absent in a stripped environment, `from_yaml` / `to_yaml` raise explicit `RuntimeError` and `DesignerStatus.yaml_available` reports `False` (fail-closed, never silently simulated).
- **R-P1-02 (`uniforge unireview` on Submodules):** Running `unireview` on `src/uniforge/ui_designer` with `--test-cmd "python -m pytest tests/ui_designer/ -q"` still flags per-file `NO_TESTS_CAP_8.0` heuristics on individual files lacking matching `test_<module>.py` filenames, with `0` real code findings.
