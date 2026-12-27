# UniForge 3.0 — Master Plan: UniDesign + UniUI Reusable UI Ecosystem (Hardened)

**Vision (Founder Shoeb Ahmad):** Build one complete, style-reactive UI ecosystem (**UniDesign** = Brain/Compiler/QA + **UniUI** = Pre-built Multi-Platform Component & Organism Kit) so we **never have to redesign UI from scratch** for any new app (`UniRetail`, `UniMed`, Web, Desktop), and every new project **explicitly asks the user** which visual style (`Bento Grid`, `Neumorphism`, `Liquid Glass`, `Minimal Editorial`, `Neo-Brutalism`, `M3 Expressive`) to lock before generating or skinning UI.

---

## 0. Five Resolved Vision Gaps
1. **Reusable `UniUI` Kit vs Per-App Code Stamp-Out:** Move components out of `products/unidesign/app/` into a shared library (`packages/uniui/`), distributed via `uniui-bom` + `mavenLocal()` / Gradle `includeBuild` and `@unidesign/web-sdk`, so apps import `UniUI` instead of copying generated widget files.
2. **Mandatory Style Interview vs Silent Default:** Eliminate silent `visual_direction = "modern_material3_clean"` defaults; fail closed on new projects until `.unigov/ui_style_lock.json` is explicitly selected via the 6-question Style Interview.
3. **9-Axis Surface Physics + `brand_seed` vs Color-Only Tokens:** Parameterize blur, dual-bevel shadows, hard borders, G2 squircle radii, spacing density, tabular typography, spring physics, and per-app `brand_seed` in W3C DTCG `2025.10` + `SurfaceRenderer`.
4. **Single Canonical Repo vs Fragmented Copies:** Unify `products/unidesign/tools/` into `packages/ui_designer/`, extract `packages/uniui/`, and decommission standalone `/media/uniai/UniAi/PROJECTS_MIGRATED/UniDesign/` after diff-merging valid updates.
5. **Self-Learning Approved Patterns:** Distill approved showroom screens (e.g. `UniRetail` Donut -> Series Drilldown -> IMEI Sheet) through a zero-leakage `PatternSanitizer` into parameterized `CanonicalPatternPack`s scored by a 6-D mathematical aesthetic vector.

---

## 1. Phase U1 — Mandatory Style Interview, 9-Axis Style Packs & `SurfaceRenderer`

### 1.1 Mandatory Project Style Gate (`packages/ui_designer/src/ui_designer/design_intelligence/style_gate.py`)
- Define `ProjectStyleContract` persisted at `<repo>/.unigov/ui_style_lock.json`:
  - `schema_version`, `project_name`, `environment` (`bright_showroom` | `indoor_office` | `low_light`), `operator_speed` (`pos_rapid` | `erp_audit` | `brand_portal`), `density` (`spacious` | `balanced` | `compact` | `high_density`), `numeric_precision` (`financial_tabular` | `standard`), `style_pack_id` (1 of 6 canonical packs), `brand_seed` (optional hex/brand palette override auto-healed via `color_engine.py` so `UniRetail` terracotta and `UniMed` clinical teal can share any Style Pack), `composition_mode` (`bento_grid` | `pos_split` | `master_detail` | `single_column` | `dense_table`), `a11y_floor` (`aa_48dp` | `aaa_52dp` | `budget_no_blur`).
- **Schema Compatibility Check:** Every build validates `.unigov/ui_style_lock.json` `schema_version` against the imported `uniui-tokens` version (fail closed on mismatch).
- **Fail-Closed Rule:** Any `ui_designer` generation/compilation call without `.unigov/ui_style_lock.json` (or an explicit `ProjectStyleContract` argument) raises `StyleLockMissingError` and triggers the interactive **6-Question Style Interview** (with 1-line UX/showroom tradeoffs per option).
- **Unified CLI Workflow (`src/uniforge/cli_subapps/ui.py`):**
  - `uniforge ui style-init [--repo .]` — runs the 6-question interview and writes `.unigov/ui_style_lock.json`.
  - `uniforge ui style-switch --pack <pack_id> [--brand-seed ...] [--repo .]` — updates `.unigov/ui_style_lock.json`, re-emits `UniStylePack.kt` + `uniui-tokens.css`, **marks `.unigov/ui_qa_proof.json` baselines stale**, and triggers **Gates 1–5** before approval.
  - `uniforge ui scaffold --prompt "<app + style>" [--repo .]` — end-to-end orchestrator: Style Interview -> DTCG compile -> `UniUI` bind + screen scaffold emit -> 5-Gate QA -> `.unigov/ui_qa_proof.json`.

