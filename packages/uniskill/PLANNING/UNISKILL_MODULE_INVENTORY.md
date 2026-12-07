# UniSkill Module Inventory (Phase 0.2)

Total source lines across `packages/uniskill/src/uniskill/`: **2,754 lines** across 15 files.

| Module | Lines | Primary Responsibility | Key Public Interfaces |
| :--- | :---: | :--- | :--- |
| `__init__.py` | 5 | Package identity | `__version__` |
| `registry.py` | 306 | Skill discovery, SQLite catalog & domain mapping | `list_skills`, `get_skill`, `get_catalog_stats`, `compute_file_sha256` |
| `router.py` | 110 | Task-to-skill BM25/token routing | `route_skills_for_task`, `tokenize`, `calculate_bm25_score` |
| `composer.py` | 133 | Multi-skill markdown composition | `compose_skills` |
| `economizer.py` | 164 | Blueprint & invariant extraction / compression | `economize_skill`, `extract_code_blueprints`, `extract_invariants_and_rules` |
| `evaluator.py` | 174 | Project stack inspection & skill compatibility | `evaluate_skill_for_project` |
| `invariants.py` | 185 | Frontmatter, syntax, Devanagari & metaphor checks | `validate_skill_file`, `parse_and_validate_frontmatter` |
| `linter.py` | 157 | Deprecation & constitutional lint rules | `lint_skill_content`, `scan_catalog_for_outdated_skills` |
| `forge.py` | 190 | New skill synthesis | `synthesize_new_skill` |
| `elevate.py` | 339 | Delta-gap audit & skill elevation | `audit_delta_gap`, `elevate_skill_to_100_percent` |
| `learner.py` | 100 | `dev_logs.txt` lesson distillation | `distill_lesson_into_skill`, `parse_latest_dev_log` |
| `sync.py` | 161 | Triple-environment SHA-256 parity sync | `audit_triple_env_parity`, `sync_skill_to_all_environments`, `sync_all_skills_across_environments` |
| `runner.py` | 82 | Skill `scripts/` discovery & execution | `list_skill_scripts`, `run_skill_script` |
| `upgrader.py` | 181 | Skill upgrade & sanitization | `upgrade_skill_file` |
| `cli.py` | 467 | Typer operational CLI (`uniskill`) | `status`, `index`, `sync`, `audit`, `eval`, `doctor`, `run`, `route`, etc. |

## Test Inventory (`packages/uniskill/tests/`)
10 test files (26 tests total): `test_composer.py`, `test_economizer.py`, `test_elevate.py`, `test_evaluator.py`, `test_forge.py`, `test_invariants.py`, `test_linter.py`, `test_registry.py`, `test_router_and_runner.py`, `test_sync.py`.
