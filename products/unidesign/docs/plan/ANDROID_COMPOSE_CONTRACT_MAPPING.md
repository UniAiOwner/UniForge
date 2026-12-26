# UniDesign — Android Jetpack Compose Contract Mapping

**Version:** 1.0.0-draft  
**Research snapshot:** 2026-12-21  
**Status:** Native mapping proposal; no production implementation or dependency adoption authorized.

## 1. Executive recommendation

Map UniDesign's semantic contracts to a thin Kotlin/Jetpack Compose adapter built primarily from stable Compose Foundation and Material 3 primitives. Keep UniDesign semantics and tokens independent from Material 3 so the visual identity is not locked to one component skin.

Use native Compose for the first showcase. Keep A2UI as an isolated experiment; it is not required by this mapping. Do not introduce a second state framework, custom layout engine or broad cross-platform abstraction before the showcase demonstrates a real need.

UniDesign owns semantic contracts, tokens, adaptation permissions and conformance. Compose owns Android rendering and interaction mechanics. The host application owns business state, authorization and transaction truth.

## 2. Verified implementation rules

### 2.1 State and unidirectional data flow

- State flows down as immutable values; user events flow upward as typed callbacks/intents.
- Keep ephemeral interaction state local only when no other component needs to observe or restore it.
- Hoist screen/workflow state to a screen state holder or ViewModel when it must survive navigation/configuration changes or be shared.
- Use rememberSaveable only for small UI state appropriate to save/restore; it is not a persistence layer for business records.
- Use stable semantic IDs for repeated content and keys in lazy layouts. Never use list index as identity for stateful business rows.
- Keep Compose MutableState and UI models out of the authoritative domain/transaction boundary.

Official guidance: https://developer.android.com/develop/ui/compose/state  
https://developer.android.com/develop/ui/compose/state-hoisting

### 2.2 Layout and adaptive behaviour

- Use available window size and actual constraints, not device-model guesses.
- Use window size classes and adaptive layout guidance for top-level navigation and canonical list-detail/supporting-pane patterns.
- Use BoxWithConstraints or custom Layout only when local constraints genuinely determine composition.
- Keep component-level reflow local; reserve app-level navigation changes for the app shell.
- Test split-screen, fold/unfold, rotation, desktop window resizing and large font scale.
- Density adaptation is not the same as window-size adaptation. A narrow window does not authorize hiding essential information.

Official guidance: https://developer.android.com/develop/ui/compose/build-adaptive-apps

### 2.3 Accessibility and semantics

- Prefer built-in Material/Foundation components because they provide expected semantics and interaction patterns.
- For custom compositions, use Modifier.semantics, contentDescription, stateDescription, heading semantics and custom actions only where defaults are insufficient.
- Use clearAndSetSemantics sparingly; do not erase child meaning without equivalent accessible information.
- Expose labels, error descriptions, selected/checked state and progress programmatically.
- Test the semantics tree and actual TalkBack/keyboard/switch access; screenshots alone do not prove accessibility.
- Support font scaling, focus order, keyboard navigation, touch exploration and reduced motion.

Official guidance: https://developer.android.com/develop/ui/compose/accessibility  
https://developer.android.com/develop/ui/compose/accessibility/semantics

### 2.4 Lists, identity and performance

- Prefer LazyColumn, LazyRow and lazy grids for genuinely large/scrolling collections; use regular Column for small fixed content.
- Supply stable key values and meaningful contentType for heterogeneous lists.
- Preserve scroll state at the owning screen/workflow level.
- Avoid expensive calculations in composition; profile recomposition and frame performance rather than optimizing by assumption.

Official guidance: https://developer.android.com/develop/ui/compose/lists

## 3. Component mapping

| UniDesign contract | Compose implementation baseline | Adapter notes |
|---|---|---|
| C01 Button | Material 3 Button, FilledTonalButton, OutlinedButton, TextButton | Prefer button semantics. Emit intent callback. Host confirms success. |
| C02 Icon Button | IconButton, FilledIconButton, IconToggleButton | Require accessible name; tooltip is supplementary; preserve interactive target. |
| C03 Text/Numeric Input | TextField, OutlinedTextField; BasicTextField only when justified | Controlled value/onValueChange; KeyboardOptions; persistent label and associated error. |
| C04 Search | SearchBar/DockedSearchBar or text field plus suggestions | Explicit scope; suggestions are not actions; query state separate from result state. |
| C05 Select/Combobox | ExposedDropdownMenuBox, DropdownMenu, TextField or native picker | Explicit keyboard/focus behaviour and multi-select semantics; test semantics. |
| C06 Checkbox | Checkbox, TriStateCheckbox | Parent controls value; avoid double toggle handlers on label rows. |
| C07 Switch | Switch | Controlled state; emit change request; rollback if host rejects. |
| C08 Tabs | PrimaryTabRow, SecondaryTabRow, Tab | Stable tab IDs; do not switch context unexpectedly during editing. |
| C09 Badge | Badge, BadgedBox or semantic text label | Badge is not a control by default; status cannot be color-only. |
| C10 Status Indicator | Text, icon and semantics; AssistChip only when interactive/filter semantics apply | Include source/freshness for authoritative business status. |
| C11 Card | Card, ElevatedCard, OutlinedCard, Surface | Avoid giant clickable cards containing nested controls without deliberate semantics. |
| C12 Panel | Surface/Card plus adaptive Row/Column/Box; app-owned pane | Composition pattern, not necessarily a single Material widget. |
| C13 Dialog/Sheet | AlertDialog, BasicAlertDialog, ModalBottomSheet | Test modal focus, back/dismiss, return focus and confirmation content. |
| C14 Navigation | NavigationBar, NavigationRail, NavigationDrawer and adaptive navigation patterns | App shell selects form from window class; stable destination IDs. |
| C15 Metric/KPI | Text, Row/Column, Surface, optional ProgressIndicator | Domain semantic component; preserve unit, timeframe, baseline and freshness. |
| C16 Chart | Dedicated chart renderer or custom Canvas with semantics and table alternative | No library selected. Evaluate licensing, accessibility, performance and interaction first. |
| C17 Data Table | DataTable where scale fits; lazy row/grid composition for larger datasets | Material DataTable is not a scalable virtualized grid by default. |
| C18 List | LazyColumn, LazyRow, lazy grids; ListItem for common rows | Stable keys, contentType and hoisted scroll state. |
| C19 Assistant Surface | Surface, adaptive pane, LazyColumn, input and status components | Compose from primitives; streaming must not steal focus; provide stop and fallback. |
| C20 Suggestion/Approval | Card/Surface, Dialog/Sheet and explicit action buttons | Proposal, authorization, execution and confirmed outcome are separate states. |

