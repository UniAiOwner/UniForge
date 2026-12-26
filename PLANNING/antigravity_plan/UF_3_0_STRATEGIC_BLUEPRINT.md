# UniForge 3.0 — Strategic Blueprint (`UF-3.0-P0`)

**Document ID:** `UF-3.0-STRATEGIC-BLUEPRINT`  
**Architectural Boundary Lock:** `UF-3.0-SAB-01` (**11 Pillars + `src/uniforge` Composition Shell — Zero 12th Pillar**)  
**Baseline Repository:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge 3.0`  
**Observed Codebase Baseline:** `537` Python source files (`123,373` LOC) across `11` packages (`packages/*`) and `src/uniforge/`, plus `282` test files (`214` package tests + `68` root tests).

---

## 1. Purpose & Core Thesis

UniForge 3.0 evolves UniForge 2.0 from a local-first autonomous engineering workbench into a **contract-governed, evidence-assured, twin-aware autonomous engineering operating system**. Rather than expanding the package count, UniForge 3.0 deepens architectural rigor inside the existing **11 sovereign pillars** (`councils`, `ui_designer`, `unibus`, `uniexec`, `unigov`, `unimemory`, `unireview`, `uniskill`, `unitie`, `univerify`, `uniwatch`) and the `src/uniforge/` composition shell.

---

## 2. `UF-3.0-SAB-01` — Sovereign Architecture Boundary Invariants

1. **Zero 12th Pillar Rule:** No new `packages/<name>/` package is created for UniForge 3.0. All new capabilities live inside existing orthogonal pillars (`unigov`, `unimemory`, `univerify`, `councils`, `uniskill`, `ui_designer`, etc.) or in `integrations/` / `src/uniforge/`.
2. **Strict Acyclic Package DAG (`Gate 3`):** Zero `from uniforge` or `import uniforge` inside any `packages/*/src/` module (`tests/test_pillar_gates.py::test_gate3_zero_uniforge_imports_in_pillar_sources`).
3. **Cross-Pillar Coupling Cap (`<= 4`):** Every package in `packages/*` imports at most `4` sibling packages (`unigov` and `uniskill` are currently at `4`; new cross-pillar orchestration belongs in `src/uniforge/` or `integrations/`).
4. **Fail-Closed Verification & Human Authority:**
   - Technical verification (`VERIFYING`) is strictly separated from human acceptance (`AWAITING_ACCEPTANCE -> COMPLETED`).
   - Council deliberations (`councils`) are strictly `advisory_only=True` and never bypass `unigov` authorization or `univerify` assurance gates.
   - `UNKNOWN` or `STALE` twin/evidence states never pass as `VERIFIED`.

---

## 3. Self-Decided Architectural Choices: Adopted Now vs. Deferred

### 3.1 Adopted Now (Phase 0 & Phase 1 Scope)

| Decision ID | Capability / Choice | Target Pillar / Location | Rationale |
| :--- | :--- | :--- | :--- |
| **DEC-01** | **17-State `TaskState` FSM & `IntegrationContract` (`IC-01..IC-06`)** | `packages/unigov/src/unigov/uf3_contracts.py` | Upgrades legacy 10-state `TaskStatus` (`state_machine.py`) to enforce explicit `AWAITING_AUTHORIZATION`, `AWAITING_ACCEPTANCE`, `RECOVERY_REQUIRED`, `ROLLED_BACK`, and `EXPIRED` boundaries without breaking existing `unigov` coupling (`<= 4`). |
| **DEC-02** | **Evidence Assurance Gate (`EvidenceAssuranceGate`)** | `packages/univerify/src/univerify/assurance_gate.py` | Distinguishes `OBSERVATION`, `INFERENCE`, `ASSERTION`, and `INDEPENDENTLY_VERIFIED`; fails closed on missing/stale evidence or missing revision IDs. |
| **DEC-03** | **Advisory Deliberation & Decision Records** | `packages/councils/src/councils/decision_record.py` | Preserves alternatives, trade-offs, dissent, and evidence citations with `advisory_only=True` invariant. |
| **DEC-04** | **Project Digital Twin & Freshness Scanner** | `packages/unimemory/src/unimemory/digital_twin/` | Models 20 `EntityType`s, 6 `RelationType`s, and 5 `FreshnessState`s (`CURRENT_RECONCILED`..`UNKNOWN`) with incremental hash/deletion reconciliation and `.og` compatibility. |
| **DEC-05** | **Skill Qualification Gate (`UNTRUSTED` -> `READY_FOR_GOVERNANCE_PROMOTION`)** | `packages/uniskill/src/uniskill/skill_qualification.py` | Prevents unverified generated skills from entering active routing; enforces provenance, regression tests, rollback, and quarantine. |
| **DEC-06** | **External Product Bridge (`UniDesign`)** | `products/unidesign/` & `integrations/unidesign/` | Integrates `UniDesign` design tokens with `packages/ui_designer/` via an external `integrations/` bridge, keeping `packages/*` untouched and cycle-free. |
| **DEC-07** | **11-Package Doc Parity (`unitie` included)** | `src/uniforge/README.md`, `src/uniforge/mesh/README.md` | Eliminates `10` vs `11` package documentation drift across core orchestrator and `UMP-01` mesh docs. |

### 3.2 Explicitly Deferred (Phase 2+ / Out-of-Scope for P0–P1)

| Deferred Item | Reason for Deferral | Precondition to Revisit |
| :--- | :--- | :--- |
| **12th Pillar Package Creation** | Violates `UF-3.0-SAB-01` and `PILLAR_QUALIFICATION_GATES.md` Rule of Three. | Proven orthogonal domain across `>= 2` workflows with ADR sign-off. |
| **Windows Native Untrusted Execution Backend** | `uniexec` intentionally fails closed (`BLOCKED`) on `win32`; Linux Bubblewrap + cgroup v2 is canonical. | Dedicated Windows AppContainer/JobObject security review. |
| **Multi-Tenant Cloud SaaS Control Plane** | UniForge 3.0 remains local-first and single-operator sovereign. | Explicit security/IAM multi-tenancy architecture phase. |
| **Autonomous Constitutional Self-Modification** | `Law-000`, `Law ACC-001`, and Ed25519/Z3 gate invariants cannot be self-edited without human merge gate. | Never autonomous; human-signed release only. |
| **Full Monorepo Live-Cgroup E2E Benchmark Harness** | Requires dedicated Phase 2–3 orchestration wiring after `P1` contracts land. | Completion of `UF-3.0-P1` contract & twin deliverables. |

---

## 4. Target Phase Progression (`UF-3.0-P0` -> `UF-3.0-P3`)

```mermaid
flowchart TD
    P0["P0: Audit & Taxonomy"] --> P1["P1: Contracts, Twin & Gates"]
    P1 --> P2["P2: Mesh & CLI Wiring"]
    P2 --> P3["P3: E2E Verification"]
```

- **Phase 0 (`UF-3.0-P0`):** Doc drift closure (`unitie`), 16-area capability taxonomy, dependency matrix, gap register, and RAG/DAG/CAG/TODO master graph.
- **Phase 1 (`UF-3.0-P1`):** Core contracts (`unigov/uf3_contracts.py`), assurance gate (`univerify/assurance_gate.py`), decision records (`councils/decision_record.py`), digital twin (`unimemory/digital_twin/`), skill qualification (`uniskill/skill_qualification.py`), and `integrations/unidesign/`.
- **Phase 2 (`UF-3.0-P2`):** Wire `UMP-01` mesh adapters, `src/uniforge/composition.py`, and `uniforge doctor` behavioral checks to the new UF-3.0 contracts.
- **Phase 3 (`UF-3.0-P3`):** Full monorepo offline + live verification, `uniforge evolve docs --strict`, and release certification.
