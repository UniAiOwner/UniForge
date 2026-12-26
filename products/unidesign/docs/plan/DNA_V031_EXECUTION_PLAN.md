# UniDesign DNA v0.3.1 — Missing-Items Execution Plan (Instagram Audit + Swarm + UniForge)

**Status:** `COMPLETED & VERIFIED (61/61 JVM, 62/62 RMX3998, 15/15 Web SDK)`  
**Owner:** UniDesign Core (Android + Web SDK + UniForge Governance)  
**Target Scope:** `UniDesign` repository only (consumer repos such as `UniRetail` and `UniMed` remain untouched).  
**Safety Boundary:** Preserves `P7.4` (`P7.4-AUTH-CANDIDATE`) and `P7.6` (`P7.6-01`, `P7.6-UX-01/02` N>=5 human study) fail-closed gates completely untouched.

---

## 1. Executive Summary & Audit Context

After sealing **UniDesign DNA v0.3.0** (47 light / 45 dark tokens, 42 WCAG pairs, `UniSkeleton`, `UniIntentThreadCard`, `UniSignalTriageCard`, spring-animated navigation pill, `60/60` JVM tests, `54/54` `RMX3998` device tests, `8/8` Web SDK adapter tests), a re-audit against the 100 Instagram UI/UX reference ideas and live `RMX3998` screenshots identified **5 concrete gaps** keeping the 5-tab app experience at `7.8 / 10`:

1. **Intelligence Tab Phase Truncation:** `DashboardScreen.kt` renders `UniIntentThreadPhase.entries` in a single `Row` with `.take(5)`, clipping labels (`Parsi`, `Check`, `Draft`, `Await`).
2. **Missing Tactile Micro-Interactions:** Press-and-hold confirmation (`#070`), horizontal error shake (`#026`), count-up KPIs + press squeeze (`#054`), and deterministic inline sync progress + Retry (`#032`) are not yet built.
3. **Static Search Bar & Unverified Dark Mode on Device:** `GlobalHeader` search bar is non-interactive (`#044` focus ring + expand + `Cancel` slide missing), and `UniDesignTheme(darkTheme = true)` has not yet been visually verified on `RMX3998` at `fontScale = 1.3f`.
4. **Web SDK UI Parity Gap:** `sdk/web/` has tokens (`unidesign.tokens.css`) and contracts (`generated_contracts.ts`, `adapter.ts`), but zero UI components (`UniSkeleton`, `UniMetricCard`, `UniIntentThreadCard`, `UniSignalTriageCard`).
5. **UniForge Workspace Hygiene:** `UniInstaVault` lacks `uniforge activate`, `screen_and_ops.py` has an upward `unigov -> uniforge` import, and `UniDesign` `.unigov/state.db` has duplicate locked constraint strings.

---

## 2. Topological Task Breakdown (`DNA-V031-01` .. `DNA-V031-05`)

### `DNA-V031-01` — Intelligence Tab `2×2` Phase Button Grid Fix
- **Depends On:** `P2.3`, `P2.4`
- **File Impacts:**
  - `app/src/main/java/com/unidesign/showcase/ui/DashboardScreen.kt` (`"Intelligence"` branch in `DestinationContent`)
  - `app/src/main/java/com/unidesign/showcase/ui/components/UniComponents.kt` (`UniActionButton` single-line ellipsis safety)
- **Specification:**
  - Replace the single-row `.take(5)` layout with `UniIntentThreadPhase.entries.chunked(2)` inside a `Column(verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm))`.
  - Use crisp numbered labels: `"1. Parse"`, `"2. Check"`, `"3. Draft"`, `"4. Gate"` with `Modifier.weight(1f).testTag("intelligence-phase-${phase.name}")`.
  - Enforce `maxLines = 1, overflow = TextOverflow.Ellipsis` in `UniActionButton` so compact widths (`360dp`) never wrap or clip.
- **Verification:** `DashboardScreenTest.intelligenceTab_renders2x2PhaseGridWithoutTruncation` on `RMX3998`.

### `DNA-V031-02` — Tactile Micro-Interactions (`#070`, `#032`, `#054`, `#026`)
- **Depends On:** `DNA-V031-01`
- **File Impacts:**
  - `app/src/main/java/com/unidesign/showcase/ui/components/UniComponents.kt`
  - `app/src/main/java/com/unidesign/showcase/ui/DashboardScreen.kt` (wire into `Overview`, `Workspace`, `Intelligence`, `System`)
- **Specification:**
  1. `UniHoldToConfirmButton(label, onConfirmed, holdDurationMs = 900, enabled, reducedMotion, tone)` (`#070`):
     - `48.dp` min height, `pointerInput` gesture driving `Animatable(0f -> 1f)`, haptic feedback on completion, progress arc/fill, plus `semantics { onClick(...) }` & instant state swap when `reducedMotion = true`.
  2. `UniSyncProgressRow(title, state: UniSyncState, progress, onRetry, detail, reducedMotion)` (`#032`):
     - Anti-starvation `Column(Modifier.weight(1f, fill = false))` + `LinearProgressIndicator` (`Syncing`) + inline `48.dp` `"Retry"` `UniActionButton` (`Failed`).
  3. `UniCountUpText(targetValue, format, durationMs, reducedMotion, style, color)` + `Modifier.uniPressSqueeze(pressed, reducedMotion, targetScale = 0.97f)` (`#054`):
     - Spring-backed scale squeeze on press (`UniMotion.PillStiffness`, `UniMotion.PillDampingRatio`) and animated integer count-up that snaps immediately when `reducedMotion = true`.
  4. `Modifier.errorShake(trigger, reducedMotion)` (`#026`):
     - Keyframed horizontal shake (`0 -> -10f -> 10f -> -6f -> 6f -> 0f` over `240ms`), bypassed when `reducedMotion = true`.
