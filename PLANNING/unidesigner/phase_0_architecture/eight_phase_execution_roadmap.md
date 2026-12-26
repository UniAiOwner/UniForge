# Eight-Phase Execution Roadmap (`WS-08`)

**Governance Rule:** One phase = one master execution prompt (`P0` through `P7`). No phase may be split into disconnected prompts, and no phase may advance without passing its Exit Gate.

---

## 1. Phase-by-Phase Execution Blueprint

### P0 — Repository Intelligence & Architecture Freeze *(Current Phase)*
- **Objectives:** Audit baseline, `DesignEngine`, 9 pillars + `UniReview`; freeze 14-layer spec, UDC, module structure, DAG, quality constitution, ADRs, and risks.
- **Scope:** Read-only code inspection + `PLANNING/unidesigner/phase_0_architecture/` docs.
- **Non-Scope:** Any edit to `src/`, `packages/`, `tests/`, `pyproject.toml`, or `.github/`.
- **Exit Gate:** All 10 workstreams complete, zero production code modified, `PASS` / `CONDITIONAL PASS`.

### P1 — Core Foundation & Compatibility
- **Objectives:** Create `src/uniforge/ui_designer/` package skeleton, `UniUiDesigner` canonical entrypoint, `UniDesignContract (UDC)` v1.0 schema/validator, `uniforge ui` CLI shell, and `DesignEngine` backward-compatible facade.
- **Prerequisites:** `P0` PASS.
- **File Ownership:** `src/uniforge/ui_designer/{__init__.py,cli.py,core/*,design_system/color_engine.py}`, `src/uniforge/design_engine.py` (thin compatibility facade), `src/uniforge/cli.py` (mount `ui_app`), `tests/ui_designer/test_contracts.py`.
- **Tests:** Unit (`UDC` schema validation, unknown-field rejection, `contrast_ratio`/`ensure_contrast`), Integration (`cli.py` `uniforge design` + `uniforge ui --help`), Adversarial (malformed UDC, invalid hex colors, version mismatch).
- **Exit Gate:** `tests/test_design_engine.py` (`5/5`) + new `tests/ui_designer/test_contracts.py` green; `check_dependency_dag()` 0 cycles.

### P2 — 14-Layer UI Engineering Engine
- **Objectives:** Implement canonical `L01..L14` registry, applicability rules (`NOT_APPLICABLE` with justification), evidence-backed static audit (`PASS/WARN/FAIL/N_A/UNVERIFIED`), and `uniforge ui audit --14-layer`.
- **Prerequisites:** `P1` PASS.
- **File Ownership:** `src/uniforge/ui_designer/architecture/layers.py`, `src/uniforge/ui_designer/verification/{layer_audit.py,accessibility.py}`, `src/uniforge/ui_designer/artifacts/audit_report.py`, `tests/ui_designer/test_14_layers.py`.
- **Tests:** Unit (each L01–L14 rule & applicability exclusion), Integration (`uniforge ui audit --14-layer --json`), Adversarial (false-positive resistance on non-UI files, static checks never claiming `runtime=PASS`).
- **Exit Gate:** All 14 layers auditable with file/line evidence and `UNVERIFIED` distinction preserved.

### P3 — Design Intelligence & Learning Engine
- **Objectives:** Implement the 6 Plane-A engines (`product_context`, `research`, `design_learning`, `visual_reference`, `composition`, `evolution`), 4-tier W3C DTCG tokens, and provenance-gated `UniMemory` sync.
- **Prerequisites:** `P1` PASS (`P2` layer tags recommended).
- **File Ownership:** `src/uniforge/ui_designer/intelligence/*`, `src/uniforge/ui_designer/design_system/{token_engine.py,typography_engine.py,component_registry.py}`, `tests/ui_designer/test_intelligence.py`.
- **Tests:** Unit (context classification, DTCG schema, pattern deduplication), Integration (`uniforge ui analyze|design-system generate|learn|knowledge`), Adversarial (prompt-injection HTML strings, untrusted URL rejection, offline deterministic fallback).
- **Exit Gate:** Reproducible DTCG tokens + UDC generation offline and online without unverified knowledge pollution.

### P4 — Production Android Compose Compiler
- **Objectives:** Upgrade Android code emission from 1 starter screen to UDC-driven multi-screen Jetpack Compose (`Theme`, `ComponentCompiler`, `ScreenGenerator`, `OsShell`), adaptive layouts, Navigation, MVI screen states, and `L01..L13` compliance.
- **Prerequisites:** `P2` PASS and `P3` PASS.
- **File Ownership:** `src/uniforge/ui_designer/architecture/{navigation.py,screen_states.py,adaptive_layout.py}`, `src/uniforge/ui_designer/android/*`, `tests/ui_designer/test_android_compiler.py`.
- **Tests:** Unit (theme/component/screen emission), Integration (`uniforge ui generate --platform android` + `AndroidEngine.check_compliance()`), Adversarial (RTL + `2.0x` font scale + `FLAG_SECURE` sensitive screen + process death `SavedStateHandle`).
- **Exit Gate:** Generated Compose passes `AndroidEngine` compliance and compiles cleanly when Android SDK/Gradle is present.

