<div align="center">

<img src="assets/uniforge_banner.svg" alt="UniForge 2.0 — Sovereign Autonomous Engineering Workbench" width="100%"/>

*UniForge `v2.0.0` is a local-first autonomous engineering monorepo unifying task governance (`UniGov`), multi-tier codebase memory (`UniMemory`), Z3/Ed25519 verification (`UniVerify`), Linux Bubblewrap sandboxing (`UniExec`), inotify AST watching (`UniWatch`), surgical skill routing (`UniSkill`), UDS/SQLite mutex IPC (`UniBus`), specialist deliberation (`Councils`), automated code quality review (`UniReview`), Android/UI compilation (`UIDesigner`), and temporal evolution intelligence (`UniTIE`) under a single CLI and reactive mesh (`src/uniforge`).*

</div>

---

## Architecture Overview (`v2.0.0`)

```mermaid
flowchart TD
A["CLI & Mesh"] --> B["UniGov DAG"]
B --> C["UniSkill & Memory"]
C --> D["UniExec & Watch"]
D --> E["UniVerify Z3 + Ed25519"]
E --> F["Councils & Review"]
F --> G["UIDesigner & Release"]
```

- **Strict Acyclic Package DAG:** All 11 packages under `packages/*` form a strict DAG (`0` cycles); cross-pillar reactive coordination (`UMP-01`) lives above them in [`src/uniforge/mesh/`](src/uniforge/mesh/README.md).
- **Verified Codebase Metrics (`uniforge evolve awareness`):** `516` Python modules, `277` test files, `116,978` LOC, `Tarjan SCC Cycles: 0`, `Untested High-Blast (>=3): 0`.
- **Full-Suite & Diagnostics (`uniforge doctor`):** `20 / 20` pillars passing, `215 / 215` skills in `100%` SHA-256 parity, `UniVerify 2.0` (`C4-AC-03`) production Ed25519 attestation `15 / 15 PASS` (`APPROVED / PRODUCTION_READY`), and `1,636 passed, 0 skipped` across the monorepo suite (excluding `packages/unigov/tests/integration`) with live `cgroup v2` enabled (`213 passed` in `packages/uniexec/tests`).

---

## Core Orchestrator & Sub-Modules (`src/uniforge`)

| Component | Path | Responsibility & Links |
| :--- | :--- | :--- |
| **Core Orchestrator** | [`src/uniforge/README.md`](src/uniforge/README.md) | Master `uniforge` CLI, `activator`, `composition`, `doctor`, `self_awareness`, `docs_audit`, `genesis`, `spec_architect`, `task_engine`, `android_engine`, `web_audit`, `evidence_rag`, `synthesizer` |
| **CLI Sub-Apps** | [`src/uniforge/cli_subapps/README.md`](src/uniforge/cli_subapps/README.md) | Modular Typer command groups (`evolve`, `android_rag_design`, `repo_spec_task`, `planning_and_runtime`, `review_and_screen`) |
| **Reactive Mesh (`UMP-01`)** | [`src/uniforge/mesh/README.md`](src/uniforge/mesh/README.md) | `MeshDispatcher`, `MeshRevisionTracker`, idempotent SHA-256 event loop guard, and `UniBus` pillar adapters |
| **Compat Shim** | [`src/uniforge/ui_designer/README.md`](src/uniforge/ui_designer/README.md) | Backward-compatibility re-export forwarding `uniforge.ui_designer` to `packages/ui_designer` |

---

## All 11 Pillar Packages & Sub-Modules

