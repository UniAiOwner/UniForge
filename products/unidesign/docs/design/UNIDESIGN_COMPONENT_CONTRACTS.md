# UniDesign P2.3 — Core Component Contracts

**Version:** 1.0.0-p2.3.1  
**Status:** P2.3 contract baseline frozen for the UniDesign Showcase; implementation and qualification remain incomplete.
**Governing sources:** [Visual Constitution](../plan/VISUAL_CONSTITUTION.md), [Visual System Specification](../plan/VISUAL_SYSTEM_SPECIFICATION.md), [Token System v0.2.0](UNIDESIGN_TOKEN_SYSTEM.md), [`design/tokens/unidesign.tokens.json`](../../design/tokens/unidesign.tokens.json).

---

## 1. Guiding Principle & Scope

> Build a reusable component system around the approved Warm Editorial design philosophy — not a new design philosophy around the components.

- **Approved palette preserved:** Warm porcelain/ivory canvas, sand surfaces, terracotta primary, evergreen secondary, deep neutral text. Violet is **not** a default brand or AI accent.
- **Brand vs Status separation:** Functional status colors (`success`, `warning`, `danger`, `info`, `neutral`) are derived strictly from `design/tokens/unidesign.tokens.json` via `UniSemanticColors` (`LocalUniSemanticColors`). No component may hardcode light/dark hex colors.
- **No color-only meaning:** Every status badge, indicator, trend, and attention item must include text (and/or icon) independently of color.
- **Component-specific states:** Loading, Empty, and Error are **not** forced onto every component. Only states relevant to a family are part of its API.
- **No speculative abstractions:** P2.3 does not introduce generic `UniDensity` or runtime adaptation engines; adaptation rules below are declarative capability boundaries for future P4 work.
- **No business logic:** Components emit typed UI intents (`onClick`, `onSelect`). They never compute revenue, stock value, permissions, or transaction commits.
- **UniDesign Showcase terminology:** The assistant surface uses **Ask / Plan / Run**. `Run` is only a scoped handoff to a host; it cannot imply that UniDesign authorized or completed an operation. L3 is labelled **Composed**; it describes approved typed composition and does not claim live generative capability.

### Honest Contrast Finding (Canonical JSON v0.2.0)
- Light `surface` (`#FFFCF8`) meets `>= 4.5:1` for all 4 status colors (`5.16–6.40:1`).
- Light `surfaceSubtle` (`#EEE7DF`) yields `4.31:1` for `light.success` (`#237A52`) and `4.42:1` for `light.warning` (`#9A5B0B`) — **below 4.5:1** for normal text.
- Dark `surface` (`#202725`) meets `>= 4.5:1` for all 4 dark status colors (`8.32–9.24:1`), and all 4 dark `on*` pill pairs meet `7.37–7.99:1`.
- **Contract implication:** Filled badges (`status` background + `onStatus` text) are the verified default. Translucent alpha fills (`alpha = 0.14f`) remain unqualified until measured composited contrast passes.

---

## 2. Existing API Backward Compatibility Matrix

Existing callers (`DashboardScreen.kt`, `InventoryScreen.kt`, `DashboardScreenTest.kt`, `UniversalAppShellTest.kt`) must remain compiling during staged P2.3.2–P2.3.7 migration:

