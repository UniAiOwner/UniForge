# UniForge 3.0 — Hardened UI Plane Execution Plan (R1–R5)

**Goal:** Transform the UI Plane into a single, compile-verified, style-reactive, fail-closed ecosystem (**UniDesign** Brain/Compiler/QA in `packages/ui_designer/` + **UniUI** KMP/Web Kit in `sdk/uniui/`), hardened against every blocker surfaced by our 2-critic review.

## Phase R1 — Real `sdk/uniui/` Gradle KMP + Consolidated `@unidesign/web-sdk`
- **R1.1** Create `sdk/uniui/` Gradle KMP build: `gradle/libs.versions.toml` (Kotlin `2.2.20`, AGP `8.13.2`, Compose Multiplatform aligned, `kotlinx-serialization-json:1.8.1`), `settings.gradle.kts`, `build.gradle.kts`, `gradle.properties`, `:uniui-bom` (`java-platform`), `:uniui-tokens`, `:uniui-components`, `:uniui-runtime`, `:uniui-shell` targeting `commonMain`, `androidTarget`, `jvm("desktop")` (`wasmJs` deferred). Use `includeBuild` inside monorepo; `publishToMavenLocal` for release.
- **R1.2** KMP Purity & Component Migration (`products/unidesign/app/` -> `sdk/uniui/`):
  - Fonts (`inter_variable.ttf`, `manrope_variable.ttf`) -> `uniui-tokens/src/commonMain/composeResources/font/` (`Res.font.*`).
  - `UniDesignTheme.kt`, `UniSemanticColors.kt`, `UniDesignTokenPreview.kt` -> `uniui-tokens` (`dev.uniforge.uniui.tokens`).
  - All 9 UI component files -> `uniui-components` (`dev.uniforge.uniui.components`).
  - `TrustedComponentRegistry.kt` (`org.json` -> `kotlinx.serialization.json`), `UniAerContracts.kt` (`java.io`/`java.security` -> `expect/actual sha256`, `secureRandomBytes`) + remaining runtime files -> `uniui-runtime` (`dev.uniforge.uniui.runtime`).
  - `UniversalAppShell.kt` -> `uniui-shell` (`dev.uniforge.uniui.shell`).
- **R1.3** Web SDK Consolidation: Merge `products/unidesign/sdk/web/` (10 components, CSS tokens, tests) into canonical `sdk/uniui/sdk/web/` (`@unidesign/web-sdk` v1.0.0) + Playwright/DOM harness prep.
- **R1.4** R1 Gate: `./gradlew :uniui-components:compileCommonMainKotlinMetadata jvmTest compileKotlinAndroid` + `npm run typecheck && npm test`.

## Phase R2 — `PlatformSurfaceEffect` & `ThemeGenerator` Convergence
- **R2.1** Implement `expect/actual Modifier.platformSurfaceEffect(...)` across `androidMain` (`API >= 33` AGSL vs `< 33` scrim), `jvmMain` (Skia), and `uniui-tokens.css` (`@supports`).
- **R2.2** Update `AndroidThemeIR` (`ir.py`) and `ThemeGenerator` (`theme_generator.py`) to consume parsed `ProjectStyleContract` (no raw file I/O inside IR) and emit `PlatformSurfaceEffect` + `CompositionLocalProvider`.
- **R2.3** R2 Gate: Robolectric `@Config(sdk = [31])` + `@Config(sdk = [34])` + `budget_no_blur = true` matrix tests.

## Phase R3 — Zero-Breakage Pipeline Wiring, `UniUI-AST` & Consolidation
- **R3.1** Enforce `StyleLockMissingError` at CLI (`uniforge ui scaffold`) + `AutonomousEngineeringOrchestrator` boundary; pass explicit `ProjectStyleContract` into `UniUiDesigner.generate_design_system()` & `GenerationRequest`; add `style_lock_fixture` in `packages/ui_designer/tests/conftest.py` (0 broken legacy tests).
- **R3.2** Dual-target `UniUI-AST` (`AndroidComposeCompiler` + `WebTypeScriptCompiler`), both enforcing Law ACC-001 (`Long` paise, zero `Float`/`Double` currency).
- **R3.3** `products/unidesign/app/` cutover (`includeBuild("../../sdk/uniui")`, `83/83` unit tests green), absorb `products/unidesign/tools/` -> `packages/ui_designer/`, diff-merge 4 drifted files from standalone `UniDesign/` -> `_ARCHIVE/`.
- **R3.4** Preserve 12/12 Python Pillar Gates (`tests/test_pillar_gates.py`, 0 Tarjan SCC cycles).

## Phase R4 — 100% Deterministic Fail-Closed QA (`ui_qa_proof.json`)
- **R4.1** Wire `reference_free_inspector.py` + `PatternSanitizer` into `P5RuntimeOrchestrator` & `VisualFeedbackController`; abort if `.unigov/ui_qa_proof.json` is missing or hash-mismatched.
- **R4.2** Real masked `apca_contrast` (`|L^c| >= 60/45`) paired with Compose `SemanticsNode.boundsInRoot` / DOM `boundingBox()`.
- **R4.3** 18–24 case orthogonal covering array across Roborazzi + Playwright/`@axe-core/playwright` (`360/412/840dp`, `2.0x` font, `light/dark`, `LTR/RTL`, `budget_no_blur`, FSM states).
- **R4.4** 5 Mandatory Negative Controls (all MUST fail closed): missing lock, `Float`/`Double` currency, APCA `< 45`, `< 48dp` hitbox / `< 44dp` nav clearance, `budget_no_blur` transparency collapse.

## Phase R5 — Bounded Self-Learning (Strictly Post-QA)
- **R5.1** Wire verified Gate 1–4 `.unigov/ui_qa_proof.json` outcomes + 6-D aesthetic vector into `design_learning.py` & `decision_engine.py`.
- **R5.2** Bayesian Beta-Bernoulli $(\alpha, \beta)$ + MMR reranker constrained strictly to `_SAFE_AUTONOMOUS_KEYS` (never mutates locked `.unigov/ui_style_lock.json` fields).
