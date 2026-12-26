# Cross-Pillar Integration Audit (`WS-03`)

**Audit Scope:** All 9 existing sub-packages under `packages/` plus `UniReview` (`src/uniforge/unireview.py`, `unireview_remediate.py`) and `Screen Studio` (`packages/unigov/src/unigov/screen_renderer.py`, `screen_intel.py`).

---

## 1. Existing Nine Pillars & UniReview Audit

| Pillar / Engine | Location & Public Entrypoints | Owned Responsibility | Current Invocation Pattern | Known Limitations |
| :--- | :--- | :--- | :--- | :--- |
| **1. UniGov** | `packages/unigov/src/unigov/` (`db.py`, `state_machine.py`, `screen_renderer.py`, `screen_intel.py`, `adr.py`) | Project governance, `.unigov/state.db` task DAG, approvals, ADRs, Screen Studio | `from unigov.db import get_db`; `from unigov.screen_renderer import render_screen_image, verify_screen_snapshots` | `screen_renderer.py` currently lives inside `unigov` rather than UI layer; keep rendering engine there or expose via adapter without breaking `unigov` tests. |
| **2. UniSkill** | `packages/uniskill/src/uniskill/` (`discovery.py`, `economizer.py`, `ecosystem.py`) | Specialist skill discovery, routing, lifecycle state, token economizing | `from uniskill.ecosystem import ...` via `src/uniforge/skill_runtime.py` | Skill metadata is text/markdown-driven; needs UI specialist skill tags mapped to L01–L14. |
| **3. UniMemory** | `packages/unimemory/src/unimemory/` (`engine.py`: `UniMemoryEngine`, `get_engine`; `project_intelligence/`: UPIS) | 5-tier cognitive memory, FTS5 recall, bi-temporal KG, UPIS impact/trace | `from unimemory.engine import get_engine`; `uniforge upis ...` | `design_engine.py:376` only performs best-effort writes; lacks structured UDC/pattern provenance schema. |
| **4. UniVerify** | `packages/univerify/src/univerify/` (`gatekeeper.py`: `Gatekeeper`, `invariants.py`, `z3_prover.py`, `artifact_scorer.py`) | Formal invariants, Law-000 guards, Z3 proofs, code gatekeeping | `from univerify.gatekeeper import Gatekeeper`; `from univerify.invariants import strip_code_comments` | `LayeredStaticAnalyzer` (`unireview.py:21`) handles static Python/Kotlin rules; does not yet validate UDC YAML/JSON contracts. |
| **5. UniExec** | `packages/uniexec/src/uniexec/` (`engine.py`: `UniExecEngine`, `broker.py`: `CapabilityBroker`) | Policy-governed isolated execution (`bwrap` sandbox), RPC host actions | `from uniexec.adapters import build_uniforge_host_actions` via `composition.py` | Requires `composition.py` (`Option B` root) to bridge to `UniVerify`; no Android Gradle/Playwright capability policy defined yet. |
| **6. UniBus** | `packages/unibus/src/unibus/` (`bus.py`: `UniBus`, `uds.py`: `UDSServer`, `publish_uds_sync`) | Real-time Unix Domain Socket IPC & blackboard event bus | `from unibus import UniBus` (`soak_observer.py:22`) | Strict warning/resource-closure CI gate; any UI event publisher must close sockets cleanly. |
| **7. UniWatch** | `packages/uniwatch/src/uniwatch/` (`engine.py`: `UniWatchEngine`, `watcher.py`: `WatcherLoop`) | Linux inotify file sentinel & AST syntax watchdog | `from uniwatch import UniWatchEngine, audit_file` | Watches syntax; does not yet emit UI drift events when `.kt` screens diverge from UDC. |
| **8. Sovereign Triad** | `packages/triad/sovereign_triad/` (`triad_orchestrator.py`: `SovereignTriadOrchestrator`, `kotlin_specialist.py`, `security_specialist.py`) | Multi-specialist code review (Python, Kotlin, AppSec) | `from sovereign_triad import SovereignTriadOrchestrator` | Review-only council; must receive generated Compose + UDC context via adapter, not own UI generation. |
| **9. Deliberation Engine** | `packages/deliberation/` (`frontal_lobe.py`: `UniCortexFrontalLobe`, `mcts_planner.py`, `sovereign_councils.py`) | Multi-council trade-off deliberation & MCTS planning | `from deliberation import UniCortexFrontalLobe, MCTSPlanner` | High-latency deliberative loop; invoke only for conflicting UI/UX architecture trade-offs, not routine token generation. |
| **UniReview (Core)** | `src/uniforge/unireview.py`, `unireview_remediate.py` | 10-dimension UQI scoring (`UR-01..UR-05`), `NO_TESTS_CAP_8.0`, remediation | `uniforge unireview <target> --json` | Enforces `>=9.5` UQI + 0 CRITICAL/HIGH gate; independent of `UniUiDesigner` aesthetic scoring. |

---

## 2. UniUiDesigner Integration Boundaries (10th Pillar Ownership)

**Non-Duplication Law:** `UniUiDesigner` owns **design intelligence, UDC authoring, 14-layer UI specification, and UI code emission**. It delegates verification, execution, memory, events, and governance through thin `adapters/` inside `src/uniforge/ui_designer/adapters/` (or `src/uniforge/composition.py`) so `packages/*` remain strictly acyclic (`check_dependency_dag()`).

| Partner Pillar | Data / Control Flow Across Boundary | Direction |
| :--- | :--- | :--- |
| **UniGov** | `UniUiDesigner` registers design tasks & UDC approval requests; `UniGov` controls state transitions & approvals. `Screen Studio` is consumed via `ScreenStudioAdapter`. | Bidirectional (governed) |
| **UniSkill** | Queries UI/Compose/Accessibility skills by L01–L14 layer tag. | `UniUiDesigner -> UniSkill` |
| **UniMemory / UPIS** | Reads/writes versioned `DesignPatternCard` & verified UDC episodes with provenance metadata; queries UPIS impact before screen refactoring. | Bidirectional (provenance-gated) |
| **UniVerify** | Sends UDC invariants & generated UI artifacts to `UniVerify.Gatekeeper` for Law-000 / Z3 / touch-bound contract checks. | `UniUiDesigner -> UniVerify` |
| **UniExec** | Executes untrusted HTML parsing, Gradle compilation, or Playwright/Roborazzi renders inside sandboxed `UniExec` sessions. | `UniUiDesigner -> UniExec` |
| **UniBus** | Publishes `ui.spec.generated`, `ui.audit.completed`, `ui.drift.detected` events. | `UniUiDesigner -> UniBus` |
| **UniWatch** | Notifies `UniUiDesigner` when UI files (`.kt`, `design_tokens.json`, `*.udc.yaml`) change on disk. | `UniWatch -> UniUiDesigner` |
| **Sovereign Triad** | Reviews generated Kotlin Compose + AppSec (L12 `FLAG_SECURE`, biometrics) before certification. | `UniUiDesigner -> Triad` |
| **Deliberation Engine** | Evaluates trade-offs (e.g., Navigation Rail vs Bottom Bar, offline sync UX) when context conflicts arise. | `UniUiDesigner -> Deliberation` |
| **UniReview** | Independently scores generated Python/UI artifacts (`UR-01..UR-05`) and enforces remediation approval gates. | Independent Gate |
