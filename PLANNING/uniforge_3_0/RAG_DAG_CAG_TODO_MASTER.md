# UniForge 3.0 — RAG / DAG / CAG / TODO Master Graph

Machine-readable counterpart: [`RAG_DAG_CAG_TODO_MASTER.json`](RAG_DAG_CAG_TODO_MASTER.json).

---

## 1. Phase DAG (`UF-3.0-P0` -> `UF-3.0-P3`)

```mermaid
flowchart TD
    P0["P0: Audit & Taxonomy"] --> P1["P1: Contracts, Twin & Gates"]
    P1 --> P2["P2: Mesh & Doctor Wiring"]
    P2 --> P3["P3: Monorepo Certification"]
```

---

## 2. RAG Grounding Nodes

| RAG ID | Grounding Substrate | Pillar | Key Source Paths |
| :--- | :--- | :--- | :--- |
| **RAG-01** | UniMemory 5-Tier & UPIS Store | `unimemory` | `packages/unimemory/src/unimemory/engine.py`, `project_intelligence/engine.py` |
| **RAG-02** | ObjectGraph (`.og`) & Codebase VFS | `unimemory` | `packages/unimemory/src/unimemory/objectgraph/compiler.py`, `codebase_vfs.py` |
| **RAG-03** | Project Digital Twin Index | `unimemory` | `packages/unimemory/src/unimemory/digital_twin/scanner.py`, `models.py` |
| **RAG-04** | Evidence RAG & Temporal History | `unitie` / `src/uniforge` | `src/uniforge/evidence_rag.py`, `packages/unitie/src/unitie/history.py`, `current_state.py` |

---

## 3. CAG (Contract & Assurance Gates)

| Gate ID | Gate Name | Verification Suite | Enforced Invariant |
| :--- | :--- | :--- | :--- |
| **CAG-01** | Pillar Qualification Gates (`1–7`) | `tests/test_pillar_gates.py` | `11` pillars, `0` `uniforge` imports in `packages/*`, `<=4` cross-pillar imports, `0` cycles |
| **CAG-02** | Hierarchical Docs & Link Audit | `tests/test_docs_audit.py` | `100%` README coverage + zero broken relative links |
| **CAG-03** | UF-3.0 `TaskState` FSM & `IC-01..IC-06` | `packages/unigov/tests/test_uf3_contracts.py` | Fail-closed 17-state FSM; `VERIFYING` cannot skip `AWAITING_ACCEPTANCE` |
| **CAG-04** | Evidence Assurance Gate | `packages/univerify/tests/test_assurance_gate.py` | Fail-closed on missing/stale evidence or missing revision ID |
| **CAG-05** | Council Advisory Invariant | `packages/councils/tests/test_decision_record.py` | `DecisionRecord` preserves alternatives, trade-offs, dissent, `advisory_only=True` |
| **CAG-06** | Digital Twin Freshness Gate | `packages/unimemory/tests/test_digital_twin.py` | `UNKNOWN` never treated as verified; tracks hashes & deleted files |
| **CAG-07** | Skill Qualification Gate | `packages/uniskill/tests/test_skill_qualification.py` | Generated skills start `UNTRUSTED`; require provenance + regression tests |
| **CAG-08** | UniDesign Token Bridge Gate | `tests/test_unidesign_integration.py` | Connects `products/unidesign` tokens with `ui_designer` with `0` cycles |

---

## 4. Master TODO Execution Backlog

| TODO ID | Phase | Owner | Deliverable / Target Paths | Depends On | Status |
| :--- | :---: | :--- | :--- | :--- | :---: |
| **TODO-P0-01** | `UF-3.0-P0` | `uf3-auditor` | `src/uniforge/README.md`, `src/uniforge/mesh/README.md` (`unitie` 11-pkg parity) | — | **DONE** |
| **TODO-P0-02** | `UF-3.0-P0` | `uf3-auditor` | `PLANNING/uniforge_3_0/*` (`6` Phase 0 deliverables) | `TODO-P0-01` | **DONE** |
| **TODO-P1-01** | `UF-3.0-P1` | `uf3-contracts-core` | `packages/unigov/src/unigov/uf3_contracts.py` + `test_uf3_contracts.py` | `TODO-P0-02` | **IN_PROGRESS** |
| **TODO-P1-02** | `UF-3.0-P1` | `uf3-contracts-core` | `packages/univerify/src/univerify/assurance_gate.py` + `test_assurance_gate.py` | `TODO-P0-02` | **IN_PROGRESS** |
| **TODO-P1-03** | `UF-3.0-P1` | `uf3-contracts-core` | `packages/councils/src/councils/decision_record.py` + `test_decision_record.py` | `TODO-P0-02` | **IN_PROGRESS** |
| **TODO-P1-04** | `UF-3.0-P1` | `uf3-twin-learning` | `packages/unimemory/src/unimemory/digital_twin/` + `test_digital_twin.py` | `TODO-P0-02` | **IN_PROGRESS** |
| **TODO-P1-05** | `UF-3.0-P1` | `uf3-twin-learning` | `packages/uniskill/src/uniskill/skill_qualification.py` + `test_skill_qualification.py` | `TODO-P0-02` | **IN_PROGRESS** |
| **TODO-P1-06** | `UF-3.0-P1` | `uf3-unidesign-mig` | `products/unidesign/`, `integrations/unidesign/`, `tests/test_unidesign_integration.py`, `.gitignore` | `TODO-P0-02` | **IN_PROGRESS** |
| **TODO-P2-01** | `UF-3.0-P2` | `coordinator` | Wire `UniTIE` + UF-3.0 contracts into `src/uniforge/mesh/adapters.py`, `composition.py`, `doctor.py` | `TODO-P1-01..06` | **PLANNED** |
| **TODO-P3-01** | `UF-3.0-P3` | `coordinator` | Full monorepo test suite + `uniforge evolve docs --strict` + release certification | `TODO-P2-01` | **PLANNED** |
