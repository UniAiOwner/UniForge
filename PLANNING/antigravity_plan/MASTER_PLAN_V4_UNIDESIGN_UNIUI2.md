# Master Execution Plan v4.3: UniDesign + UniUI 2.0 + Reference Vision Pipeline

**Target Workspace:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge 3.0`
**Hardware & Runtime Envelope (Verified):** `Intel Core i5-8250U` (4C/8T @ 1.60 GHz), `15 GiB RAM`, CPU-only Linux, `/home/uniai/.local/venv314/bin/python` (`Python 3.14.10`, `numpy 2.5.4`, `PIL 13.0.0`, `scipy 1.18.1`, `onnxruntime 1.32.0`, `pytest 9.2.0`), `/usr/bin/ffmpeg 6.1.1`.
**Excluded / Zero-Vaporware Rule:** Zero `torch`, zero `cv2`, zero `tree-sitter-kotlin`, zero `coloraide`, zero `vtracer` in core ingestion, zero `SAM2` / `CoTracker3`, zero `Konsist` (not in Gradle).

---

## 1. Four Mandatory Pre-Flight Locks (Verified Against Repo)

### Lock #1: Token Schema Compatibility, `UniDesignTheme.kt` Sync & `UniUI 2.0` Palette
- **Canonical Input Schema:** Keep `products/unidesign/design/tokens/unidesign.tokens.json` flat `themes.{light,dark}.color` schema as the single canonical input for `products/unidesign/tools/validate_design_tokens.py` and `products/unidesign/tools/generate_shared_contracts.py`.
- **Fix Broken `validate_design_tokens.py`:** Add `REPO_ROOT = ROOT.parents[1]` in `products/unidesign/tools/validate_design_tokens.py` and repoint `THEME` (`validate_design_tokens.py:12`) from deleted `app/src/main/java/com/unidesign/showcase/ui/theme/UniDesignTheme.kt` to `REPO_ROOT / "sdk/uniui/uniui-tokens/src/commonMain/kotlin/dev/uniforge/uniui/tokens/UniDesignTheme.kt"`.
- **W3C DTCG 2025.10 Projection:** Extend `packages/ui_designer/src/ui_designer/design_system/token_engine.py` to emit both the flat `unidesign.tokens.json` projection and W3C DTCG 2025.10 `$type`/`$value` projection in lockstep.
- **Canonical `UniUI 2.0` Palette Values & `UniDesignTheme.kt` Lockstep Update:**
  - **Light (`T1 Warm Editorial`):** `CanvasLight = Color(0xFFF5F3EE)` (`WarmPorcelain`), `SurfaceLight = Color(0xFFFFFFFF)`, `SurfaceSubtleLight = Color(0xFFEDE9E0)`, `Text = #172033`, `Primary = Color(0xFFC24521)` (`Persimmon`). Sync `token_engine.py` `_ARCHETYPE_PALETTES["WARM_EDITORIAL"]` from `#C2410C`/`#FFFFFF` to `#C24521`/`#F5F3EE`, update `UniColors` + `defaultUniStyleContract()` in `UniDesignTheme.kt`, and recompute `contrastPairs` in `unidesign.tokens.json` within `validate_design_tokens.py`'s `0.025` tolerance.
  - **Dark Obsidian Stepped Surfaces:** `S0 = #0E1116`, `S1 = #141922`, `S2 = #1B212C`, `S3 = #232A36` (`CanvasDark = Color(0xFF0E1116)`).
  - **CVD-Safe Data Viz (`Okabe-Ito` Light/Dark Role Mapping — placed under top-level `dataViz` in `unidesign.tokens.json` so `COLOR_SYMBOLS`/`DARK_SYMBOLS` in `validate_design_tokens.py` stay intact; zero `#000000`/`#FFFFFF` extremes, `>= 3.0:1` non-text contrast):**
    - `chartSeriesLight`: `["#B86B00", "#0072B2", "#007A58", "#8F6500", "#005A8D", "#C24521", "#9E3B75", "#172033"]` (darkened for `#F5F3EE`/`#FFFFFF` `>= 3.0:1`).
    - `chartSeriesDark`: `["#E69F00", "#56B4E9", "#009E73", "#F0E442", "#4DA6FF", "#FF7A45", "#CC79A7", "#E6EDF3"]` (lifted for `#0E1116`–`#232A36` `>= 3.0:1`).
  - **Territory <-> StylePack Migration (`style_gate.py`):** Add `TerritoryId` (`T1_WARM_EDITORIAL`, `T2_NATURAL_ENTERPRISE`, `T3_SOFT_MODERN`, `T4_PRECISION_CONTRAST`) to `ProjectStyleContract`, bump `ProjectStyleContract.schema_version` default from `"1.0"` to `"2.0"`, and bump `validate_style_schema_compatibility` to `expected_major = "2"`, while `load_style_lock()` auto-upgrades `"1.0"` locks in-memory with `territory_id = "T1_WARM_EDITORIAL"` + a non-fatal migration warning.