| Existing Signature (`UniComponents.kt`) | Compatibility Strategy |
|---|---|
| `UniActionButton(label, onClick, modifier, enabled)` | Preserve single labelled API; add optional `variant` (`Primary`/`Secondary`/`Tertiary`/`Destructive`), `icon`, `loading`. Icon-only actions use dedicated `UniIconActionButton`. |
| `UniSecondaryButton(label, onClick, modifier)` | Preserve as thin delegate to `UniActionButton(..., variant = Secondary)` during migration. |
| `UniStatusBadge(label, tint, modifier)` | Preserve overload while adding semantic `tone: UniSemanticTone` overload for new/migrated callers. |
| `UniStatusIndicator(label, detail, tint)` | Keep intact; add optional semantic `tone` overload when P2.3.3 migrates callers. |
| `UniPanel(title, modifier, supportingText, content)` | **Single canonical API** with `title: String? = null` plus trailing defaulted `variant`, `actions`, `onClick` (no `String` vs `String?` overload pair, avoiding Kotlin/JVM signature clashes). Existing `UniPanel(title = "...", modifier, supportingText) { ... }` callers remain source-compatible. |
| `UniMetricCard(label, value, supporting, modifier, accent, semanticLabel)` | Preserve signature; add new semantic `UniMetricCard` overload (`unit`, `trend`, `state`) or default parameters without breaking callers. |
| `UniAttentionItem(title, detail, severity, tint, modifier)` | Preserve signature; add semantic `severityLevel`, `timestamp`, `action` support. |
| `UniDataRow(title, supportingText, value, status, modifier, statusTint)` | Preserve signature; add `variant` (`Standard`/`Selectable`/`Actionable`/`Compact`), `selected`, `enabled`, `onClick`. |

---

## 3. Standardized 14-Field Contracts

### 3.1 `UniActionButton`
1. **Identity and purpose:** Communicates and emits a user-triggered UI intent; host owns authorization and execution.
2. **Anatomy:** Container + optional leading icon + label (or progress indicator when loading).
3. **API contract (two distinct, type-enforced APIs):**
   - **Labelled button (`UniActionButton`):** `label: String`, `onClick: () -> Unit`, `modifier: Modifier = Modifier`, `enabled: Boolean = true`, `variant: Primary | Secondary | Tertiary | Destructive = Primary`, `loading: Boolean = false`, `icon: (@Composable () -> Unit)? = null`. `label` is always visually rendered; `icon` is an optional leading icon.
   - **Icon-only button (`UniIconActionButton`):** `contentDescription: String`, `onClick: () -> Unit`, `modifier: Modifier = Modifier`, `enabled: Boolean = true`, `loading: Boolean = false`, `icon: @Composable () -> Unit`. Both `icon` and `contentDescription` are non-null and required at compile time; there is no unused `label` parameter.
   - Both APIs share the same `enabled`/`loading` guards, semantic colors, and `48.dp` minimum touch target.
4. **Variants:** Labelled: `Primary`, `Secondary`, `Tertiary`, `Destructive`. Icon-only: dedicated `UniIconActionButton`.
5. **States:** `Enabled`, `Disabled`, `Loading`, `Focused`, `Pressed`. (No `Empty` or `Error` state inside button.)
6. **Interaction model:** Single tap/click/Enter/Space invokes `onClick` only when `enabled && !loading`.
7. **Semantic colors:** `Primary` -> `colorScheme.primary`/`onPrimary`; `Secondary` -> `surface`/`onSurface` + `outline`; `Tertiary` -> transparent/`primary`; `Destructive` -> `UniTheme.semanticColors.danger`/`onDanger`.
8. **Typography and spacing:** `labelLarge`, `SemiBold`; shape `MaterialTheme.shapes.medium`; min touch target `48.dp`; internal spacing `UniDimensions.SpaceSm` / `SpaceLg`.
9. **Responsive behaviour:** Wraps label rather than clipping at narrow widths or 200% font scale; grows vertically if needed.
10. **Accessibility:** `Role.Button`; `UniIconActionButton` enforces non-null `contentDescription` at compile time; `Loading` exposes `stateDescription = "Loading"` and blocks double submit.
11. **Adaptation capabilities:** L0 stable; L1 highlight permitted; L2 emphasis/ordering bounded without hiding primary consequential action.
12. **Data integrity:** Emits intent only; visual pressed/loading state must never imply transaction completion.
13. **Testing requirements:** Render all 5 variants; click blocked on `disabled`/`loading`; `48.dp` min height; dark/light themes; semantics & focus.
14. **Explicit exclusions:** No async coroutine execution, no network calls, no permission checks, no confirmation dialogs embedded inside button.

