# `src/uniforge/cli_subapps` — Modular CLI Command Groups

Splits Typer sub-commands out of [cli.py](../cli.py) to enforce `CODE_COMPACTNESS` (`< 550` LOC per module) and keep each command domain independently maintainable.

## Modules

| File | Command Group / Role | Primary Exports |
| :--- | :--- | :--- |
| `__init__.py` | Sub-app package marker | — |
| `evolve.py` | `uniforge evolve` (`awareness`, `suggest`, `list`, `show`, `approve`, `rollback`, `docs`) | `evolve_awareness_cmd`, `evolve_suggest_cmd`, `evolve_list_cmd`, `evolve_show_cmd`, `evolve_approve_cmd`, `evolve_rollback_cmd`, `evolve_docs_cmd` |
| `android_rag_design.py` | Android SDK/ADB QA & Evidence RAG CLI commands | `android_doctor`, `android_check`, `android_build`, `android_qa`, `android_screencap`, `android_release_check`, `rag_status_cmd`, `rag_index_cmd` |
| `repo_spec_task.py` | Pre-push repo hardening, git hooks, and SpecArchitect file-graph commands | `repo_audit_cmd`, `repo_harden_cmd`, `repo_push_cmd`, `repo_install_hooks_cmd`, `spec_audit_cmd`, `spec_scaffold_cmd`, `spec_plan_graph_cmd`, `spec_graph_audit_cmd` |
| `planning_and_runtime.py` | Vision, Genesis, Roadmap Planning, Research, Scheduler, Dialogue & Mesh registration | `register_planning_and_runtime` |
| `review_and_screen.py` | Screen preview/diff/verify, `UniReview`, audit, Kotlin wiring, handoff & resume registration | `register_review_and_screen` |

## Parent & Tests

- Parent orchestrator: [`../README.md`](../README.md)
- Verified by: `tests/test_cli.py`, `tests/test_evolve_awareness.py`, `tests/test_docs_audit.py`