### Lock #2: Single Canonical Web SDK (`sdk/uniui/sdk/web/`) & `--check` Drift Gate
- **Canonical Path:** `sdk/uniui/sdk/web/` (already a strict superset of `products/unidesign/sdk/web/`).
- **Generator Updates (`products/unidesign/tools/generate_shared_contracts.py`):**
  - Introduce `REPO_ROOT = ROOT.parents[1]` (`/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge 3.0`) and print paths with `.relative_to(REPO_ROOT)` (fixes `ValueError` on `relative_to(ROOT)`).
  - Add `argparse` `--check` flag (exits non-zero on mismatch without overwriting).
  - Emit `package dev.uniforge.uniui.runtime` (replacing `package com.unidesign.sdk.android` at line 138).
  - Diff current `sdk/uniui/uniui-runtime/.../GeneratedSharedContracts.kt` before retargeting `OUT_KT`, `OUT_TS` (`sdk/uniui/sdk/web/src/generated_contracts.ts`), and `OUT_CSS` (`sdk/uniui/sdk/web/src/unidesign.tokens.css`).
- **Caller Migration Before Deletion:** Update `products/unidesign/tools/test_p5_cross_platform_conformance.py` (`WEB_SDK`, `node` `cwd = REPO_ROOT / "sdk/uniui/sdk/web"`, and `'./src/adapter.ts'` imports), `tests/test_unidesign_integration.py`, and `products/unidesign/tools/generate_master_ui_spec.py` (repointing stale `UniComponents.kt`, `PART_DELIVERABLE[5]` `UniversalAppShell.kt` -> `sdk/uniui/uniui-shell/...`, `PART_DELIVERABLE[6]` L30 & `PART_DELIVERABLE[19]` L43 `npm test --prefix ../../sdk/uniui/sdk/web`, and `PART_DELIVERABLE[23]` L47 `npm run typecheck --prefix ../../sdk/uniui/sdk/web`) **before** deleting `products/unidesign/sdk/web/`.

### Lock #3: `sdk/uniui` Compose UI & Snapshot Test Wiring
- Wire into **both** `sdk/uniui/uniui-components/build.gradle.kts` and `sdk/uniui/uniui-shell/build.gradle.kts` (plus create `uniui-shell/src/commonTest` & `desktopTest`):
  - `commonTest`: `@OptIn(ExperimentalComposeLibrary::class) implementation(compose.uiTest)` + `implementation(libs.kotlinx.serialization.json)` (for `SemanticBox.json` if emitted from KMP tests).
  - `desktopTest`: `implementation(compose.desktop.currentOs)` **strictly** in `desktopTest` (never `commonTest`).
  - `androidUnitTest`: `implementation(libs.robolectric)`, `implementation(libs.junit)`, `implementation(project.dependencies.platform(libs.androidx.compose.bom))`, `implementation(libs.androidx.compose.ui.test.junit4)`.
  - Top-level `dependencies`: `debugImplementation(platform(libs.androidx.compose.bom))`, `debugImplementation(libs.androidx.compose.ui.test.manifest)` + `android { testOptions.unitTests.isIncludeAndroidResources = true }`.
- **Roborazzi Separation:** `roborazzi:1.43.1` lives in `products/unidesign/app/build.gradle.kts` (`DashboardScreenSnapshotTest.kt`); `sdk/uniui` uses fast `desktopTest` Skiko `compose.uiTest` + `androidUnitTest` Robolectric without adding Roborazzi to `sdk/uniui`.

