# UniUiDesigner 1.0 Target Architecture (`WS-05`)

**Pillar Identity:** UniForge 2.0 Core Pillar #10 (`UniUiDesigner`)  
**Scope:** Sovereign UI/UX Intelligence & Engineering System (`Design -> Engineer -> Verify -> Evolve`)

---

## 1. Three-Plane Architecture

```text
+-------------------------------------------------------------------+
| PLANE A: DESIGN INTELLIGENCE (6 Engines)                          |
|  1. Product & User Context   4. Visual Reference Intelligence     |
|  2. Design Research & Learn  5. Design Composition Engine         |
|  3. Design System Intel      6. Design Evolution Engine           |
+---------------------------------+---------------------------------+
                                  | Emits versioned UDC + Specs
                                  v
+---------------------------------+---------------------------------+
| PLANE B: UI ENGINEERING (Canonical 14-Layer System)               |
|  L01..L14 Rules Registry | Compose Compiler | Adaptive & State    |
+---------------------------------+---------------------------------+
                                  | Produces Artifacts + Evidence
                                  v
+---------------------------------+---------------------------------+
| PLANE C: VERIFICATION & EVOLUTION (Independent + Integrated)      |
|  14-Layer Audit | UDC Checks -> UniVerify | UniExec | UniReview   |
|  Visual QA (Screen Studio / Roborazzi) -> Controlled Evolution    |
+-------------------------------------------------------------------+
```

---

## 2. Six Intelligence Engines (Plane A) — Detailed Contracts

| Engine | Responsibilities | Inputs | Outputs | Failure Modes & Mitigations |
| :--- | :--- | :--- | :--- | :--- |
| **1. Product & User Context Engine** | Classify domain (`POS`, `Pharmacy`, `Fintech`, `Workspace`, `CLI`), user personas, workflows, offline & hardware constraints | Vision prompt, repo manifest, UPIS context | `ProductContext` (domain, workflows, device matrix, applicable L01–L14) | *Ambiguous prompt:* Fall back to deterministic `LINEAR_MINIMAL_WORKSPACE` + ask/record assumption in UDC. |
| **2. Design Research & Learning Engine** | Ingest trusted design docs (`CURATED_DESIGN_FEEDS` + offline baselines), enforce provenance, store reusable `DesignPatternCard` | Curated URLs, local docs, offline seed library | Versioned `DesignPatternCard[]` with `source_url`, `trust_tier`, `license` | *Untrusted HTML / injection:* Parse inside `UniExec` sandbox; strip scripts/instructions; never auto-trust arbitrary URLs. |
| **3. Design System Intelligence Engine** | Compile 4-tier W3C DTCG tokens, WCAG-healed light/dark palettes, typography scale, motion specs, component tokens | `ProductContext`, learned `DesignPatternCard[]` | `DesignSystemSpec` + `design_tokens.json` (versioned DTCG) | *Low contrast:* Deterministic `ensure_contrast()` auto-heals to `>=4.5:1` and logs warning. |
| **4. Visual Reference Intelligence Engine** | Extract layout hierarchy, spacing, color tokens, and component roles from approved reference screenshots/layouts | PNG/SVG references, `ScreenBlueprint` (`screen_intel.py`) | `VisualReferenceProfile` (layout zones, palette, density) | *No VLM available:* Deterministic PIL/histogram/layout-zone fallback + `ScreenIntelligenceScanner` AST extraction; never fabricate multimodal claims. |
| **5. Design Composition Engine** | Synthesize multi-screen topology, navigation graph, state contracts, and per-screen `UniDesign Contract (UDC)` | `ProductContext`, `DesignSystemSpec`, `VisualReferenceProfile` | Complete `UDC` bundle (`*.udc.yaml` / JSON) | *Missing state:* Enforce mandatory `loading`, `content`, `empty`, `error` baseline in UDC validator. |
| **6. Design Evolution Engine** | Convert verified Visual QA diffs, user feedback, and approved remediations into updated pattern weights & ADRs | Verified `AuditReport`, `UniMemory` episodes, human approvals | Approved pattern updates & ADR proposals | *Unverified drift:* Require `UniGov` approval + passing tests before promoting new pattern to `UniMemory`. |

---

## 3. Plane B (UI Engineering) & Plane C (Verification & Evolution)

- **Plane B (`architecture/` + `android/`):** Translates UDC specs into deterministic 14-layer requirements and stack-native code (`ComposeCompiler`, `ThemeGenerator`, `ScreenGenerator`, plus secondary `Web`/`CLI` emitters).
- **Plane C (`verification/` + `adapters/`):**
  - Runs 14-layer static & token audits locally (`PASS/WARN/FAIL/N_A/UNVERIFIED`).
  - Delegates formal UDC invariant checks to `UniVerify`, isolated Gradle/Playwright execution to `UniExec`, independent code scoring to `UniReview`, and visual snapshot rendering/diffing to `Screen Studio` (`unigov.screen_renderer`).
  - **Abstraction Check:** Separating Plane A/B/C avoids bloating `design_engine.py` while preventing circular imports via `adapters/`. No extra proxy layers are introduced between Plane B compilers and `UDC` models.
