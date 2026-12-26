# UF-TIE-00 — Capability, Ownership & Gap Audit Report

> **Audit Baseline:** `master` @ `8af1b9f` (`UniForge 2.0`, `v2.0.0`)  
> **Codebase Telemetry (`uniforge evolve awareness`):** `516` modules | `277` test files | `116,983` LOC | `Tarjan SCC Cycles: 0` | `Untested High-Blast (>=3): 0`  
> **Status:** `UF-TIE-00 COMPLETE` — Ready for `UF-TIE-01` (Incubation ADR & Contract Design). Zero `packages/unitie/` code created.

---

## 1. Reconciled Baseline & Documentation Parity (`M1-AUDIT-02`)

1. **`PILLAR_QUALIFICATION_GATES.md`:** Reconciled `Section 1` vs `Section 3` — candidate domains incubate inside an ADR-authorized `research/<candidate>/` directory or an existing pillar while keeping `src/uniforge/` strictly as the composition & CLI shell.
2. **`PLANNING/upis/UPIS_MASTER_ARCHITECTURE_V1.md`:** Reconciled stale `status: PROPOSED` header to `CERTIFIED_AND_FROZEN (Phase 10 Complete)`. UPIS v1.0 remains frozen; UniTIE is not UPIS Phase 11.
3. **`README.md` & Hierarchical Docs:** 10 packages unified (`councils` replaces legacy `triad`/`deliberation`), `59/59` directory READMEs verified by `uniforge evolve docs --strict` (`0` broken links).
4. **Live Verification Baseline:** `uniforge doctor` `20/20 PASS`, `UniVerify C4-AC-03` `15/15 PASS`, `UniExec` live `cgroup v2` `213 passed`, full monorepo sweep (`--ignore=packages/unigov/tests/integration`) `1,636 passed, 0 skipped`.

---

## 2. Live 10-Package Dependency DAG & UniTIE Placement (`M1-AUDIT-01`)

| Topological Tier | Packages | Internal Dependencies |
| :--- | :--- | :--- |
| **Tier 0 (Leaf)** | `unimemory`, `unibus`, `univerify`, `uniskill`, `uniexec`, `ui_designer` | `0` internal package deps |
| **Tier 1** | `councils` (`3`), `uniwatch` (`3`) | Only Tier-0 packages |
| **Tier 2** | `unireview` (`3`), `unigov` (`6`) | Tier-0 + Tier-1 packages |
| **Tier 3 (Shell)** | `src/uniforge/` (`composition.py`, `mesh/`, `cli_subapps/`, `self_awareness.py`, `repo_anatomy.py`) | Composition root above all 10 packages |

### Coupling & Incubation Rule for UniTIE
- **Incubation (`UF-TIE-01` → `UF-TIE-07`):** Lives strictly in `research/unitie/` (isolated from `packages/*` and `src/uniforge/`), authorized via explicit ADR in `M2-ARCH-01`.
- **Promotion (`UF-TIE-08` -> `packages/unitie/`, Tier 1):** Allowed **only** after Workflow A + B pass Rule-of-Three. Uses at most **4 Tier-0 dependencies**: `{unimemory, unibus, univerify, ui_designer}`. All `unigov`, `uniwatch`, `unireview`, `uniexec`, and `councils` interactions must use typed `Protocol` ports injected from `src/uniforge/composition.py` + versioned `UniBus` events (`0` headroom left in the `<= 4` cross-pillar import cap).

---

## 3. Module-by-Module Ownership Matrix (`Reuse` vs `Extend` vs `New`)

