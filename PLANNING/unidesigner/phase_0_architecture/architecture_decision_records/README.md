# Architecture Decision Records (`AD-01` – `AD-12`)

### AD-01 — Pillar Identity
- **Options:** (A) Expand `src/uniforge/design_engine.py` in place; (B) Establish `UniUiDesigner` as independent 10th Core Pillar under `src/uniforge/ui_designer/` with legacy facade.
- **Pros/Cons:** (A) has zero migration cost initially but deepens a 38 KB monolith and couples intelligence, rendering, and auditing. (B) enforces clean Plane A/B/C boundaries and acyclic dependencies at the cost of a compatibility facade.
- **Chosen:** **Option B** — Independent canonical pillar `UniUiDesigner` (`src/uniforge/ui_designer/`).
- **Reason:** Prevents monolith bloat and cleanly separates design intelligence from verification and governance.

### AD-02 — Legacy Compatibility
- **Options:** (A) Hard cutover deleting `DesignEngine`; (B) Keep `src/uniforge/design_engine.py` as a thin facade exporting `DesignEngine`, `DesignLearningEngine`, `contrast_ratio`, `ensure_contrast`, and keep `uniforge design` CLI commands.
- **Chosen:** **Option B** — Preserve public APIs and `uniforge design` CLI alongside `uniforge ui`.
- **Reason:** Zero breakage for `genesis.py:380`, `cli.py:1190`, and `tests/test_design_engine.py`.

### AD-03 — Contract-First Architecture (`UDC`)
- **Options:** (A) Ad-hoc Python dicts passed between modules; (B) Versioned Pydantic/YAML `UniDesignContract (UDC)` as single source of truth.
- **Chosen:** **Option B** — Contract-first `UDC` v1.0.
- **Reason:** Enables `UniUiDesigner`, `ComposeCompiler`, `UniVerify`, `UniReview`, and `UniGov` to share one validated schema.

### AD-04 — 14-Layer Audit Strategy
- **Options:** (A) Purely declarative checklist; (B) Purely executable Python checks; (C) Hybrid: declarative layer registry (`L01..L14`) + executable static/runtime evaluators emitting evidence records.
- **Chosen:** **Option C** — Hybrid declarative + executable engine with `PASS/WARN/FAIL/NOT_APPLICABLE/UNVERIFIED`.
- **Reason:** Declarative metadata documents scope/acceptance, while executable evaluators produce file/line evidence.

### AD-05 — Design Intelligence Determinism Boundary
- **Options:** (A) LLM-only generation; (B) Deterministic-first core + optional research/VLM enhancement.
- **Chosen:** **Option B** — Context classification fallback, WCAG contrast healing, DTCG validation, and 14-layer checks MUST be 100% deterministic and offline-capable; external research/VLM is additive only.
- **Reason:** Guarantees reproducible builds and zero offline failures.

### AD-06 — Visual Reference Analysis
- **Options:** (A) Claim full multimodal VLM understanding immediately; (B) Grounded deterministic layout/palette extraction (`ScreenIntelligenceScanner` + PIL/color analysis) with pluggable VLM adapter when available.
- **Chosen:** **Option B** — No unverified multimodal claims; deterministic baseline first, optional VLM adapter in P3/P5.

### AD-07 — Android Compose Generation
- **Options:** (A) Freeform LLM-emitted Kotlin strings; (B) UDC-driven structured Kotlin/Compose compilers (`ThemeGenerator`, `ComponentCompiler`, `ScreenGenerator`, `OsShell`) checked by `AndroidEngine`.
- **Chosen:** **Option B** — Template/AST-structured Compose compiler backed by UDC contracts.
- **Reason:** Prevents syntax errors and enforces `WindowInsets`, `48.dp`, `tnum`, and `UiState` invariants.

### AD-08 — Design Knowledge & `UniMemory`
- **Options:** (A) Auto-save every scraped webpage into `UniMemory`; (B) Provenance-gated ingestion (`source_url`, `trust_tier`, `approval_status`) via `UniMemoryAdapter`.
- **Chosen:** **Option B** — Provenance-gated storage.
- **Reason:** Protects cognitive memory from noisy or injected web content.

### AD-09 — Verification Ownership
- **Chosen:** `UniUiDesigner` owns UI/UX & 14-layer domain audits; `UniVerify` owns formal invariants & Law-000 gatekeeping; `UniReview` owns independent UQI code scoring (`UR-01..UR-05`).
- **Reason:** Eliminates duplicate verifiers and self-grading bias.

### AD-10 — Execution & Governance (`UniExec` & `UniGov`)
- **Chosen:** `UniExec` executes untrusted fetches, Gradle builds, and Playwright renders in sandboxed sessions; `UniGov` owns task DAG state and UDC/remediation approvals; `Screen Studio` stays in `unigov.screen_renderer` accessed via `ScreenStudioAdapter`.

### AD-11 — Multi-Platform Expansion
- **Chosen:** Android-first compilers in P4, while `UDC` (`target.platform`) and `design_system/token_engine.py` remain platform-agnostic so existing Web (`design-tokens.css`, TSX) and Python CLI (`ui_theme.py`) emitters can expand post-P7 without breaking Android depth.

### AD-12 — Production Certification Evidence
- **Chosen:** Certification requires passing `uniforge test`, `uniforge doctor` (17/17), `check_dependency_dag()` (0 cycles), `uniforge unireview` (0 CRITICAL/HIGH), adversarial tests, and target validation on `UniRetail`, `UniMed`, and `UniForge` with explicit `UNVERIFIED` reporting where hardware/ADB is absent.