### Lock #4: Clean `GATE-*` Split (Python IR/Tokens + Compose JUnit4/UI Tests)
- **Python (`packages/ui_designer/src/ui_designer/`):**
  - `GATE-APCA-BODY` & `GATE-WCAG-BORDER`: `design_system/color_engine.py` (`meets_apca_body(min_lc=75.0)` for body/ledger text, `meets_apca_ui(min_lc=60.0)` for UI labels/CTA fills, `meets_wcag_border >= 3.0:1`).
  - `GATE-BENTO-SPAN` & `GATE-RADIUS-MATH`: Add typed `BentoGridSpec` (`S_k = k*u + (k-1)*g`, `g % 4 == 0`, `<= 9` modules) and `SurfaceContainerSpec` (`|R_outer - (R_inner + P)| <= 0.5dp`) Pydantic models in `android/ir.py`, evaluated in `verification/` gate runner.
- **Kotlin Compose Tests (`sdk/uniui` `desktopTest` & `products/unidesign/app` `testDebugUnitTest`):**
  - `GATE-TYPO-FLOOR`: Assert `"tnum, lnum"` on `UniDesignTheme.kt` `uniTypography()` (including `bodyLarge`/`bodyMedium`/`bodySmall`) and `UniMoneyText` (`UniComponents.kt:156`), plus `>= 12sp` body / `>= 11sp` micro floor in `UniTokensTest.kt` & `UniComponentsTest.kt`.
  - `GATE-GLASS-BUDGET`: Assert `<= 2` glass surfaces on API 33+, `<= 1` on API 31–32, `0` live blur on `<= 30` in `PlatformSurfaceEffectTest.kt` and a new `UniversalAppShellTest.kt` inside `uniui-shell/src/commonTest` (or `desktopTest`) so it runs under `./gradlew desktopTest testDebugUnitTest`.

---

## 3. Strict Sequential 4-Stage Execution Plan (With Checkpoints)

*Checkpoint Rule: Create `git tag pre-stage-N` (or clean checkpoint commit) before starting Stage 1 (`products/unidesign/sdk/web/` deletion) and Stage 3 (`UniPanel` refactor).*

### Stage 1: Track B Foundation & Pre-Flight Locks
1. **Python Packaging & Contrast Unification (`packages/ui_designer`):**
   - Declare `numpy>=1.26.0`, `pillow>=10.0.0`, `scipy>=1.14.0` in `packages/ui_designer/pyproject.toml`, plus `[project.optional-dependencies] vision = ["google-genai>=1.0.0"]`.
   - Extend `design_system/color_engine.py` `apca_contrast()` to accept `ColorInput = Union[str, Sequence[float], np.ndarray]`, split `meets_apca_body(min_lc=75.0)` vs `meets_apca_ui(min_lc=60.0)`, remove duplicate `_APCA_*` / `apca_contrast()` in `visual_qa/reference_free_inspector.py` while **re-exporting** `from ui_designer.design_system.color_engine import apca_contrast` (prevents `ImportError` in `visual_qa/__init__.py` & `test_r4_fail_closed_qa.py`), and update `reference_free_inspector.py:305` body threshold from `60.0` to `75.0`.
2. **Execute Locks #1, #2, #3, #4:**
   - Apply Lock #1 (`unidesign.tokens.json` + `contrastPairs` recompute, `validate_design_tokens.py` `THEME` path fix, `UniDesignTheme.kt` `UniColors` + `defaultUniStyleContract()`, `token_engine.py`, `style_gate.py`).
   - Apply Lock #2 (`generate_shared_contracts.py --check` + update 3 caller scripts + delete `products/unidesign/sdk/web/`).
   - Apply Lock #3 (`uniui-components/build.gradle.kts` & `uniui-shell/build.gradle.kts`).
3. **Bump `UniStyleContract` to `"2.0"` (Backward-Compatible):**
   - Add defaults on **both** `UniColorTokens` (`surfaceSubtle`, `chartSeriesLight`, `chartSeriesDark`) and `UniStyleContract` (`schemaVersion = "2.0"`, `territoryId = "T1_WARM_EDITORIAL"`, `obsidianStepped`) so `TokenEngine`, `ThemeGenerator`, and `PlatformSurfaceEffectTest.kt` stay green.
- **Stage 1 Exit Gate:**
  - `/home/uniai/.local/venv314/bin/pytest packages/ui_designer/tests tests/test_unidesign_integration.py`
  - `/home/uniai/.local/venv314/bin/python products/unidesign/tools/validate_design_tokens.py && /home/uniai/.local/venv314/bin/python products/unidesign/tools/generate_shared_contracts.py --check`
  - `cd sdk/uniui/sdk/web && npm run typecheck && npm test`
  - `cd sdk/uniui && ./gradlew :uniui-tokens:desktopTest :uniui-tokens:testDebugUnitTest :uniui-components:desktopTest`

