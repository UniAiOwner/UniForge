# Existing `DesignEngine` Deep Audit (`WS-02`)

**Primary File:** `src/uniforge/design_engine.py` (`814` lines)  
**Test File:** `tests/test_design_engine.py` (`111` lines, `5` tests)  
**CLI Surface:** `src/uniforge/cli.py:1185-1262` (`uniforge design generate|audit|learn|knowledge`)  
**Upstream Caller:** `src/uniforge/genesis.py:376-401` (`suggest_ui_ux()`)

---

## 1. Capability Classification Matrix

| Capability | Status | Location & Symbol | Test Coverage | Limitations & Recommended Action |
| :--- | :---: | :--- | :--- | :--- |
| WCAG 2.2 Relative Luminance & Contrast Math | **IMPLEMENTED** | `design_engine.py:22-69` (`relative_luminance`, `contrast_ratio`, `ensure_contrast`) | `test_design_engine.py:17-23` | Works deterministically; auto-heals fg toward dark/light to hit `4.5:1`. **Preserve & move to `design_system/color_engine`**. |
| Keyword Archetype Selection (5 Presets) | **IMPLEMENTED** | `design_engine.py:459-471` (`select_archetype`), `ARCHETYPE_PRESETS` (`5` archetypes) | `test_design_engine.py:67` | Keyword matching only (`TACTILE_SHOP_POS`, `PHARMACY_PRECISION`, `FINTECH_LEDGER`, `LINEAR_MINIMAL_WORKSPACE`, `HIGH_CONTRAST_CLI`). **Extend** with semantic context engine in P3. |
| Light/Dark Color Tokens & `design_tokens.json` | **IMPLEMENTED** | `design_engine.py:84-112, 472-527, 748-778` | `test_design_engine.py:69` | Flat 9-color palette + basic typography/motion strings; not full 4-tier W3C DTCG schema with versioning. **Extend** in P3. |
| Spec Contrast & 48dp Audit (`audit_spec`) | **IMPLEMENTED** | `design_engine.py:528-547` (`audit_spec`) | `test_design_engine.py:68` | Checks 4 fg/bg pairs in light & dark + `min_touch_target_dp >= 48`. Missing color-blind, dynamic type, RTL, semantics checks. **Extend** into 14-Layer Engine in P2. |
| Repo Static UI Audit (`audit_repo_ui`) | **PARTIAL** | `design_engine.py:779-814` (`audit_repo_ui`) | `test_design_engine.py:92-102` | Regex/line scan for `Button` without `48.dp`, `Row` without `weight(1f)`, `.tsx` without `tabular-nums`; delegates to `unigov.screen_renderer` if available. Fragile string heuristics (`weight(1f)` not always desired). **Replace** with AST/evidence-backed L01–L14 checks in P2. |
| Android Compose Starter Generation | **PARTIAL** | `design_engine.py:548-693` (`_emit_android_files`, `_emit_android_screen`) | `test_design_engine.py:71-82` | Emits `Color.kt`, `Type.kt`, `Motion.kt`, `Theme.kt`, `HomeDashboard.kt` with `BoxWithConstraints`, `ModalBottomSheet`, `UiScreenState.Loading`. Starter template only—no navigation graph, ViewModel/MVI, Room state, or multi-screen compiler. **Extend/Replace** with P4 Compose Compiler. |
| Next.js / Web Starter Generation | **PARTIAL** | `design_engine.py:694-730` (`_emit_web_files`) | None dedicated | Emits `design-tokens.css` and `design-preview/page.tsx`. Keep as secondary target; defer deep web expansion to post-P4. |
| Python Rich CLI Theme Generation | **PARTIAL** | `design_engine.py:731-747` (`_emit_python_theme`) | None dedicated | Emits `ui_theme.py`. Keep for `HIGH_CONTRAST_CLI` compatibility. |
| Design Learning Engine | **PARTIAL** | `design_engine.py:316-450` (`DesignLearningEngine`) | `test_design_engine.py:26-46, 105-110` | Fetches HTML via `urllib`, extracts `#hex` colors & keyword rules, persists to `.unigov/design_knowledge.json`, seeds 2 offline baselines. No provenance verification, license tracking, or visual understanding. **Harden & Extend** in P3. |
| UniMemory Integration | **PARTIAL** | `design_engine.py:376-389` (`_sync_to_unimemory`) | Indirect only | Best-effort `unimemory.engine.get_engine()` write of pattern summary; no structured retrieval/versioning or UDC graph edges. **Formalize** in P3/P6. |
| Screen Studio Integration | **PARTIAL** | `design_engine.py:795-802` + `unigov/screen_renderer.py` | `test_design_engine.py:84-89` | `audit_repo_ui` calls `extract_screen_blueprint` + `build_screen_audit`; `screen_renderer.py` handles HTML5/Playwright/Roborazzi/Paparazzi. Keep rendering in `Screen Studio` adapter, govern via UDC in P5. |