### 3.2 `UniStatusBadge`
1. **Identity and purpose:** Displays concise status, category, or severity with explicit text so meaning is never color-only.
2. **Anatomy:** Pill container + optional leading icon + concise text label.
3. **API contract:** `label: String`, `tone: UniSemanticTone = Neutral`, `modifier: Modifier = Modifier` (plus backward-compatible `tint: Color` overload).
4. **Variants:** `Success`, `Warning`, `Danger`, `Info`, `Neutral`.
5. **States:** `Default` only (static indicator). No `Loading`, `Empty`, `Error`, or `Pressed` state unless wrapped in an interactive control.
6. **Interaction model:** Non-interactive display component.
7. **Semantic colors:** Strictly from `UniTheme.semanticColors` (`success`/`onSuccess`, `warning`/`onWarning`, `danger`/`onDanger`, `info`/`onInfo`, `neutral`/`onNeutral`). Filled pairs are verified `>= 5.28:1` (light) and `>= 7.37:1` (dark).
8. **Typography and spacing:** `labelMedium`, `SemiBold`; `CircleShape`; horizontal padding `UniDimensions.SpaceSm`–`SpaceMd`, vertical `UniDimensions.SpaceXs`.
9. **Responsive behaviour:** Shrinks cleanly or wraps without clipping at 200% font scale.
10. **Accessibility:** `contentDescription = "Status: $label"`; no duplicate nested announcement when inside a merged row.
11. **Adaptation capabilities:** L0 stable; L1/L2 may surface badge priority but must never hide critical severity text.
12. **Data integrity:** Displays host-provided status verbatim; never infers or upgrades severity.
13. **Testing requirements:** All 5 tones in light & dark themes; contrast check; text-present assertion; 200% font scale wrap check.
14. **Explicit exclusions:** No pulsing animations, no unverified translucent alpha backgrounds as default, no click/toggle business logic.

### 3.3 `UniPanel`
1. **Identity and purpose:** Shared structural surface grouping related content, optional header, and optional action slot.
2. **Anatomy:** Surface container + optional header (`title`, `supportingText`, `actions`) + content slot.
3. **API contract (implemented canonical signature):** `title: String? = null`, `modifier: Modifier = Modifier`, `supportingText: String? = null`, `variant: UniPanelVariant = Standard`, `actions: (@Composable () -> Unit)? = null`, `onClick: (() -> Unit)? = null`, `content: @Composable () -> Unit`. The implemented variants are `Standard`, `Elevated`, and `Interactive`; `Contextual` is not implemented and is not part of the current API.
4. **Variants:** `Standard` (outlined low elevation), `Elevated` (raised), `Interactive` (clickable surface).
5. **States:** `Default`; `Focused` and `Pressed` are platform interaction states for `Interactive` only.
6. **Interaction model:** Static for `Standard` and `Elevated`; `Interactive` requires a non-null `onClick`. Non-interactive variants reject a supplied `onClick`. Interactive panels enforce a minimum 48.dp height.
7. **Semantic colors:** `colorScheme.surface` / `outlineVariant` / `onSurface` / `onSurfaceVariant`.
8. **Typography and spacing:** Title `titleMedium` (`SemiBold`); supporting `bodySmall`; padding `UniDimensions.SpaceLg`; inner spacing `UniDimensions.SpaceMd`; shape `MaterialTheme.shapes.large`; elevation `UniElevation.Low` / `Raised`.
9. **Responsive behaviour:** Fills parent constraint width; header content is laid out in a row and requires narrow-width/large-font visual qualification.
10. **Accessibility:** Interactive variant exposes `Role.Button` and a 48.dp minimum height. Heading semantics and action-slot traversal remain qualification items.
11. **Adaptation capabilities:** L0 stable; L1 annotation; L2 contextual placement by the host. No adaptive state machine is embedded.
12. **Data integrity:** Pure container; never filters, transforms, or hides critical nested content silently.
13. **Testing requirements:** Headerless/header/action-slot rendering; all implemented variants; interactive click intent; rejection of invalid callback/variant combinations; narrow-width and large-font qualification.
14. **Explicit exclusions:** No nested-panel grids for tabular data, no built-in networking/state caching.