- **Verification:** `UniComponentsContractTest` + `P2AccessibilityContractTest` (`48.dp` touch targets & reduced-motion semantics) on `RMX3998`.

### `DNA-V031-03` — Interactive Search Bar (`#044`) & Dark Mode `RMX3998` Verification
- **Depends On:** `DNA-V031-02`
- **File Impacts:**
  - `app/src/main/java/com/unidesign/showcase/ui/DashboardScreen.kt` (`GlobalHeader` + `InteractiveSearchBar`)
  - `app/src/test/java/com/unidesign/showcase/UniSemanticColorsTest.kt`
  - `app/src/androidTest/java/com/unidesign/showcase/DashboardScreenTest.kt`
- **Specification:**
  - Replace static `GlobalHeader` search placeholder with `InteractiveSearchBar(query, onQueryChange, isFocused, onFocusChange, onCancel, windowClass, reducedMotion)`:
    - Animated `BorderStroke` focus ring (`1.dp -> 2.dp`, `outlineVariant -> primary`).
    - `BasicTextField` (`singleLine = true`, `heightIn(min = 48.dp)`, `ImeAction.Search`).
    - `AnimatedVisibility` sliding `"Cancel"` `TextButton` (`48.dp` min height, `testTag("search-cancel-button")`) that clears query and focus.
    - `"⌘ K"` hint badge when unfocused on Medium/Expanded widths.
  - Execute live Dark Mode (`UniDesignTheme(darkTheme = true)`) + `fontScale = 1.3f` verification on `RMX3998` (`PrimaryDark`, `EmeraldSoftDark`, `ErrorDark`, `>= 4.5:1` contrast, zero clipping).
- **Verification:** `DashboardScreenTest.globalSearchBar_expandsOnFocusAndSlidesCancel` + `dashboard_darkThemeRmx3998_rendersSearchFocusAndHoldConfirm`.

### `DNA-V031-04` — Web SDK UI Component Parity (`@unidesign/web-sdk`, Zero Runtime Deps)
- **Depends On:** `P5`
- **File Impacts (`sdk/web/`):**
  - `sdk/web/tsconfig.json` (add `"lib": ["ES2022", "DOM"]`, keep `"types": ["node"]`)
  - `sdk/web/src/styles/unidesign.components.css` (consumes `../unidesign.tokens.css`, `48px` tab targets, `@media (prefers-reduced-motion: reduce)`)
  - `sdk/web/src/tokens.ts` (typed bridge over `UNIDESIGN_TOKENS` + semantic tone maps)
  - `sdk/web/src/components/types.ts` (`UniRenderedMarkup`, HTML escaping, `WebRenderOperation` bridge respecting `protectedProperties`)
  - `sdk/web/src/components/UniSkeleton.ts`
  - `sdk/web/src/components/UniMetricCard.ts`
  - `sdk/web/src/components/UniIntentThreadCard.ts`
  - `sdk/web/src/components/UniSignalTriageCard.ts` (includes `mountUniSignalTriageCard` DOM tab controller)
  - `sdk/web/src/components/index.ts`, `sdk/web/src/index.ts`
  - `sdk/web/test/components.test.ts`
- **Verification:** `cd sdk/web && npx tsc --noEmit && npm test` (existing `8/8` adapter tests + new component & DOM tab tests).

### `DNA-V031-05` — UniForge & Ecosystem Hygiene
- **Depends On:** `P7.5`
- **Scope:**
  - Run `uniforge activate` in `/media/uniai/UniAi/PROJECTS_MIGRATED/UniInstaVault`.
  - Resolve `unigov -> uniforge` upward import coupling in `UniForge` (`screen_and_ops.py`).
  - Deduplicate repeated locked constraint strings in `UniDesign` `.unigov/state.db`.
- **Verification:** `uniforge doctor`, `unigov drift`, `python3 tools/validate_p7_gate_model.py`.

### `DNA-V031-06` — 9.9/10 Polish Track (Zero Dead Taps, Undo Toast, `tnum`, Web Preview & RMX3998 Visual Gate)
- **Depends On:** `DNA-V031-03`, `DNA-V031-04`
- **File Impacts:**
  - `app/src/main/java/com/unidesign/showcase/ui/components/UniComponents.kt` (`fontFeatureSettings = "tnum"` in `UniCountUpText` / `UniMetricCard`, `UniUndoToastBanner` with 4s progress countdown, `UniDetailModalSheet`)
  - `app/src/main/java/com/unidesign/showcase/ui/DashboardScreen.kt` (live search results filtering, card tap drill-down sheet, floating Undo toast on `HoldToConfirm` / signal resolve, subtle haptic feedback on tab/search cancel, scroll edge scrim)
  - `sdk/web/preview/index.html` (zero-dep interactive Light/Dark browser showcase for all 4 Web SDK components)
- **Verification:** Light + Dark + `fontScale = 1.3f` `RMX3998` instrumentation + screenshot visual inspection, `sdk/web` tests + HTML preview check.

---

## 3. Master Verification Gate (Run After Implementation)

```bash
# 1. Token & Gate Integrity
python3 tools/validate_design_tokens.py
python3 tools/validate_p7_gate_model.py
pytest -q tools/

# 2. Android JVM + Physical Device (RMX3998)
./gradlew testDebugUnitTest connectedDebugAndroidTest --no-daemon

# 3. Web SDK Typecheck & Tests
cd sdk/web && npx tsc --noEmit && npm test && cd ..

# 4. Patch & Brain Hygiene
git diff --check
```