### Stage 2: Track A Core — CPU-Verified Reference Image Understanding (`packages/ui_designer`)
1. **Wire 12-Category Corpus into `decision_engine.py`:**
   - Add `query_design_knowledge(territory: TerritoryId, component_type: str, max_items: int = 5)` reading `design_intelligence/categories/INDEX.json` + `instavault_248_knowledge.json` via explicit mapping (`T1–T4` -> `12_ui_design_territories_and_systems`, `color` -> `01_color_and_contrast`, `typography` -> `02_typography_and_numerals`, `card` -> `03_shapes_radii_and_surfaces`, `bento` -> `05_layout_bento_and_spacing`, `chart` -> `09_data_viz_and_financial_ledgers`, `ai`/`orb` -> `11_ai_intent_and_adaptive_ui`).
2. **Define `KnowledgeItemV2` Schema (`knowledge.json v2.0`, backward-compatible with v1 `138` items):**
   - Pydantic model `KnowledgeItemV2`: `schema_version = "2.0"`, `phash: str`, `screen_type: Literal["app_screenshot", "infographic_promo"]`, `regions: List[SemanticRegionBox]`, `spatial_relations: List[str]`, `oklch_roles: Dict[str, str]`, `luminance_60_30_10: Tuple[float, float, float]`, `apca_pairs: List[Dict[str, Any]]`. Existing v1 item files remain valid without forced bulk rewrite.
3. **Implement `uniforge ui ingest-ref <image_path>`:**
   - CLI Flags: `--category`, `--screen-type auto|app_screenshot|infographic_promo`, `--out-dir`, `--no-llm`, `--video`.
   - **DCT pHash Dedup (~15 LOC):** 64-bit hash via `numpy` + `scipy.fft.dct` (zero `imagehash` dep).
   - **`screen_type` Gate:**
     - `app_screenshot`: `PIL + numpy` gradient-threshold connected-component region proposer (max 24 boxes, `12px` pad) -> numbered `Set-of-Mark (SoM)` `[0]..[N]` overlay -> injectable `VisionClient` (live `google.genai` in CLI; deterministic offline fixture in `--no-llm` / `pytest`) -> `KnowledgeItemV2`.
     - `infographic_promo`: Bypass SoM; clean `Ferret-UI 2` adaptive zoom crops + `VisionClient` semantic extraction + `numpy`/`color_engine.py` `OKLCH`/`APCA`/`60-30-10` math.
- **Stage 2 Exit Gate:**
  - `/home/uniai/.local/venv314/bin/pytest packages/ui_designer/tests/test_ingest_ref_and_knowledge.py` (offline `--no-llm` fixtures on 1 `app_screenshot`, 1 `infographic_promo`, 1 duplicate pHash from `categories/`).

### Stage 3: Track B Core — Theme Reactivity, Cross-App Layouts & 6-Question Interview
1. **Full 6-Question Interactive Interview (`cli.py:394-405`):**
   - Update `uniforge ui style-init` to prompt interactively for all 6 interview questions + `TerritoryId` (`T1–T4`), with zero silent defaults in TTY mode.
2. **Wire `LocalUniStyle.current` Across All Un-Themed `sdk/uniui` Files (8 files + 5-State Check):**
   - `UniAiChatKit.kt`, `UniAreaChartCard.kt`, `UniComponentCatalog.kt`, `UniDataDisplay.kt`, `UniOverlays.kt`, `UniRetailKitComponents.kt`, `UniStatePrimitives.kt` (explicitly verifying all 5 states: `Loading`, `Empty`, `Error`, `Offline/Partial`, `Success`), and `UniversalAppShell.kt` (`uniui-shell`).
