# UniSkill Known Issues Baseline (Phase 0.2 -> WS-01 Targets)

| ID | Module | Confirmed Defect |
| :--- | :--- | :--- |
| P1-001..003 | `cli.py` | `doctor_cmd()` reads `parity.get("drift", [])` instead of `mismatches` + `missing_in_targets`, masking real drift. `audit()` and `sync()` do not exit non-zero on failure. |
| P1-004..005 | `linter.py` | `lint_skill_content()` unpacks `check_vehicle_metaphor_invariant()` as `(line_no, line_text, term)` instead of `(line_no, term, line_snippet)`, corrupting diagnostic `name`. |
| P1-006..008 | `elevate.py` | Forces `final_score = max(final_score, 100.0)` and returns `"final_score": 100.0`; injects generic Kotlin placeholder stub; writes before validation; ignores `sync_ok` and swallows SQLite errors. |
| P1-009..011 | `runner.py` | No path confinement on `scripts_dir / script_name` (`../` traversal possible); uses direct unsandboxed `subprocess.run()` without a UniExec fail-closed boundary. |
| P1-012..014 | `sync.py` | `sync_skill_to_all_environments()` runs `shutil.rmtree(target_dir)` before `shutil.copytree()`, risking destructive data loss if copy fails; no post-copy SHA-256 verification or rollback. |
| P1-015..016 | `economizer.py` | Uses `chars // 4` heuristic without explicit estimation disclaimer / methodology metadata or boundary tests. |