### 1.2 Six Swappable Style Packs on W3C DTCG `2025.10` (`design_system/token_engine.py`, `dtcg_codec.py`)
Extend `TokenEngine` so each Style Pack populates all **9 DTCG Axes** (`surface.*`, `border.*`, `radius.*`, `elevation.*`, `spacing.*`, `typography.*`, `motion.*`, `touch.*`, `scrim.*`):
1. **`pack_bento_grid`**: Tonal `60-30-10` luminance stacking, `1dp` subtle outline, G2 squircle `16dp/24dp`, `12dp` bento gap, `OriginStandard` spring (`stiffness=420, damping=0.82`).
2. **`pack_tactile_25d` (Neumorphism)**: Dual-bevel luminance delta shadows + **mandatory `>=3:1` `1dp` WCAG 1.4.11 outline guard**, `14dp` radius, `56dp` POS thumb targets, `TactilePress` (`0.97f` scale, `stiffness=600, damping=0.85`).
3. **`pack_liquid_glass`**: Translucent frosted blur (`24dp` Haze/AGSL) **strictly on `L3_FLOATING_CHROME` only** (zero glass-on-glass on scrolling cards), `1dp` specular rim, mandatory solid `Reduce Transparency` fallback (`scrim` contrast `>= 4.5:1`).
4. **`pack_minimal_editorial`**: Flat `0dp` shadow canvas, `1dp` hairline dividers (`>= 4.5:1` contrast), generous `20-24dp` margins, `>= 2.2x` display-to-body ratio, crisp `180ms` motion.
5. **`pack_neo_brutalist`**: `2-3dp` solid ink borders, `0-4dp` sharp radius, deterministic `Offset(4dp, 4dp)` hard shadow (zero blur), critically damped `BrutalistSnap` (`stiffness=900, damping=1.0`).
6. **`pack_m3_expressive`**: Tonal `surfaceContainerLow..High` hierarchy, G2 squircle chips, harmonic springs (`stiffness=500, damping=0.82`).

### 1.3 Pluggable `SurfaceRenderer` & `expect/actual PlatformSurfaceEffect` (`smoothness_budget.py`)
- Emit `UniStyleContract` + `SurfaceRenderer` (`tier: L0_CANVAS | L1_CARD | L2_HERO | L3_FLOATING_CHROME`, `G2SquircleShape` cached in `Outline.Generic`).
- Use `expect/actual PlatformSurfaceEffect` (`commonMain` contract -> Android API 33+ AGSL `RuntimeShader` / RenderEffect, Skia `ImageFilter` on Desktop/Wasm, solid elevated `scrim` fallback on Android `< 33` & `budget_no_blur`).
- Style tokens read in Draw phase (`drawWithCache` / `graphicsLayer`), enforcing `<= 8.33ms` frame pacing (`120Hz`), `<= 100ms` tap acknowledgement, and `> 300ms` skeleton threshold.

---

## 2. Phase U2 — Canonical `UniUI` Kit Extraction, Distribution & Repo Consolidation