### 3.4 `UniMetricCard`
1. **Identity and purpose:** Displays one host-supplied KPI value with supporting context and optional unit/trend.
2. **Anatomy:** `UniPanel` base + label/title + state-dependent content; Normal state shows value, optional unit, supporting badge and optional trend.
3. **API contract (implemented signature):** `label: String`, `value: String`, `supporting: String`, `modifier: Modifier = Modifier`, `accent: Color = UniColors.Primary`, `semanticLabel: String = "$label KPI"`, `unit: String? = null`, `trend: UniMetricTrend? = null`, `state: UniMetricState = Normal`. There is no `variant` parameter or separate `supportingText` parameter in the current implementation.
4. **Variants:** No card variants are currently implemented.
5. **States:** `Normal`, `Loading`, `Empty`, `Error`, `Offline`, `Stale`.
6. **Interaction model:** Read-only information card.
7. **Semantic colors:** Surface from `UniPanel`; trend uses semantic success/danger based on the host-provided `isPositive`; accent is used only for the supporting badge.
8. **Typography and spacing:** Value `headlineSmall` (`Bold`); unit `bodySmall`; label `titleMedium`; supporting `labelMedium`; spacing uses `UniDimensions`.
9. **Responsive behaviour:** No fixed card height; value/unit and supporting/trend rows need narrow-width and large-font qualification.
10. **Accessibility:** Value exposes the supplied `semanticLabel`; the full card is not currently merged into one semantic announcement.
11. **Adaptation capabilities:** L0 stable; host may emphasize or reorder the card without altering its value/state.
12. **Data integrity:** Formats/displays supplied strings only; performs no business metric calculation or unit conversion.
13. **Testing requirements:** All six states; unit/trend presence; semantic label; light/dark; narrow width and large font.
14. **Explicit exclusions:** No currency/unit conversion, no sparkline chart engine, no click-to-mutate action.

### 3.5 `UniAttentionItem`
1. **Identity and purpose:** Surfaces an operational item needing attention with explicit severity, explanation, optional timestamp, and optional action.
2. **Anatomy:** Severity marker + content column (`title`, `detail`, optional `timestamp`) + severity badge + optional action slot.
3. **API contract (implemented signature):** `title: String`, `detail: String`, `severity: String`, `tint: Color = UniColors.Warning`, `modifier: Modifier = Modifier`, `severityLevel: UniAttentionSeverity? = null`, `timestamp: String? = null`, `action: (@Composable () -> Unit)? = null`.
4. **Severity levels:** `UniAttentionSeverity.Critical`, `High`, `Medium`, `Low`, `Info`. When `severityLevel` is null, the supplied `tint` is used for the badge and marker. When non-null, the semantic badge tone is derived from the enum; the marker still uses the supplied `tint`.
5. **States:** Static item; optional action is caller-provided content. No built-in loading/dismissal state.
6. **Interaction model:** The item itself is non-interactive; an optional action composable may provide its own interaction.
7. **Semantic colors:** Enum mapping: Critical/High → Danger, Medium → Warning, Low → Success, Info → Neutral. The marker and badge use the same semantic tone when `severityLevel` is supplied; legacy null-level calls retain the supplied `tint`.
8. **Typography and spacing:** Title `bodyMedium` (`SemiBold`), detail/timestamp `bodySmall`; spacing uses `UniDimensions`; marker is 10.dp.
9. **Responsive behaviour:** Current implementation keeps content, badge and action in one row; narrow-width/large-font stacking is not yet implemented or qualified.
10. **Accessibility:** Exposes a combined content description containing severity, title, detail and optional timestamp; nested badge/action traversal requires qualification.
11. **Adaptation capabilities:** Host may highlight/reorder; no severity inference or prioritization engine is embedded.
12. **Data integrity:** Displays host-provided severity and timestamp verbatim; cannot dismiss or resolve underlying business alerts.
13. **Testing requirements:** Enum mapping, timestamp present/absent, action visibility/focusability, semantic announcement and narrow-width qualification.
14. **Explicit exclusions:** No auto-dismiss timers, no swipe-to-delete mutation, no alert prioritization engine.