### P5 — Visual QA & Runtime Verification
- **Objectives:** Wire `Screen Studio` (`unigov.screen_renderer`), Roborazzi/Paparazzi snapshot verification, `AndroidEngine` ADB `uiautomator` bounds audit, and performance/recomposition checks (`L14`).
- **Prerequisites:** `P2` PASS and `P4` PASS.
- **File Ownership:** `src/uniforge/ui_designer/verification/{visual_qa.py,performance.py}`, `src/uniforge/ui_designer/adapters/{unigov_adapter.py,android_adapter.py}`, `tests/ui_designer/test_visual_qa.py`.
- **Tests:** Unit (snapshot diffing, `UNVERIFIED` when emulator/ADB absent), Integration (`uniforge ui verify`), Adversarial (pixel-diff regression detection, `<48dp` XML bound failure).
- **Exit Gate:** Reproducible visual diff & runtime evidence pipeline with honest `UNVERIFIED` reporting when device runtime is unavailable.

### P6 — UniForge Ecosystem Integration
- **Objectives:** Complete `adapters/` for `UniGov`, `UniSkill`, `UniMemory`, `UniVerify`, `UniExec`, `UniBus`, `UniWatch`, `Sovereign Triad`, `Deliberation`, and `UniReview`; update `genesis.py` to use `UniUiDesigner` via clean contract.
- **Prerequisites:** `P4` PASS and `P5` PASS.
- **File Ownership:** `src/uniforge/ui_designer/adapters/*`, `src/uniforge/ui_designer/artifacts/design_package.py`, `src/uniforge/genesis.py` (delegation update), `tests/ui_designer/test_pillar_adapters.py`.
- **Tests:** Unit (each adapter contract), Integration (`uniforge test` + `uniforge doctor` + `check_dependency_dag()`), Adversarial (sandboxed fetch failure in `UniExec`, `UniBus` socket cleanup under resource-warning checks).
- **Exit Gate:** All 10 pillars interoperate with 0 circular dependencies and 0 ownership duplication.

### P7 — Adversarial Hardening & Final Certification
- **Objectives:** Run adversarial security/reliability campaign, validate against the 3 target product contexts (`UniRetail`, `UniMed`, `UniForge`), run `uniforge unireview .`, finalize CLI docs (`uniforge ui certify`), and issue evidence-based production readiness verdict.
- **Prerequisites:** `P6` PASS.
- **File Ownership:** `tests/ui_designer/test_adversarial_certification.py`, `PLANNING/unidesigner/P7_CERTIFICATION_REPORT.md`, CLI help/docs.
- **Exit Gate:** `uniforge test` all green, `uniforge doctor` 17/17 PASS, `uniforge unireview` zero `CRITICAL/HIGH`, 3 target validations documented.

---

## 2. Target CLI Hierarchy (`Section 5`)

- **Preserved Legacy Group (`uniforge design`):** `generate`, `audit`, `learn`, `knowledge` remain operational and delegate to `UniUiDesigner` via `DesignEngine` facade.
- **New Canonical Group (`uniforge ui`):**
  - `uniforge ui audit --14-layer`
  - `uniforge ui analyze`
  - `uniforge ui design-system generate`
  - `uniforge ui generate --platform android`
  - `uniforge ui knowledge`
  - `uniforge ui learn`
  - `uniforge ui verify`
  - `uniforge ui certify`

---

## 3. Target Product Validation Strategy (`Section 6` — Read-Only Reference)

| Target App | Domain & Constraints | Key Layers | Representative Screens | Validation Scenarios |
| :--- | :--- | :--- | :--- | :--- |
| **UniRetail** | Offline-first Retail POS, high-frequency billing, cash/UPI, GST receipts | `L02`, `L03` (`tnum`), `L04`, `L05`, `L08`, `L09` (`48dp` thumb zone), `L11` (scanner/printer), `L13` | `BillingPOS`, `InventoryDashboard`, `CustomerKhata`, `DaySummary` | Rapid item tap bounds, offline bill queue state, phone vs tablet split-pane |
| **UniMed** | Pharmacy ERP, batch/FEFO, expiry alerts, schedule drugs, sensitive data | `L02`, `L03`, `L07`, `L08`, `L11` (GS1 DataMatrix), `L12` (`FLAG_SECURE`/destructive confirm), `L13` | `DispenseCart`, `BatchExpiryList`, `PurchaseBillEntry` | Batch/expiry contrast, scanner permission denial, `2.0x` font scaling |
| **UniForge** | Developer tooling, technical dashboards, DAG/review telemetry | `L02` (`HIGH_CONTRAST_CLI`/workspace), `L04`, `L05` (expanded), `L06`, `L08`, `L14` | `SuiteDashboard`, `ReviewInspector`, `TaskDagView` | Dense data table overflow, keyboard navigation, dark/light token parity |
