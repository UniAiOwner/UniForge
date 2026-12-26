# UniForge 2.0 Repository Baseline (`WS-01`)

**Audit Baseline:**
- **Repository Root:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge`
- **Branch:** `master` (tracking `v2/master` -> `https://github.com/UniAiOwner/UniForge-2.0.git`)
- **HEAD Commit:** `924e8f3` (`refactor(monorepo): eliminate suppressions and silent except blocks (Repo UQI 9.43/10)`)
- **Pre-Existing Uncommitted User Changes (Preserved):**
  - `packages/unigov/src/unigov/cli.py` (41 lines changed)
  - `packages/unigov/src/unigov/sentinel.py` (36 lines changed)

---

## 1. Directory & Package Topology

```text
UniForge/
├── pyproject.toml                 # Root package `uniforge` v1.0.0 (Python >=3.11)
├── Makefile                       # install / doctor / test / status targets
├── .github/workflows/
│   ├── monorepo-ci.yml            # CI: DAG gate + root pytest + 9 package pytests
│   └── uniexec-2.0.yml
├── src/uniforge/                  # 20 core engines + cli.py + __init__.py (8,549 LOC total)
├── packages/                      # 9 sovereign pillar sub-packages
│   ├── unibus/                    # IPC & Unix Domain Socket blackboard
│   ├── uniexec/                   # Sandboxed execution & CapabilityBroker
│   ├── unigov/                    # Governance, Task DAG, Screen Studio, invariants
│   ├── unimemory/                 # 5-tier memory, UPIS project intelligence
│   ├── uniskill/                  # Skill discovery, routing & token economizer
│   ├── univerify/                 # Static analysis, invariants, Z3 prover, Gatekeeper
│   ├── uniwatch/                  # Inotify watcher & syntax watchdog
│   ├── triad/                     # Sovereign Triad (Python + Kotlin + Security)
│   └── deliberation/              # Frontal lobe councils & MCTS planner
├── tests/                         # 26 root test files
└── PLANNING/                      # Architecture specs, UI_ANATOMY_BIBLE.md, UPIS & UniReview reports
```

---

## 2. Core Package (`src/uniforge/`) Inventory

| File | LOC | Primary Role |
| :--- | :---: | :--- |
| `src/uniforge/__init__.py` | 9 | Package marker |
| `src/uniforge/composition.py` | 52 | `Option B` Integration Root (`UniExec <-> UniVerify` bridge) |
| `src/uniforge/workspace.py` | 125 | Workspace initialization & `.unigov` directory setup |
| `src/uniforge/soak_observer.py` | 146 | UPIS Phase 9 Stage 5 soak observer |
| `src/uniforge/skill_runtime.py` | 197 | Live runtime adapters wiring `UniSkill` ports |
| `src/uniforge/unireview_remediate.py` | 213 | `UR-04` approval-controlled remediation & `UR-05` re-review |
| `src/uniforge/synthesizer.py` | 238 | Multi-repo AST analysis & deduplication |
| `src/uniforge/activator.py` | 250 | 1-phrase autonomous project activation |
| `src/uniforge/review_engine.py` | 268 | 1–10 code review & auto-fix loop |
| `src/uniforge/repo_manager.py` | 318 | GitHub pre-push secret guard & `.gitignore` hardener |
| `src/uniforge/invention_engine.py` | 322 | Live arXiv/OpenAlex research & invention specs |
| `src/uniforge/planner.py` | 323 | Architectural roadmap & Task DAG synthesis |
| `src/uniforge/resume.py` | 336 | Durable checkpoint & auto-resume engine |
| `src/uniforge/doctor.py` | 381 | 17-point diagnostic & `check_dependency_dag()` gate |
| `src/uniforge/spec_architect.py` | 555 | Deep engineering spec designer & depth auditor |
| `src/uniforge/unireview.py` | 586 | `UR-01..UR-03` 10-dimension UQI & quality gate |
| `src/uniforge/task_engine.py` | 610 | Graph-driven task planner, DAG manager & wave implementor |
| `src/uniforge/android_engine.py` | 681 | Android toolchain, Gradle parser, compliance & ADB QA |
| `src/uniforge/genesis.py` | 764 | Vision-to-Blueprint & project skeleton generator |
| `src/uniforge/design_engine.py` | 814 | Context-driven UI/UX compiler, WCAG math & learner |
| `src/uniforge/cli.py` | 1361 | Master Typer CLI entrypoint (`uniforge = "uniforge.cli:app"`) |

---

## 3. Configuration, Dependencies & CI/CD

- **Build & Runtime (`pyproject.toml`):**
  - Core deps: `typer>=0.9.0`, `rich>=13.0.0`, `pydantic>=2.0.0`, `unibus>=2026.1.0`, `unigov>=0.9.4`, `unimemory>=2026.1.0`, `univerify>=2026.1.0`, `uniwatch>=2026.1.0`.
  - Optional `[all]`: `uniexec>=2.0.0`, `uniskill>=2026.1.0`, `sovereign-triad>=2026.1.0`, `deliberation>=2026.1.0`.
  - Pytest config: `addopts = ["--import-mode=importlib"]`.
- **CI Pipeline (`.github/workflows/monorepo-ci.yml`):**
  1. Editable install of all 9 `packages/*` + `.[all]` + `pytest ruff`.
  2. **Architecture & Dependency DAG Gate:** runs `check_packages_integrity()` and `check_dependency_dag()` from `uniforge.doctor` (`doctor.py:98,186`).
  3. Root test suite: `python -m pytest tests/ -q`.
  4. All 9 package test suites (`unibus` runs with `-W error::pytest.PytestUnraisableExceptionWarning -W error::ResourceWarning`).

---

## 4. Architectural Conventions & Extension Points

1. **Composition Root Pattern (`src/uniforge/composition.py`):** Cross-package wiring happens in `src/uniforge/` rather than importing `UniVerify` directly inside `UniExec` (preserving a strict acyclic package DAG).
2. **Lazy CLI Imports (`src/uniforge/cli.py`):** Subcommands import heavy engines inside command handlers (e.g., `cli.py:1190,1209,1234,1253`), keeping CLI startup fast.
3. **Pydantic Models:** All structured reports and contracts use `pydantic.BaseModel` (`pydantic>=2.0.0`).
4. **Workspace State Isolation:** Project-local governance lives in `.unigov/` (`state.db`, `design_knowledge.json`), while `UNICORTEX_BRAIN_MEMORY_DB` overrides the global memory DB path for isolated testing.
5. **Architectural Coupling Observation:** UI capabilities are currently split across three places:
   - `src/uniforge/design_engine.py` (tokens, archetypes, WCAG math, starter UI generation)
   - `packages/unigov/src/unigov/screen_renderer.py` & `screen_intel.py` (Screen Studio HTML5/Playwright rendering, Roborazzi/Paparazzi setup, Compose AST blueprint extraction)
   - `src/uniforge/android_engine.py` (Android 15/16 compliance scan, Gradle runner, ADB `uiautomator` XML bounds audit).
   Unifying these under **UniUiDesigner** (without duplicating `UniVerify`/`UniReview`/`UniExec`) is the primary architectural opportunity.