| Capability Area | Existing Implementation (Verified Symbols) | Disposition | Exact Gap / Action Needed |
| :--- | :--- | :--- | :--- |
| **Bi-Temporal Knowledge & Provenance** | `unimemory`: `db.py`, `models.py` (`project_sources`, `project_knowledge` with `valid_from/to`, `tx_from/to`), `global_provenance.py`, `UpisEventEnvelope` | **REUSE (Read-Only)** | Consume via read-only ports; never write directly into frozen UPIS v1.0 tables |
| **Temporal Graph & Anti-Leakage** | `unimemory.graph_intelligence.temporal`: `TemporalEvent`, `TemporalDataset`, `verify_no_future_leakage`, `reconstruct_historical_graph`, `TemporalRuleReasoner` | **REUSE + EXTEND** | Extend beyond synthetic edges to real Git commit + AST + UI revision timelines |
| **AST, Drift & Governance** | `unigov`: `ast_graph.py`, `cartography.py`, `drift.py`, `evolution.py`; `src/uniforge/self_awareness.py` (`tarjan_scc_cycles`, `ModuleProfile`, `transitive_blast_radius`) | **REUSE** | Expose snapshot deltas & SCC metrics through typed `Protocol` ports |
| **External Git History Ingestion** | `src/uniforge/repo_anatomy.py:75` (`git clone --depth 1`) | **EXTEND** | Replace hardcoded `--depth 1` with configurable `--filter=blob:none` (blobless partial clone) + bounded window + explicit partial-coverage flag |
| **File & Doc Observation** | `packages/uniwatch/src/uniwatch/config.py:9-19`, `sentinel.py:130-156` | **EXTEND** | Add `.ts/.tsx/.js/.md` extensions and emit general `watch.file_mutated` events on `UniBus` |
| **UI / Visual Design History** | `ui_designer/intelligence/evolution.py` (`DesignEvolutionEngine`, RAM-only), `visual_intelligence/regression.py` (`16-char` SHA-256) | **EXTEND** | Persist proposals/history, upgrade hashes to full 64-char SHA-256, and emit `UniBus` events into `TemporalEvidenceLedger` |
| **Quality, Verification & Sandbox** | `unireview`, `univerify` (`ArtifactIdentity`, `EvidenceManifest`), `uniexec`, `councils` | **REUSE (Ports)** | Wire deliberation, formal proof checks, and non-mutating scenario test runs via `composition.py` |
| **Derived Evolution & Forecasting** | *Not implemented* (`TemporalEvidenceLedger`, `ArtifactRef`, `ForecastOutcome`) | **NEW (`research/unitie/`)** | Build derived `.uniforge/unitie.db` with content-addressed deltas, `last_indexed_commit_sha` watermark, `git log --follow` rename lineage, secret/PII scrubbing, and calibrated `Brier/MAE/80%` baselines |

---

## 4. Mandatory Proof Workflows (`Rule of Three`) & Exit Criteria

1. **Workflow A — `UniForge` Self-Evolution Proof:**
   - Reconstruct historical snapshots across `UniForge-2.0-offline` commits using `git log --follow` + `self_awareness.py` metrics + `UPIS` decisions.
   - Forecast short/medium-horizon coupling/churn/test-fragility signals against naive persistence baselines (`MAE` & `80%` coverage).
   - Record predicted vs actual outcomes in `ForecastOutcome` with `0` future-leakage violations (`verify_no_future_leakage`).
2. **Workflow B — `UiDesigner`-to-Code Evolution Proof:**
   - Correlate `UiDesigner` token/screen changes with code/API/test commits in a real `UiDesigner`-backed app (`ArtifactRef` with 64-char SHA-256).
   - Detect documented/design vs implemented drift and run non-mutating what-if impact scenarios.
   - Verify predicted impact against actual `pytest`/Gradle outcomes and calibration records.

---

## 5. Immediate Next Gate (`M2-ARCH-01` / `UF-TIE-01`)

Do **not** create `packages/unitie/` yet. Next step is **`M2-ARCH-01`**: author the formal Incubation ADR fixing `research/unitie/`, `ArtifactRef` rename/lineage schema, `.uniforge/unitie.db` retention/secret-scrubbing policy, and the 4 Tier-0 dependency contracts before writing prototype code.