3. **Fix `UniPanel` & `UniMoneyText` + Extend Reusable Templates:**
   - `UniPanel` (`UniComponents.kt:413`): Remove redundant `Card` wrapper and hardcoded `SpaceLg` inner padding while preserving `CompositionLocalProvider(LocalContentColor provides style.colors.onSurface)`. Audit all `fillMaxWidth()` callers (`DashboardScreen.kt`, `PosScreen.kt`, `UniComponentCatalogueScreen.kt`, `SyntheticDomainWorkspace.kt`, `SafeAdaptiveRenderer.kt`, `ExperienceAdaptationPanel.kt:48`, and internal `UniComponents.kt:435,478,483,583,634,635,672,711,827,833,860,898,904` plus progress/chart helpers at `948–1345`).
   - `UniMoneyText` (`UniComponents.kt:145,156`): Wrap `formatPaise(paise)` in `remember(paise)` and set `fontFeatureSettings = "tnum, lnum"` (also in `UniDesignTheme.kt` `uniTypography()` after `fontSize = ..., lineHeight = ...` so `validate_design_tokens.py:166` regex passes, including `bodyLarge`/`bodyMedium`/`bodySmall`).
   - **Extend** existing `UniAdaptiveContainer` (`UniComponents.kt:205`) and add `UniBentoGrid` / `UniPosSplitPane`, updating `products/unidesign/specs/catalogue/p2_component_catalogue.json`, re-running `generate_shared_contracts.py`, and updating `UniComponentCatalog.kt`, `UniComponentCatalogTest.kt`, `TrustedComponentRegistryTest.kt:42-55`, and `UniDesignAndroidSdkTest.kt:79-93` atomically so `CrossPlatformFixtureParityTest.kt` and `:app:testDebugUnitTest` pass.
- **Stage 3 Exit Gate:**
  - `cd sdk/uniui && ./gradlew desktopTest testDebugUnitTest`
  - `cd products/unidesign && ./gradlew :app:testDebugUnitTest`

### Stage 4: `UniUI 2.0` Signature Components, Real Render QA & Optional Video
1. **`UniOrb` & `UniCortexIntentDock` (+ Catalogue Parity):**
   - `UniOrb` in `uniui-components` (`Canvas` + `animation.core` + `platformSurfaceEffect` + `LocalUniStyle.current`; Idle/Listening/Thinking/Acting states, `reducedMotionMs`, `budgetNoBlur` fallback).
   - `UniCortexIntentDock` in `uniui-shell` (`BoxWithConstraints` + `LocalUniStyle.current`; `>=1200dp` Expanded right panel vs `360–599dp` Compact bottom capsule + `L0–L3` footer).
   - Register both in `p2_component_catalogue.json`, `UniComponentCatalog.kt`, `UniComponentCatalogTest.kt`, `TrustedComponentRegistryTest.kt`, `UniDesignAndroidSdkTest.kt`, and re-run `generate_shared_contracts.py`.
2. **Real Rendered PNG + `SemanticBox.json` Visual QA Loop:**
   - In `products/unidesign/app` (`DashboardScreenSnapshotTest.kt`), export `SemanticBox.json` to `UNIFORGE_SEMANTIC_BOX_OUTPUT` alongside `captureRoboImage` (`UNIFORGE_SCREEN_STUDIO_OUTPUT`), mapping Compose `SemanticsNode` (`node_id`, `dp = px / density`, `interactive = SemanticsActions.OnClick in config`, `fg_hex`, `bg_hex`, `bottom_pinned`).
   - Feed real PNG + `SemanticBox.json` into `reference_free_inspector.py`: pixels-only checks (`PIL + numpy`: blank/FLAG_SECURE, ink/whitespace density, 60-30-10 luminance, baseline diff) + `SemanticBox` geometry (`48dp` touch target, sibling overlap, clipping) + `GATE-*` runner.
3. **Optional Gated Video Reel Extractor (`uniforge ui ingest-ref --video`):**
   - Extract keyframes via `/usr/bin/ffmpeg` (`fps=15`, pixel-delta > threshold) and fit normalized displacement `y(t) = 1 - e^(-zeta * omega_n * t) * (cos(omega_d * t) + (zeta / sqrt(1 - zeta^2)) * sin(omega_d * t))` via `scipy.optimize.curve_fit` to estimate `stiffness`, `damping`, `durationMs` (graceful skip if `--video` not passed).
- **Stage 4 Exit Gate:**
  - `/home/uniai/.local/venv314/bin/pytest packages/ui_designer/tests tests/test_unidesign_integration.py`
  - `/home/uniai/.local/venv314/bin/python products/unidesign/tools/generate_shared_contracts.py --check`
  - `cd sdk/uniui && ./gradlew desktopTest testDebugUnitTest`
  - `cd products/unidesign && ./gradlew :app:testDebugUnitTest`
  - `cd sdk/uniui/sdk/web && npm run typecheck && npm test`
