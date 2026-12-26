# UniForge 3.0 — Pillar Ownership & Dependency Matrix

**Architectural Rule (`UF-3.0-SAB-01` & `Gate 3`):**  
- **11 Sovereign Pillars** under `packages/*` form a **strict acyclic DAG (`0` Tarjan SCC cycles)**.
- **Zero `uniforge` imports** allowed inside `packages/*/src/`.
- **Max `4` cross-pillar imports** per package (`unigov` and `uniskill` are at the `4/4` ceiling).
- Cross-pillar orchestration, `UMP-01` mesh adapters, and external product bridges live in `src/uniforge/` and `integrations/`.

---

## 1. Pillar Ownership & Observed Coupling Matrix

| # | Pillar (`packages/<p>`) | `src/` Files | LOC | Test Files | Observed Cross-Pillar Imports (`src/`) | Coupling Budget (`<=4`) | Primary UF-3.0 Ownership |
| :-: | :--- | :---: | :---: | :---: | :--- | :---: | :--- |
| 1 | `unibus` | 12 | 2,648 | 9 | `[]` (`0`) | `0 / 4` | UDS IPC, topic bus, leases, blackboard |
| 2 | `ui_designer` | 117 | 20,287 | 41 | `[]` (`0`) | `0 / 4` | UI/UX IR, Compose compiler, visual QA |
| 3 | `unitie` | 11 | 1,396 | 3 | `[]` (`0`) | `0 / 4` | Git history lineage, AST current state, EMA forecast, what-if sim |
| 4 | `uniexec` | 23 | 5,310 | 25 | `['unibus']` (`1`) | `1 / 4` | Bubblewrap/cgroup v2 sandbox, broker, workspace I/O gateway |
| 5 | `unimemory` | 98 | 25,449 | 45 | `['unibus']` (`1`) | `1 / 4` | 5-tier memory, UPIS isolation, `.og` ObjectGraph, **Project Digital Twin** |
| 6 | `univerify` | 41 | 7,378 | 17 | `['unibus', 'uniexec']` (`2`) | `2 / 4` | Z3 SMT prover, Law-000 gatekeeper, **Evidence Assurance Gate** |
| 7 | `councils` | 17 | 2,301 | 4 | `['unibus', 'uniexec', 'univerify']` (`3`) | `3 / 4` | 5 Living Councils, AST/taint specialists, **DecisionRecord (`advisory_only=True`)** |
| 8 | `unireview` | 8 | 1,836 | 4 | `['councils', 'uniexec', 'univerify']` (`3`) | `3 / 4` | Multi-dimensional code review, diff blast radius, remediation |
| 9 | `uniwatch` | 8 | 1,294 | 7 | `['unibus', 'unimemory', 'univerify']` (`3`) | `3 / 4` | Inotify filesystem watcher, AST sentinel |
| 10 | `unigov` | 103 | 31,438 | 39 | `['unibus', 'uniexec', 'uniskill', 'univerify']` (`4`) | `4 / 4` (**AT CEILING**) | Task DAG, **17-state `TaskState` FSM**, **UF-3.0 `IC-01..IC-06` contracts**, Cedar/approvals |
| 11 | `uniskill` | 41 | 9,473 | 20 | `['unibus', 'uniexec', 'unimemory', 'univerify']` (`4`) | `4 / 4` (**AT CEILING**) | Skill routing, economizer, **Skill Qualification Gate** |

**Composition & Integration Layers (Above the 11 Pillars):**
- `src/uniforge/` (`58` files, `14,563` LOC, `68` root tests): CLI, `doctor.py`, `composition.py`, `mesh/` (`UMP-01`), `genesis.py`, `spec_architect.py`, `evidence_rag.py`, `android_engine.py`, `web_audit.py`.
- `integrations/unidesign/` (UF-3.0): External product bridge connecting `products/unidesign/` tokens with `packages/ui_designer/` without adding any cycle or modifying `packages/*`.

---

## 2. Acyclic Layering Diagram

```mermaid
flowchart TD
    L0["unibus / ui_designer / unitie"] --> L1["uniexec / unimemory"]
    L1 --> L2["univerify / uniwatch"]
    L2 --> L3["councils / uniskill / unigov"]
    L3 --> L4["unireview"]
    L4 --> L5["src/uniforge & integrations/"]
```

---

## 3. Integration Contract (`IC-01..IC-06`) Ownership Boundaries

| Contract ID | Producer / Owner | Consumer(s) | Boundary Invariant |
| :--- | :--- | :--- | :--- |
| **IC-01** | `unigov` (`uf3_contracts.py`) | `src/uniforge`, `councils`, `uniexec` | Task lifecycle transitions fail closed; `VERIFYING` cannot skip `AWAITING_ACCEPTANCE` to `COMPLETED`. |
| **IC-02** | `unigov` (`uf3_contracts.py`) | `councils`, `src/uniforge/planner.py` | `PlanContract` binds explicit revision ID, scope, and verification criteria before execution. |
| **IC-03** | `univerify` (`assurance_gate.py`) | `unigov`, `unireview`, `src/uniforge` | `EvidenceContract` / `EvidenceAssuranceGate` enforces `EvidenceKind` and rejects stale/unattributed evidence. |
| **IC-04** | `councils` (`decision_record.py`) | `unigov`, `src/uniforge` | `DecisionRecord` carries `advisory_only=True`, alternatives, trade-offs, dissent, and evidence refs. |
| **IC-05** | `unimemory` (`digital_twin/`) | `unigov`, `uniwatch`, `unitie`, `src/uniforge` | `DigitalTwinScanner` reports `FreshnessState`; `UNKNOWN` is never promoted to verified. |
| **IC-06** | `uniskill` (`skill_qualification.py`) | `unigov`, `src/uniforge/skill_runtime.py` | `SkillCandidate` starts `UNTRUSTED` and requires provenance + regression evidence before promotion. |
