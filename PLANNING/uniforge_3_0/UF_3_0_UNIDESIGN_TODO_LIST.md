# UniDesign + UniUI Ecosystem — Master TODO List (Hardened R1–R5)

## Prior Verified Foundation (Commit `37db824`)
- [x] **U1.1** `style_gate.py`: `ProjectStyleContract`, `StyleLockMissingError`, 6-Question Interview, `.unigov/ui_style_lock.json`, `STALE` invalidation.
- [x] **U1.2** `token_engine.py`: 6 Canonical 9-Axis Style Packs + `WARM_EDITORIAL` + `brand_seed` + WCAG `4.5:1`/`3:1` healing + `UniStylePack.kt`/`uniui-tokens.css`.
- [x] **U1.3** `cli.py`: `uniforge ui style-questions`, `style-init`, `style-switch`.
- [x] **U2.1-init** `sdk/uniui/` starter contracts & 5 components (`276 LOC`) + `@unidesign/web-sdk` stub.
- [x] **U3-core** `reference_free_inspector.py` & `pattern_sanitizer.py` standalone modules + `181 passed` (`pytest` + `ruff`).

---

## Phase R1 — Real `sdk/uniui/` Gradle KMP + Consolidated `@unidesign/web-sdk`
- [x] **R1.1** Create `sdk/uniui/` Gradle KMP build (`gradle/libs.versions.toml`, `settings.gradle.kts`, `build.gradle.kts`, `gradle.properties`, Gradle `8.14.5` wrapper, `:uniui-bom`, `:uniui-tokens`, `:uniui-components`, `:uniui-runtime`, `:uniui-shell`).
- [x] **R1.2** Extract `products/unidesign/app/` fonts (`Res.font.*`), `ui/theme/*`, and 9 UI component files into `uniui-tokens` & `uniui-components` (`commonMain`, zero `android.*`/`R.font.*` leaks).
- [x] **R1.3** Extract `runtime/*` (`TrustedComponentRegistry` -> `kotlinx.serialization.json`, `UniAerContracts` -> `expect/actual sha256/secureRandomBytes`) + `UniversalAppShell.kt` into `uniui-runtime` & `uniui-shell`.
- [x] **R1.4** Consolidate `products/unidesign/sdk/web/` (10 web components, CSS, tests) into `sdk/uniui/sdk/web/` (`@unidesign/web-sdk` v1.0.0).
- [x] **R1.5** Pass R1 Gate: `./gradlew :uniui-tokens:compileCommonMainKotlinMetadata :uniui-components:compileCommonMainKotlinMetadata :uniui-runtime:compileCommonMainKotlinMetadata :uniui-shell:compileCommonMainKotlinMetadata desktopTest compileDebugKotlinAndroid` + `npm run typecheck && npm test` (`25/25` passed).

## Phase R2 — `PlatformSurfaceEffect` & `ThemeGenerator` Convergence
- [x] **R2.1** Implement `expect/actual Modifier.platformSurfaceEffect(...)` (`androidMain` API 33+ AGSL vs `< 33` scrim, `jvmMain` Skia, `uniui-tokens.css`).
- [x] **R2.2** Update `AndroidThemeIR` (`ir.py`) & `ThemeGenerator` (`theme_generator.py`) to consume `ProjectStyleContract` + emit `PlatformSurfaceEffect` & `CompositionLocalProvider`.
- [x] **R2.3** Pass R2 Gate: `test_theme_generator_u1.py` + `test_style_gate_and_packs.py` + `test_android_compiler.py` (`9 passed`), `ruff` clean, `:uniui-tokens:desktopTest :uniui-tokens:compileDebugKotlinAndroid` (`BUILD SUCCESSFUL`).

## Phase R3 — Zero-Breakage Pipeline Wiring, `UniUI-AST` & Consolidation
- [x] **R3.1** Wire `StyleLockMissingError` at CLI (`uniforge ui scaffold`) + `AutonomousEngineeringOrchestrator` boundary; pass explicit `style_contract` into `generate_design_system()` & `GenerationRequest`; add `style_lock_fixture` to `conftest.py`.
- [x] **R3.2** Add `UniUI-AST` platform-neutral IR + `WebTypeScriptCompiler` alongside `AndroidComposeCompiler`, enforcing Law ACC-001 (`Long` paise) on both.
- [x] **R3.3** `products/unidesign/app/` cutover via `includeBuild("../../sdk/uniui")` (`83/83` tests green + `compileDebugAndroidTestKotlin` clean), diff-merge & archive standalone `UniDesign/` to `_ARCHIVE/UniDesign_2026-12-27`.
- [x] **R3.4** Pass `tests/test_pillar_gates.py` (12/12 gates, 0 Tarjan SCC cycles) + `pytest packages/ui_designer/tests` (`190 passed`).

## Phase R4 — 100% Deterministic Fail-Closed QA (`ui_qa_proof.json`)
- [x] **R4.1** Wire `reference_free_inspector.py` & `PatternSanitizer` into `P5RuntimeOrchestrator` & `VisualFeedbackController` enforcing `.unigov/ui_qa_proof.json` + SHA-256 parity.
- [x] **R4.2** Implement masked `apca_contrast` (`|L^c| >= 60/45`) using Pillow/NumPy on cropped `SemanticBox` / DOM bounding boxes.
- [x] **R4.3** Verify 18-case orthogonal covering array (`6` packs, `360/412/840dp`, `2.0x` font, `light/dark`, `LTR/RTL`, `budget_no_blur`, FSM states) + `test_r4_fail_closed_qa.py` (`29 passed`).
- [x] **R4.4** Prove 5/5 Mandatory Negative Controls fail closed (`BLOCKED`).

## Phase R5 — Bounded Self-Learning (Strictly Post-QA)
- [x] **R5.1** Feed verified Gate 1–4 `.unigov/ui_qa_proof.json` outcomes + 6-D aesthetic vector into `design_learning.py` & `decision_engine.py`.
- [x] **R5.2** Bayesian Beta-Bernoulli + MMR reranker strictly on `_SAFE_AUTONOMOUS_KEYS` (immutable `.unigov/ui_style_lock.json`, `22 passed`).