---

## 2. Explicit Answers to the 10 Audit Questions

1. **What can `DesignEngine` genuinely do today?** Select one of 5 archetypes from keywords, auto-heal light/dark hex colors to `>=4.5:1` WCAG contrast, emit `design_tokens.json`, scaffold 5 starter Kotlin/Compose files (or CSS/TSX or Python theme), and run basic regex/token audits.
2. **What does it generate?** `design_tokens.json`, Android (`Color.kt`, `Type.kt`, `Motion.kt`, `Theme.kt`, `HomeDashboard.kt`), Web (`design-tokens.css`, `design-preview/page.tsx`), or Python (`ui_theme.py`).
3. **What can it verify?** 8 fg/bg contrast ratios (4 light + 4 dark), `min_touch_target_dp >= 48`, naive `.kt` regex checks (`48.dp` on `Button`, `weight(1f)` on `Row`), `.tsx` `tabular-nums`, and optional `unigov.screen_renderer.build_screen_audit`.
4. **What does `DesignLearningEngine` actually learn?** Hex color codes (`#[0-9A-Fa-f]{6}`) and keyword-matched rule strings from curated HTML docs (`CURATED_DESIGN_FEEDS`) plus 2 built-in offline baselines (`M3 Expressive`, `Liquid Glass / NeuGlass`), saved in `.unigov/design_knowledge.json`.
5. **Current integration with UniMemory?** One-way best-effort write in `_sync_to_unimemory` (`design_engine.py:376-389`). No bidirectional RAG query or provenance gate.
6. **What is missing for production-grade Android UI engineering?** Full 14-layer coverage (L01 splash/edge-to-edge, L05 `WindowInsets`/foldables, L06 Navigation 3/backstack, L08 `SavedStateHandle`/process death, L11 CameraX/hardware, L12 `FLAG_SECURE`/biometrics, L13 TalkBack/RTL/font scaling, L14 Macrobenchmark/Compose UI tests), UDC contracts, and real Gradle/runtime verification.
7. **Must be preserved?** `contrast_ratio`, `ensure_contrast`, `DesignEngine`, `DesignLearningEngine`, `DesignSystemSpec`, `DesignAuditReport`, `DesignGenerateResult` public signatures, `uniforge design` CLI commands, and `genesis.py:380` integration.
8. **Should be extended?** Token schema (to 4-tier versioned DTCG), archetype/context classification, Compose generation (from 1 starter screen to multi-screen UDC-driven compiler), and Screen Studio / `AndroidEngine` bridging.
9. **Should eventually be replaced?** Naive `Button`/`Row` string-regex checks in `audit_repo_ui` (replaced by AST/structured L01–L14 rules with applicability controls) and unverified raw HTML scraping (replaced by provenance-tracked research ingestion).
10. **Should remain independent?** `UniVerify` (formal Z3/invariant verification), `UniReview` (code UQI scoring), `UniExec` (sandboxed build/test execution), and `UniGov` (approvals/DAG).
