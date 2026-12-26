# `src/uniforge` — Core Orchestrator & Integration Layer

`uniforge` is the top-level CLI, composition root, and reactive mesh layer binding the 11 monorepo packages (`councils`, `ui_designer`, `unibus`, `uniexec`, `unigov`, `unimemory`, `unireview`, `uniskill`, `unitie`, `univerify`, `uniwatch`) into a single local-first engineering workbench.

## Architecture & Sub-Modules

- [`cli_subapps/`](cli_subapps/README.md) — Modular Typer sub-commands extracted from `cli.py` (`android`, `rag`, `repo`, `spec`, `evolve`, planning/runtime, review/screen).
- [`mesh/`](mesh/README.md) — UniForge Mesh Protocol (`UMP-01`): 2-way reactive pillar coordination, revision tracking, and `UniBus` adapters.
- [`ui_designer/`](ui_designer/README.md) — Backward-compatibility re-export shim forwarding `uniforge.ui_designer` to standalone `packages/ui_designer`.

## Core Modules

| Area | Modules | Primary Exports & Responsibilities |
| :--- | :--- | :--- |
| **CLI & Activation** | `cli.py`, `activator.py`, `workspace.py`, `doctor.py` | Master `uniforge` CLI (`activate`, `auto-build`, `doctor`, `status`, `test`), 20-pillar diagnostics (`discover_packages`, `check_dependency_dag`, `check_flagship_engines`), workspace & git-hook setup |
| **Composition & Bridges** | `composition.py`, `skill_runtime.py`, `mcp_bridge.py`, `uniacf_bridge.py`, `memory_routing.py` | Cross-pillar wiring (`wire_execution_memory_bridge`, `wire_execution_verification_bridge`, `verify_code_gate_with_univerify`), live `UniSkill` ports, MCP/UniACF bridges |
| **Self-Awareness & Docs** | `self_awareness.py`, `docs_audit.py`, `change_tracker.py`, `soak_observer.py` | AST dependency graph, Tarjan SCC cycle detector (`tarjan_scc_cycles`), blast-radius profiler (`inspect_self_architecture`), ranked `generate_upgrade_suggestions`, hierarchical `audit_repository_docs` |
| **Vision, Spec & Auto-Build** | `genesis.py`, `genesis_models.py`, `genesis_scaffold.py`, `spec_architect.py`, `spec_architect_blueprints.py`, `spec_architect_models.py`, `spec_architect_templates.py` | `VisionGenesisArchitect` & `SpecArchitect` stack blueprints (`python`, `nextjs`, `android`), file-graph auditing, and runnable starter + `pytest` code generation |
| **Planning & Execution** | `planner.py`, `task_engine.py`, `task_engine_models.py`, `task_engine_runtime.py`, `resume.py`, `scheduler.py` | `SovereignRoadmapPlanner`, `TaskEngine` DAG board, stale-task reclamation, durable checkpoints (`analyze_and_resume`), persistent schedule runner |
| **Quality, Android & Web** | `android_engine.py`, `android_engine_adb.py`, `android_engine_models.py`, `web_audit.py`, `design_engine.py`, `design_engine_learning.py`, `design_engine_models.py`, `kotlin_wiring.py`, `firebase_audit.py` | Android SDK/Gradle error parser + UIAutomator ADB QA, Next.js/SSR HTML auditor, WCAG contrast + `DesignEngine` pattern learner, Kotlin vertical wiring extractor, Firebase parity audit |
| **RAG, Research & Synthesis** | `evidence_rag.py`, `repo_anatomy.py`, `repo_manager.py`, `invention_engine.py`, `synthesizer.py`, `dialogue_orchestrator.py`, `sqlite_utils.py` | Secret-redacting `EvidenceIntelligenceEngine`, repo anatomy dissector, pre-push secret/bloat guard (`GitHubRepoManager`), multi-repo AST `MultiRepoSynthesizer`, shared WAL SQLite helpers |
| **Compat Shims** | `review_engine.py`, `unireview.py`, `unireview_remediate.py` | Backward-compatible re-exports to standalone `packages/unireview` |

## Honest Boundaries & Operational Notes

- **DAG Direction:** `src/uniforge` sits *above* the 11 `packages/*` packages; packages never import `uniforge` back, preserving strict acyclic package dependencies (`0` cycles verified by `uniforge doctor`).
- **Environment-Gated Checks:** `android_engine_adb.py` and full Gradle/ADB QA require Android SDK + connected ADB device/emulator; `web_audit.py` browser checks require Playwright when headless browser rendering is enabled; `evidence_rag.py` / `invention_engine.py` degrade to deterministic local heuristics when optional LLM/network endpoints are absent.

## Verification

- Root & core suite: `pytest -q tests/`
- Self-awareness & docs gate: `uniforge evolve awareness --no-persist` and `uniforge evolve docs --strict`