### 3.6 `UniDataRow`
1. **Identity and purpose:** Structured operational row for lists, inventory, batches, and records across domains (UniRetail, UniMed, UniGuard).
2. **Anatomy:** Primary column (`title`, `supportingText`) + trailing column (`value`, `status` badge) + optional selection indicator.
3. **API contract:** `title: String`, `supportingText: String`, `value: String`, `status: String`, `statusTone: UniSemanticTone = Neutral`, `variant: Standard | Selectable | Actionable | Compact`, `selected: Boolean = false`, `enabled: Boolean = true`, `onClick: (() -> Unit)? = null`, `modifier: Modifier = Modifier`.
   - Default `statusTone` is `Neutral` (never `Success`) so an omitted/unclassified status cannot falsely appear successful.
4. **Variants:** `Standard`, `Selectable`, `Actionable`, `Compact`.
5. **States:** `Default`, `Selected`, `Disabled`, `Focused`, `Pressed` (for interactive variants).
6. **Interaction model:**
   - `Standard` and `Compact`: strictly non-interactive (no click action; `onClick` is ignored/disallowed).
   - `Selectable` and `Actionable`: require a non-null `onClick` when `enabled = true` to emit selection/open intent.
   - When `enabled = false`, rows MUST NOT emit interaction intents under any variant.
7. **Semantic colors:** `onSurface`/`onSurfaceVariant` for text; `colorScheme.primaryContainer` highlight for `Selected`; `statusTone` from `UniTheme.semanticColors`.
8. **Typography and spacing:** Title `bodyLarge` (`SemiBold`), supporting `bodySmall`, value `titleMedium` (`Bold`); spacing `UniDimensions.SpaceXs` / `SpaceSm` / `SpaceMd`; interactive variants enforce a 48.dp minimum height.
9. **Responsive behaviour:** Uses `BoxWithConstraints` or adaptive stacking so `value` + `status` wrap below `title` on narrow widths / 200% font scale rather than clipping or squeezing the title.
10. **Accessibility:** Single coherent announcement (`title`, `supportingText`, `value`, `status`); `selected` state semantics for `Selectable`; `Role.Button` for `Actionable`; `disabled` state semantics when `!enabled`.
11. **Adaptation capabilities:** L0 stable; L1 highlight; L2 `Compact` density mode hiding optional secondary metadata while preserving record identity (`title`), `value`, and `status`.
12. **Data integrity:** Never edits, calculates, or commits record quantities/values.
13. **Testing requirements:** All 4 variants; `selected`/`disabled` semantics; light/dark themes; narrow width & 200% font scale reflow; reuse checks with distinct synthetic record shapes.
14. **Explicit exclusions:** No pagination, no sorting/filtering logic, no inline DB editing, no product-specific fields (SKU, batch, expiry) hardcoded into component API.


---

## 4. Implementation trace (2026-12-21)