This is a semantic mapping, not a claim that every contract is a one-to-one Material wrapper.

## 4. Suggested Android module boundaries

Keep the first implementation deliberately small:

- :unidesign-tokens — semantic color, type, spacing, shape, motion and density tokens; no business logic.
- :unidesign-compose — public semantic composables and state/event contracts.
- :unidesign-compose-material3 — optional Material 3-backed implementation of semantic contracts.
- :unidesign-showcase — reference app, previews, sample states and accessibility tests.

Do not create runtime, AI, protocol-adapter or cross-platform modules yet. Earn those boundaries through evidence. Keep host business/domain modules outside the design system.

Illustrative API only:

    @Composable
    fun UniButton(
        label: String,
        onActivate: () -> Unit,
        modifier: Modifier = Modifier,
        enabled: Boolean = true,
        loading: Boolean = false,
        variant: UniButtonVariant = UniButtonVariant.Primary,
    )

These signatures are examples, not frozen API decisions. Avoid exposing arbitrary composable lambdas in every component until slot needs and catalog governance are clear.

## 5. State ownership pattern

    Host / ViewModel state
             |
             v
    Immutable screen UI state
             |
             v
    UniDesign semantic composables
             |
             v
    Native Compose / Material 3 renderer

    User interaction
             |
             v
    Typed UI intent callback
             |
             v
    Host use case + validation + authorization
             |
             v
    Authoritative result
             |
             v
    Updated screen UI state

Presentation state may be owned by a screen state holder when it affects multiple components. Domain state and transaction outcomes must never be inferred from a local animation, click or optimistic UI flag.

## 6. Initial implementation order

1. Tokens and theme bridge.
2. Button, Icon Button, Badge, Status Indicator.
3. Text/Numeric Input and Search.
4. Card and Panel.
5. Navigation shell with responsive destinations.
6. List with stable keys and state restoration.
7. Metric/KPI.
8. Dialog/Sheet and Suggestion/Approval.
9. Assistant Surface.
10. Chart and Data Table after selecting and validating rendering strategies.

Start with previews and deterministic sample states. Add Compose UI tests, semantics assertions, screenshot tests and manual accessibility checks.

## 7. Required verification matrix

| Area | Minimum evidence before showcase exit |
|---|---|
| API correctness | Compile against pinned stable Compose/Material 3 versions; no alpha A2UI dependency required |
| State | Hoisted state, configuration recreation, navigation return and appropriate save/restore |
| Identity | Insert/remove/reorder rows without state migrating between records |
| Accessibility | Semantics assertions, TalkBack, keyboard, switch access, focus order and text scaling |
| Adaptive | Compact/medium/expanded windows, split-screen, foldable posture and resizing |
| Visual | Light/dark, contrast, large font, localization and RTL |
| Resilience | Empty/loading/error/stale/offline and no-agent baseline |
| Safety | Presentation events cannot call privileged operations directly; host authorization tested |
| Performance | Baseline first render, scroll, recomposition and memory profile on representative devices |

## 8. Open technical decisions

1. Pin exact Compose BOM and Material 3 stable versions when implementation branch and target SDK are selected.
2. Decide whether SearchBar or custom search composition best fits the flagship.
3. Select chart strategy after requirements and accessibility evaluation.
4. Determine whether table use cases need a dedicated grid dependency or domain-specific lazy layout.
5. Confirm adaptive navigation APIs and minimum supported Android version.
6. Decide public module/API visibility after the first showcase demonstrates stable reuse.

## 9. Research sources

- Compose state: https://developer.android.com/develop/ui/compose/state
- State hoisting: https://developer.android.com/develop/ui/compose/state-hoisting
- Adaptive apps: https://developer.android.com/develop/ui/compose/build-adaptive-apps
- Compose semantics: https://developer.android.com/develop/ui/compose/accessibility/semantics
- Compose accessibility: https://developer.android.com/develop/ui/compose/accessibility
- Lazy lists and grids: https://developer.android.com/develop/ui/compose/lists
- Compose documentation hub: https://developer.android.com/develop/ui/compose/documentation
- A2UI Android feasibility: A2UI_ANDROID_FEASIBILITY.md

## 10. Limitations

This is a documentation-level mapping based on official Android developer documentation current at the research snapshot. It is not a compiled implementation, exhaustive API signature audit, performance benchmark, accessibility certification or dependency lockfile. API availability can vary by Compose/Material 3 version and minimum Android target. Verify exact symbols and versions during isolated showcase implementation.