| # | Pillar | Package README | Source Modules & Sub-Module READMEs |
| :-: | :--- | :--- | :--- |
| 1 | **UniGov** | [`packages/unigov/README.md`](packages/unigov/README.md) | [`unigov/`](packages/unigov/src/unigov/README.md), [`cli_commands/`](packages/unigov/src/unigov/cli_commands/README.md), [`antigravity_pm/`](packages/unigov/src/antigravity_pm/README.md) |
| 2 | **UniSkill** | [`packages/uniskill/README.md`](packages/uniskill/README.md) | [`uniskill/`](packages/uniskill/src/uniskill/README.md), [`contracts/`](packages/uniskill/src/uniskill/contracts/README.md) |
| 3 | **UniMemory** | [`packages/unimemory/README.md`](packages/unimemory/README.md) | [`unimemory/`](packages/unimemory/src/unimemory/README.md), [`graph_intelligence/`](packages/unimemory/src/unimemory/graph_intelligence/README.md) ([`engines/`](packages/unimemory/src/unimemory/graph_intelligence/engines/README.md), [`temporal/`](packages/unimemory/src/unimemory/graph_intelligence/temporal/README.md), [`projection/`](packages/unimemory/src/unimemory/graph_intelligence/projection/README.md), [`benchmarks/`](packages/unimemory/src/unimemory/graph_intelligence/benchmarks/README.md)), [`project_intelligence/`](packages/unimemory/src/unimemory/project_intelligence/README.md) |
| 4 | **UniVerify** | [`packages/univerify/README.md`](packages/univerify/README.md) | [`univerify/`](packages/univerify/src/univerify/README.md), [`analysis/`](packages/univerify/src/univerify/analysis/README.md), [`formal/`](packages/univerify/src/univerify/formal/README.md), [`execution/`](packages/univerify/src/univerify/execution/README.md), [`evidence/`](packages/univerify/src/univerify/evidence/README.md), [`decision/`](packages/univerify/src/univerify/decision/README.md), [`integrations/`](packages/univerify/src/univerify/integrations/README.md) |
| 5 | **UniExec** | [`packages/uniexec/README.md`](packages/uniexec/README.md) | [`uniexec/`](packages/uniexec/src/uniexec/README.md), [`platforms/`](packages/uniexec/src/uniexec/platforms/README.md) |
| 6 | **UniBus** | [`packages/unibus/README.md`](packages/unibus/README.md) | [`unibus/`](packages/unibus/src/unibus/README.md) |
| 7 | **UniWatch** | [`packages/uniwatch/README.md`](packages/uniwatch/README.md) | [`uniwatch/`](packages/uniwatch/src/uniwatch/README.md) |
| 8 | **Councils** | [`packages/councils/README.md`](packages/councils/README.md) | [`councils/`](packages/councils/src/councils/README.md), [`contracts/`](packages/councils/src/councils/contracts/README.md), [`deliberation/`](packages/councils/src/councils/deliberation/README.md), [`specialists/`](packages/councils/src/councils/specialists/README.md), [`verifier/`](packages/councils/src/councils/verifier/README.md) |
| 9 | **UniReview** | [`packages/unireview/README.md`](packages/unireview/README.md) | [`unireview/`](packages/unireview/src/unireview/README.md) |
| 10 | **UIDesigner** | [`packages/ui_designer/README.md`](packages/ui_designer/README.md) | [`ui_designer/`](packages/ui_designer/src/ui_designer/README.md), [`core/`](packages/ui_designer/src/ui_designer/core/README.md), [`architecture/`](packages/ui_designer/src/ui_designer/architecture/README.md), [`design_system/`](packages/ui_designer/src/ui_designer/design_system/README.md), [`design_intelligence/`](packages/ui_designer/src/ui_designer/design_intelligence/README.md), [`intelligence/`](packages/ui_designer/src/ui_designer/intelligence/README.md), [`autonomous/`](packages/ui_designer/src/ui_designer/autonomous/README.md), [`artifacts/`](packages/ui_designer/src/ui_designer/artifacts/README.md), [`verification/`](packages/ui_designer/src/ui_designer/verification/README.md), [`visual_intelligence/`](packages/ui_designer/src/ui_designer/visual_intelligence/README.md), [`visual_qa/`](packages/ui_designer/src/ui_designer/visual_qa/README.md), [`android/`](packages/ui_designer/src/ui_designer/android/README.md) ([`runtime/`](packages/ui_designer/src/ui_designer/android/runtime/README.md)), [`integrations/`](packages/ui_designer/src/ui_designer/integrations/README.md) ([`adapters/`](packages/ui_designer/src/ui_designer/integrations/adapters/README.md)) |
| 11 | **UniTIE** | [`packages/unitie/README.md`](packages/unitie/README.md) | [`unitie/`](packages/unitie/src/unitie/README.md) |

> **Pillar Qualification Gates:** Every pillar under `packages/<pillar>/` is governed by [PLANNING/PILLAR_QUALIFICATION_GATES.md](PLANNING/PILLAR_QUALIFICATION_GATES.md) and `tests/test_pillar_gates.py`.

---

## Quick Start & Key Workflows

```bash
# Activate governance, memory indexing, and baseline checks in any workspace
uniforge activate

# Run holistic 20-pillar diagnostics
uniforge doctor

# Use the same project workflow from Codex or Antigravity at the repository root
uniforge activate .
uniforge doctor --json

# Scaffold + generate runnable starter code & passing pytest tests from a vision prompt
uniforge auto-build "Build a CLI expense tracker" --target ./my_app

# Run AST self-awareness, Tarjan SCC cycle check, and ranked upgrade suggestions
uniforge evolve awareness --no-persist
uniforge evolve suggest

# Verify 100% hierarchical README coverage and zero broken links
uniforge evolve docs --strict
```

`unigov reconcile` runs deterministic, LLM-free candidate discovery by default. Pass `--provider` or `--model` to explicitly request a structured LLM audit; candidate-only results stay `PARTIAL` until semantic completion is verified.

---

## Honest Operational Boundaries & Environment Gates

- **Live cgroup v2 tests (`UniExec`):** `18` tests in `packages/uniexec/tests` are skipped unless `UNIEXEC_LIVE_CGROUP_PARENT` points to a delegated writable cgroup v2 subtree on Linux.
- **Android & Browser QA:** Live device UIAutomator/ADB QA (`src/uniforge/android_engine_adb.py`, `ui_designer/android/runtime/`) requires the Android SDK + a connected device/emulator; headless browser rendering audits (`src/uniforge/web_audit.py`) require Playwright when enabled.
- **Local-First Deterministic Fallbacks:** Optional external LLM/network providers degrade deterministically to local AST, heuristic, Z3 SMT, and rule-based pipelines rather than fabricating results.
- **Production Keys Outside Git:** The `UniVerify 2.0` (`C4-AC-03`) Ed25519 private key lives strictly on POSIX `~/.local/share/univerify/keys/univerify_prod_ed25519.pem` (`0o700`/`0o600`), never inside the repository.

---

## Mandatory Documentation Standard

Per [AGENTS.md](AGENTS.md), every feature, refactor, bug fix, or release gate change must update this root `README.md` alongside any affected pillar, module, or sub-module `README.md`, and pass `uniforge evolve docs --strict` before pushing.

---

## References

- [UNIFORGE_SYSTEM_CERTIFICATION.md](UNIFORGE_SYSTEM_CERTIFICATION.md)
- [UV-C5 Independent Release Audit](packages/univerify/PLANNING/UV_C5_INDEPENDENT_RELEASE_AUDIT.md)
- [docs/index.md](docs/index.md) · [docs/unidesigner/overview.md](docs/unidesigner/overview.md)
- [CHANGELOG.md](CHANGELOG.md) · [dev_logs.txt](dev_logs.txt)