### 2.1 Canonical `packages/uniui/` (KMP `commonMain` + `uniui-bom` + `@unidesign/web-sdk`)
Extract UI components & runtime out of `products/unidesign/app/` into publishable, dependency-inverted modules (`dev.uniforge.uniui.*`):
- **Distribution & Version Alignment:** Publish `uniui-bom` + artifacts to `mavenLocal()` (plus Gradle `includeBuild` support) aligned to a shared `libs.versions.toml` (JetBrains `org.jetbrains.androidx.lifecycle:lifecycle-viewmodel-compose`, `org.jetbrains.androidx.navigation:navigation-compose`, Compose Multiplatform ABI pinned), and publish `@unidesign/web-sdk` as a local npm package.
- **`uniui-tokens`** (`commonMain` + `composeResources/font/` + `uniui-tokens.css`): `UniStyleContract`, `UniColorTokens`, `UniTypographyTokens` (bundled fonts + `@font-face`/`next/font` parity), `UniShapeTokens`, `UniSpacingTokens`, `UniMotionTokens`, `UniSurfacePhysics`, `LocalUniStyle` `CompositionLocalProvider`.
- **`uniui-components`** (`commonMain`):
  - *Atoms:* `UniButton` (`>=48dp`), `UniTextField`, `UniStatusBadge` (icon+label), `UniMoneyText` (`Long` paise + `tnum` + `maxLines=1`), `UniIconTile`.
  - *Molecules:* `UniKpiCard`, `UniSearchFilterBar`, `UniRowBudgetItem` (`Modifier.weight(1f, fill=false)` + `Ellipsis`), `UniStateView<T>` (`Loading | Content | Empty | Error | Offline`), `UniNumpadKey` (`56dp`).
  - *Organisms & Declarative Reflow:* `UniAdaptiveContainer(slots: List<UniSlotSpec>)` (each slot declares `spanWeight` & `priority` so `style-switch` reflows `single_column <-> bento_grid <-> pos_split` with **0 screen code changes**!), `UniBentoGrid` (`<360dp` 1-col collapse), `UniPosSplitPane`, `UniDonutDrilldownSheet`, `UniDataLedger` (`<=50` paginated + stable `key`), `UniConfirmSheet`, `UniScannerSlot`.
- **`uniui-runtime`** (`commonMain` + `androidMain`): `SafeAdaptiveRenderer`, `TrustedComponentRegistry`, `UniAerEngine`, `UniDesignAndroidSdk` (`GeneratedSharedContracts`).
- **`uniui-shell`** (`commonMain` + `androidMain`/`jvmMain`/`wasmJsMain`): `UniAppShell`, `UniAdaptiveScaffold` (`L05`), `UniNavHost` (`L06` type-safe `@Serializable` routes), `UniAuthGuard` (`L12`), `expect/actual` `PlatformSystemBars` (`L01`), `PredictiveBackHook`, `FlagSecureGuard`, & `ScannerBridge` (`L11`).
- **`@unidesign/web-sdk`** (TypeScript / React 19 / Next.js 15 / Tailwind v4 `@theme` — cleanly separate from optional `wasmJsMain`): 1:1 component parity (`UniButton`, `UniMoneyText`, `UniBentoGrid`, `UniAdaptiveContainer`, `UniDataLedger`, `UniStateView`) mapping all 9 CSS-variable axes (`--uni-surface-*`, `--uni-shadow-*`, `--uni-radius-*`, etc.).

### 2.2 Consolidate Fragmented Repos & P2 Cutover Gate
1. Absorb `products/unidesign/tools/` into `packages/ui_designer/` and register `WARM_EDITORIAL` in `TokenEngine`.
2. Slim `products/unidesign/app/` to consume `packages/uniui/`. **Mandatory Cutover Gate:** `products/unidesign/app/` must pass its existing P2-closed `11/11` JVM + `45/45` device suite on `packages/uniui/` *before* modifying `AndroidComposeCompiler` / `ScreenGenerator`.
3. Diff-merge valid updates from standalone `/media/uniai/UniAi/PROJECTS_MIGRATED/UniDesign/` into `UniForge 3.0`, then archive the standalone directory.
4. Update `AndroidComposeCompiler` / `ScreenGenerator` to emit screens importing `UniUI` + `AppStylePack`.

---

## 3. Phase U3 — 5-Gate Fail-Closed QA, Multi-Target Lowering & Self-Learning UI