| Work package | Source | Authored evidence | Runtime status |
|---|---|---|---|
| P2.3.1 semantic theme + contracts | `UniSemanticColors.kt`, `UniDesignTheme.kt`, this contract | `UniSemanticColorsTest.kt`; token validator reported PASS | Previous local unit/compile results are reported by the implementation log; connected device tests not executed |
| P2.3.2 labelled and icon-only actions | `UniComponents.kt` — `UniActionButton`, `UniIconActionButton` | `UniCoreActionAndStatusTest.kt` | Not executed in this GitHub-only pass |
| P2.3.3 semantic status badge | `UniComponents.kt` — `UniStatusBadge`, `UniSemanticTone` | `UniCoreActionAndStatusTest.kt` | Not executed in this GitHub-only pass |

**Qualification boundary:** Source and tests are authored/committed, not build-verified here. The legacy custom-`tint` badge overload remains solely for source compatibility; its translucent compositing is not the qualified semantic default. No WCAG certification or connected-device pass is claimed.


## 5. P2.3.4–P2.3.7 implementation trace (2026-12-21)

| Work package | Delivered API | Contract boundary |
|---|---|---|
| P2.3.4 Panel | `UniPanel`: nullable optional title, supporting text, actions slot, Standard/Elevated/Interactive variants, optional click intent | Headerless panels supported; Interactive requires an explicit callback; no domain logic |
| P2.3.5 MetricCard | `UniMetricCard`: optional unit, structured `UniMetricTrend`, Normal/Loading/Empty/Error states | Displays supplied values only; no metric calculations |
| P2.3.6 AttentionItem | `UniAttentionItem`: severity level, timestamp, optional action slot | Severity is labelled; status color is supplementary; callback remains host-owned |
| P2.3.7 DataRow | `UniDataRow`: Standard/Selectable/Actionable/Compact variants, selected/enabled/click intent, semantic status tone | Standard/Compact remain noninteractive; enabled Selectable/Actionable require callback; disabled rows never emit intent |

**Compatibility notes:** Existing positional/named call sites remain supported. The legacy custom-tint status-badge path remains available for callers not yet migrated; it is not the qualified default. `UniDataRow.statusTint` is nullable so new callers get semantic Neutral by default while explicit legacy tint calls remain supported.

**Verification:** `UniComponentFamiliesTest.kt` adds seven Compose instrumentation tests for headerless/interactive panels, metric states/trend, attention timestamp/action, selectable row intent, standard non-interaction and disabled row guard. Tests are authored and committed, not yet claimed as passing. GitHub Actions on the final branch head is the required build/test evidence; connected device and manual accessibility/visual checks remain separate gates.


### P2.3.8 — Interactive component catalogue

- Added `UniComponentCatalogueScreen` and exposed it as a localized Components destination in the showcase navigation (English, Hindi and Arabic).
- Demonstrates all action variants, icon-only action, semantic status tones, panel variants/headerless panel, metric trend and states, attention severity/timestamp/action, and selectable data rows.
- Local interactions update only demonstration presentation state (intent count, panel expansion, selected sample row); no business records or transaction side effects exist.
- Metric examples use a compact vertical layout below 600dp and a two-column layout at/above 600dp.
- Added `UniComponentCatalogueScreenTest.kt` for navigation reachability and local interaction behavior.
- Catalogue implementation and tests are committed; final-head build, emulator, visual and accessibility qualification remain pending.


### P2.3 catalog governance and provenance

- Catalog stable IDs are machine identifiers (`uni.*`), independent of localized display labels. Each definition carries a component version and lifecycle state.
- Deprecated definitions are not rendered; unknown/deprecated IDs resolve to Unsupported and use `UnsupportedComponentFallback`. Replacement IDs are explicit metadata, not implicit runtime substitutions.
- The catalogue preview uses deterministic local fixtures. It is a visual reference, not production business data.
- `UniSuggestedContentNotice` marks AI/generated suggestions with explicit “Suggestion” provenance and “not authoritative business data” wording. Authoritative records must not be visually conflated with suggestions.
- Repeated data rows must be hosted in keyed collections using immutable domain IDs (e.g. `LazyColumn { items(records, key = { it.id }) { ... } }`). Never key by position or mutable display text; state must remain attached to the same record after reordering.