### 3.1 5-Gate Fail-Closed QA Pipeline (`verification/` + `visual_qa/`) -> `.unigov/ui_qa_proof.json`
Every UI pack or screen must pass all 5 gates (`UNVERIFIED` / `UNAVAILABLE` / `BASELINE_MISSING` = **BLOCKED**):
1. **Gate 1 — Token & Perceptual Contrast:** Wire `apca_contrast()` (`|L^c| >= 60` body, `>= 45` header) + WCAG 2.2 `4.5:1` text + **WCAG 1.4.11 `3:1` non-text edges** (Neumorphism bevels/inputs) + Glass opaque scrim fallback.
2. **Gate 2 — Multi-Line Compose, Layout & Law ACC-001 AST:** Multi-line AST checks for `48dp` bounds, `44dp` bottom nav margin (`navigationBarsPadding()`), `Modifier.weight(1f, fill=false)`, `<360dp` Bento 1-col collapse, zero blur on scrolling cards, `tnum` on currency, and **Law ACC-001 static AST block on `Float`/`Double` currency parameters/arithmetic**.
3. **Gate 3 — Architecture & Law-000:** Execute `ArchitectureInvariantsKonsistTest` (`./gradlew testDebugUnitTest`) + zero `@Suppress`.
4. **Gate 4 — Multi-Viewport, Style, Fallback & RTL Matrix:** Execute Roborazzi (Android) / Playwright + `@axe-core/playwright` (Web) across `360dp / 412dp / 840dp` × `1.0x / 2.0x` font scale × `light / dark` × all 6 Style Packs × `budget_no_blur` (`Reduce Transparency`) × `RTL` (`LayoutDirection.Rtl`) × all FSM states (`loading/content/empty/error`).
5. **Gate 5 — Reference-Free Visual Inspector + Keyed Baseline Diff:**
   - Explicit module `packages/ui_designer/src/ui_designer/visual_qa/reference_free_inspector.py`: consumes Compose semantics bounds (`getBoundsInRoot()`) / DOM rects + Pillow/NumPy APCA region sampler with hard fail thresholds (`overlap_px == 0`, `clipped_text == 0`, `hitbox_dp >= 48`, `bottom_nav_clearance_dp >= 44`, rendered APCA `>= 60/45`).
   - Key `VisualBaselineManager` by `(route, style_pack_id, width_dp, font_scale, theme_mode, rtl, ui_state)`; cap `ignored_regions` (`<= 5%` viewport area, never text regions); `diff_ratio <= 0.02`; explicit human `approve_baseline()`.
   - Emit machine-readable `.unigov/ui_qa_proof.json` for `unigov` release gating.

### 3.2 Style-Agnostic `UniUI-AST` & Self-Learning Pattern Packs (`intelligence/design_learning.py`, `decision_engine.py`)
- **`UniUI-AST` Multi-Target Lowering:** One `PatternTemplate(slots, fsm) ⊗ DesignSystemProfile` lowers cleanly to Jetpack Compose (`android/ir.py`), Next.js 15 / Tailwind v4 (`@unidesign/web-sdk`), and standalone HTML+SVG.
- **Zero-Leakage `PatternSanitizer`:** Strips literal shop/customer/phone/IMEI strings from captured screens into typed `SlotSchema` bindings (`currency_paise_i64`, `serial_code_15`, `FlexText`); fails closed to `T1_QUARANTINED` on any leaked literal.
- **6-D Mathematical Aesthetic Scoring ($\mathbf{S} \in [0, 1]^6$):** Deterministic scoring over $(S_{\text{fitts}}, S_{\text{hier}}, S_{\text{grid}}, S_{\text{a11y}}, S_{\text{load}}, S_{\text{motion}})$ + Bayesian Beta-Bernoulli preference posterior + MMR diversity reranker.

---

## 4. Verification Strategy & Mandatory Kit Conformance Gate
- **Phase U1:** Unit tests for `StyleLockMissingError` on new projects, all 6 Style Packs + `brand_seed` override emitting valid 9-axis DTCG `2025.10` tokens with WCAG/APCA auto-healing, and `style-switch` invalidating baselines & running Gates 1–5.
- **Phase U2:** P2 non-destructive cutover gate (`11/11` JVM + `45/45` device tests on `products/unidesign/app/` consuming `packages/uniui/`), `mavenLocal()` + `@unidesign/web-sdk` build, and **UniUI Kit Conformance Gate** verifying every `UniUI` molecule/organism across all 6 packs × 3 viewports × 2 font scales × `budget_no_blur` × RTL.
- **Phase U3:** Fail-closed QA negative controls (low-contrast Neumorphic bevel, glass-on-glass blur, `<360dp` Bento overflow, multi-line Row starvation, `<48dp` button, `Float` currency parameter, leaked dummy IMEI in `PatternSanitizer`) all **blocked**, `.unigov/ui_qa_proof.json` generated, and full `packages/ui_designer/tests` green.
