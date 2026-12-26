## Current governing P2 plan

Use [P2_EXECUTION_PLAN.md](../plan/P2_EXECUTION_PLAN.md) as the current operational baseline for P2 scope, sequencing and exit gates. This backlog records implementation evidence and must be reconciled against the plan; older subsection status labels (including earlier 21-pair / 19-dark-role snapshots) are preserved strictly as historical records.

**Current status (2026-12-23):** The top-of-file 2026-12-21 baseline is historical. Current P2.0–P2.9 evidence and disposition are in [P2_EXIT_REVIEW.md](P2_EXIT_REVIEW.md); P2 remains in progress because the on-device Compose instrumentation host fails to expose a hierarchy, and visual/manual gates remain open.

### Current latest baseline (2026-12-21 — P2.3.1 contract corrections applied)
- **Token registry (`design/tokens/unidesign.tokens.json` v0.2.0):** `29` light color roles, `27` dark color roles (including dark `success`, `warning`, `info`, `danger` and `on*`), `28` validated WCAG contrast pairs. Validator: `python3 tools/validate_design_tokens.py` **PASS**.
- **Semantic theme foundation:** `UniSemanticColors.kt` bound strictly to `UniColors` via `UniDesignTheme`.
- **Component contracts (`docs/design/UNIDESIGN_COMPONENT_CONTRACTS.md`):** 6 families × 14 fields. P2.3.1 contract baseline is **frozen**. P2.3.2–P2.3.7 component source is implemented and authored Compose tests are committed; execution qualification remains pending. `UniPanel` has one nullable-title canonical API; `UniDataRow` uses semantic Neutral by default and explicit interaction invariants.
- **Verification boundary:** Token validator, Kotlin compilation, unit tests (`UniSemanticColorsTest` + `ExampleUnitTest`), and AndroidTest compilation (`28` authored instrumentation tests) **PASS** locally. Connected device execution (`:app:connectedDebugAndroidTest`) is **NOT EXECUTED** (qualification pending).


## P2.2 follow-up — Responsive inventory and resilient states

**Status:** Source and authored tests committed; execution still pending.

### Added
- Inventory metric cards switch from a compact vertical stack to a two-column row at 600dp available width.
- Product rows expose a stable SKU-based test tag and a combined accessible description containing product, SKU, on-hand quantity and reorder threshold.
- Search with no matches now renders a dedicated, test-addressable empty state with recovery guidance.
- Added tests for the empty state and Inventory availability across Compact, Medium and Expanded showcase window classes.

### Still not verified
- No Gradle compile or test execution was performed in this environment.
- The window-class test verifies destination and content presence; it does not prove pixel-perfect breakpoints, overflow-free rendering or usability at every width.
- TalkBack traversal, touch target measurements, 200% font scale on Inventory, RTL inventory layout and contrast remain manual/automated qualification work.
- No real data, persistence, loading, offline or server-error state is implemented yet.

### Next implementation slice
- Extract an accessible product-row component with compact and expanded presentations.
- Add explicit loading/offline/error state components with recovery actions.
- Add Inventory large-font and RTL tests.
- Then proceed to the mobile POS cart and bill-preview workflow.

## P2.2 — Inventory workflow vertical slice

**Status:** Source implementation and authored interaction tests committed; build and runtime verification pending.

### Implemented
- Products destination now opens a mobile-first Inventory screen rather than the generic placeholder.
- Local illustrative catalogue with SKU, supplier, on-hand quantity and reorder threshold.
- Search by product name or SKU; low-stock filter; selected-item detail expansion.
- Replenishment draft preview with an explicit statement that no purchase order or stock mutation occurs.
- Uses shared UniMetricCard, UniPanel, UniAttentionItem, UniStatusBadge and UniActionButton primitives.
- Stable semantics tag for inventory search.
- Added authored instrumentation coverage for inventory navigation, draft preview guardrail and search filtering.

### Scope and safety boundary
- All catalogue values are hard-coded illustrative sample data.
- No Room/Firebase repository, supplier API, purchase order, inventory mutation, authorization or real transaction is connected.
- The draft button prepares only a local preview state. It does not submit or save a purchase order.
- This is a vertical-slice prototype, not a production inventory feature.

### Verification
- Source files and current branch heads were re-fetched after edits.
- Tests are authored but have not been run. No build, emulator, accessibility or visual-regression pass is claimed.
- Hosted CI/emulator work remains deferred until the user can verify on their laptop.

### Next
1. Improve responsive information layout for expanded widths and phone text scaling.
2. Add explicit product detail semantics and a proper accessible data-row pattern.
3. Add empty, no-results, loading, offline and error visual states.
4. Continue to POS workflow only after this inventory slice is reviewed and verified.

## P2 implementation progress — first Compose foundation slice

**Branch:** `feature/unidesign-showcase-v0.1`
**Status:** Source changes committed; compilation and instrumentation execution not yet verified.

### Delivered in this slice
- Replaced the prototype's violet-primary Material 3 scheme with Warm Editorial semantic seed tokens: warm canvas/surfaces, terracotta primary, evergreen secondary, peach/sage/marigold supporting accents and distinct status roles.
- Added an independently composed dark semantic scheme rather than mechanically inverting light colors.
- Added shared shape tokens (6/10/14/20/28dp) and retained Material typography defaults pending typeface licensing/script-coverage validation.
- Refined shared Compose primitives: outcome-labelled primary action, secondary action, text-labelled status badge, status indicator, semantic panel, metric card and attention item.
- Added authored theme regression tests for light and dark semantic mappings.

### Explicit limitations
- Candidate color values have not been measured against WCAG contrast requirements; do not call them accessibility-certified or production-frozen.
- Typeface family remains system default; Inter/Manrope are not bundled.
- Existing showcase dashboard still contains reference/sample values and placeholder destinations; no live retail data or transaction workflow is connected.
- Tests are authored only. No claim that Gradle compilation, instrumentation, TalkBack, font-scale, RTL or visual regression passed.
- Hosted emulator/CI investigation remains deferred until the user's laptop verification window.

### Next P2 tasks
1. Integrate the new metric and attention primitives into the showcase without changing business semantics.
2. Add stable list/table and assistant proposal/outcome components.
3. Add theme/token preview and contrast measurement evidence.
4. Implement the UniDesign Business Space showcase and responsive task-first states with synthetic, host-neutral fixtures.
5. Verify compilation and tests locally before promoting any component to the trusted catalog.

# UniDesign Showcase — Requirements Traceability & Implementation Backlog

**Baseline:** `feature/unidesign-showcase-v0.1`
**Reviewed head:** source snapshot on `feature/unidesign-showcase-v0.1` (2026-12-23; changes uncommitted)
**Review date:** 2026-12-23
**Status:** Evidence-based working backlog; UniDesign Business Space implementation in progress; local compile and JVM unit-test evidence recorded below; no phase exit is implied.

## 1. Executive assessment

The branch is a useful native Compose vertical slice, not yet a qualified design-system showcase. It demonstrates a dashboard, a small semantic component layer, light/dark theme mappings, compact/wide reflow, a bounded L1 suggestion surface, and basic Compose UI assertions.

The repository's roadmap and component specifications require substantially more evidence before P2.2/P2.3 can exit. The current implementation does not yet demonstrate configuration/process restoration, stable identity under collection mutation, complete accessibility interaction, contrast verification, localization/RTL, reduced motion, resilience states, or an independently reusable module/API boundary. The first Issue #2 implementation slice adds stable destination IDs, compact bottom navigation, medium/expanded navigation rail, width-based app-shell classification, saveable selected-destination and priority-feedback state, and destination semantics. A second test slice covers saved-instance-state restoration and destination identity through a compact-to-expanded reflow. A further authored test specifically checks that the Overview scroll position is restored by the saveable-state mechanism. Twenty-two instrumentation test methods are authored; they remain unexecuted until local laptop emulator verification. The screen uses a `SaveableStateHolder` keyed by stable destination ID so each destination retains its own saveable scroll position. Focus continuity across the structural switch between compact bottom navigation and medium/expanded rail remains unqualified.

**Verification is intentionally deferred.** The latest emulator-based workflow attempt reached the build/unit-test stage but its emulator UI-test stage failed because the hosted runner could not provide hardware CPU acceleration. Per the user's direction, CI/emulator failures are parked for later laptop work. No instrumentation pass or acceptance-criteria completion is claimed.

## 2. Traceability matrix

| Plan requirement | Source | Current implementation evidence | Status | Next evidence required |
|---|---|---|---|---|
| Native Android Compose renderer | ANDROID_COMPOSE_CONTRACT_MAPPING §1–2; ROADMAP P2.2 | Kotlin/Compose app and Material 3-backed semantic components | Partial | Successful CI compile against pinned stable dependencies |
| Semantic token/theme bridge | VISUAL_SYSTEM_SPECIFICATION §2–3; ROADMAP P2 | Light/dark Material color schemes and candidate color constants | Partial | Full semantic token families, measured contrast matrix, theme tests |
| First component subset | COMPONENT_ARCHITECTURE §7; COMPONENT_ANATOMY_STATE_MATRIX | Button, badge, status indicator, panel | Partial | Contracts, variants, state coverage, component tests and accessibility checks |
| Adaptive window behaviour | ANDROID_COMPOSE_CONTRACT_MAPPING §2.2; VISUAL_SYSTEM_SPECIFICATION §10 | App-shell width classes: compact <600dp, medium 600–839dp, expanded ≥840dp; compact bottom bar and medium/expanded rail | Partial | Verify on device/window resizing; split-screen, foldable, font-scale and localization tests |
| Stable navigation identity | COMPONENT_ANATOMY_STATE_MATRIX C14; ANDROID_COMPOSE_CONTRACT_MAPPING C14 | Stable semantic destination IDs; functional selection; compact bottom bar and medium/expanded rail; navigation item semantics | Partial | Execute instrumentation tests; verify back-stack policy and state restoration after activity recreation |
| Presentation state isolation | MASTER_PLAN §7; COMPONENT_ARCHITECTURE §5 | `ShowcaseUiState` contains only selected destination ID and priority-feedback flag; `ShowcaseUiEvent` reducer changes only those presentation fields; destination placeholders explicitly contain no business/transaction integration | Partial | Execute reducer/UI tests; add host-boundary evidence when a real host/domain integration exists |
| L0 stable fallback and bounded L1 | MASTER_PLAN §6; ROADMAP P2.3 | L0 dashboard plus static L1-labelled suggestion text | Partial | Explicit sample provenance/status, no-network test, dismissal/override and no false-authority test |
| Accessibility semantics | ANDROID_COMPOSE_CONTRACT_MAPPING §2.3; COMPONENT_ARCHITECTURE §4 | Stable navigation content descriptions and selected-state semantics; focus continuity across bottom-bar/rail replacement is not yet verified | Partial | Semantics tree coverage, TalkBack/keyboard/switch manual audit, focus order, touch targets, large text, and defined focus policy across reflow |
| Visual/token conformance | VISUAL_CONSTITUTION §12; VISUAL_SYSTEM_SPECIFICATION §11 | Candidate colors and shape values | Not verified | Contrast measurements, dark-theme review, high-contrast, RTL and localization evidence |
| State preservation | ANDROID_COMPOSE_CONTRACT_MAPPING §2.1; COMPONENT_ARCHITECTURE §6 | Saveable destination/feedback state plus per-destination `SaveableStateProvider` and saveable scroll state; authored UI test checks overview scroll restoration after leaving and returning | Partial | Execute tests; verify activity recreation, reflow scroll policy, and focus restoration/traversal |
| Resilience | ARCHITECTURE §6; VISUAL_SYSTEM_SPECIFICATION §10–11 | Static local sample; no explicit empty/loading/error/stale states | Partial | Deterministic state fixtures and offline/host-failure fallback tests |
| Performance and outcomes | ARCHITECTURE §9; ROADMAP P2/P6 | No profiling or user study | Not started | Baseline render/scroll/recomposition profile; task baseline before adaptive claims |

## 3. Prioritized backlog

### P0 — Restore trustworthy CI evidence (parked until local laptop verification)

**Status:** Per the user's explicit direction, CI/emulator investigation is deferred until laptop access. Do not spend the current implementation cycle polling or changing hosted emulator configuration.

**Known prior issue:** an earlier workflow failed during emulator startup because hosted runner CPU acceleration was unavailable. The exact current branch-head status must be rechecked when this work is resumed.

**Scope**
- Remove obsolete `tools` from SDK package installation; install only required current packages (at minimum platform-tools and Android platform/build-tools for compileSdk 36).
- Pin/verify SDK platform and build-tools explicitly.
- Keep JDK 17 and Gradle 8.13 unless compatibility evidence requires a change.
- Re-run unit tests, debug APK build and emulator Compose tests.
- Record exact run URL, commit SHA, task outcomes and artifacts.

**Acceptance**
- CI reaches Gradle.
- `:app:testDebugUnitTest`, `:app:assembleDebug`, and `:app:connectedDebugAndroidTest` all pass on the same branch head.
- No phase claim based solely on a green workflow whose relevant tasks were skipped.

### P1 — Close native showcase correctness gaps

**Scope**
- Replace hard-coded threshold-only layout logic with an app-shell adaptive strategy using available window classes/constraints; retain stable navigation destinations in compact and expanded layouts.
- Keep screen presentation state in an explicit saveable state holder; model UI callbacks as presentation intents and prove reducer isolation from non-presentation state.
- Add tests for narrow, medium and expanded windows; navigation identity; saved-instance-state restoration; adaptive reflow; rotation/recreation; text scaling; RTL/localized long labels.
- Add semantic tests for headings, roles, status text, touch targets and focus order. Define focus behaviour when compact bottom navigation is replaced by a rail; do not forcibly steal focus during reflow. Document manual TalkBack, keyboard and switch-access checks.
- Test suggestion states as proposal-only; ensure no click/label can be mistaken for host-confirmed execution.

**Acceptance**
- State and identity invariants in COMPONENT_ARCHITECTURE §§5–6 and cross-component tests are evidenced.
- Essential navigation and information remain available across window changes.
- User-entered state/focus/scroll is preserved for supported transitions.
- Accessibility checklist has automated and manual evidence, not screenshot-only claims.

### P1 — Verify visual system foundations

**Scope**
- Implement semantic token roles rather than only a small set of raw color constants.
- Measure foreground/background contrast for text, controls, focus, borders and status in light/dark modes.
- Add font-scale, high-contrast, reduced-motion and dark-theme checks.
- Validate the user-approved Warm Editorial direction (warm ivory, terracotta, peach, sage, muted marigold and deep evergreen) against actual rendered screens; do not freeze candidate values prematurely.

**Acceptance**
- Token matrix records values, semantic role, foreground/background pair, measured ratio, applicable requirement and pass/fail.
- No essential text or status relies on unverified muted/soft accent colors.
- Visual specification remains platform-adaptive rather than forcing a single decorative material.

### P2 — Establish reusable component conformance baseline

**Scope**
- Select only the first justified components from Batch 1; do not attempt all 20 families.
- Complete component contracts for each implemented component: identity, purpose, anatomy, inputs/events, variants, states, accessibility, responsive/density, adaptation, security, tests and fallback.
- Add stable semantic IDs and interaction tests where relevant.
- Keep domain/transaction authority in the host; no custom runtime, Experience IR, A2UI dependency or cross-platform abstraction until a demonstrated gap exists.

**Acceptance**
- Each shipped component has a traceable contract and automated test set.
- Unknown/unsupported states have safe fallback.
- Public module boundaries are introduced only after a second real consumer or clear reuse requirement exists.

## 4. Deliberate non-goals for this iteration

- No UniAER runtime or autonomous adaptation engine.
- No custom Experience IR or wire protocol.
- No A2UI production dependency.
- No generated executable UI or AI-controlled transaction flow.
- No web/desktop renderer.
- No broad 20-component implementation sprint.
- No production conformance or accessibility certification claim.

## 5. Recommended execution order

1. P1 visual identity: compare three controlled visual territories and qualify desktop/mobile screen compositions.
2. P1 native correctness: navigation, window adaptation, state ownership/isolation, state preservation and accessibility.
3. P1 visual foundation: semantic tokens, contrast and theme verification.
4. P2 reusable component contract/conformance baseline.
5. Resume CI/emulator evidence on the user's laptop, then decide whether v0.1 meets its exit gate or needs a v0.2 scope.

## 6. Governance

- This backlog is subordinate to the migrated master plan and its decision register.
- Candidate architecture and token values remain hypotheses unless separately approved.
- Work stays on `feature/unidesign-showcase-v0.1`.
- Do not merge, release, or modify `main` without explicit approval.


## Focus and accessibility qualification — implementation policy

- Navigation destinations retain stable internal test identifiers (navigation-<destination-id>); these identifiers are not exposed as spoken labels.
- Material 3 navigation items retain their native label, click action and selected-state semantics. The showcase does not replace those semantics with an ID-shaped content description.
- Reflow policy: do not request focus, move focus, or programmatically transfer focus when compact bottom navigation is replaced by medium/expanded navigation rail. Preserve the selected destination; allow the platform/Compose focus system to handle structural replacement and subsequent traversal.
- Automated coverage authored: every canonical destination exposes a node, a click action and a visible human-readable label in compact, medium and expanded layouts; selecting Products exposes selected state. These assertions are authored and remain unexecuted. A separate StateRestorationTester case checks Overview scroll restoration after Compose saved-instance-state recreation. Additional authored coverage now exercises ActivityScenario recreation for selected destination, priority feedback and scroll; these tests are not yet executed, so real-device/process-death behaviour is not certified.
- Automated qualification now also includes a 2× font-scale composition, RTL layout direction, and Hindi navigation resources with longer labels. English, Hindi and Arabic navigation string resources are present. Manual verification still required on device: TalkBack announcement and traversal order; keyboard Tab/arrow traversal and visible focus indication; switch-access traversal; physical touch-target dimensions; actual Android system font-scale settings; locale switching through system settings; RTL visual order; focus behaviour during live compact ↔ expanded reflow.
- No accessibility certification or focus-continuity pass is claimed until automated tests run and the manual checks are recorded.


## Configuration, typography and localization — authored qualification

- Navigation destination labels now resolve from Android string resources rather than enum literals.
- Added default English, Hindi and Arabic navigation labels. Hindi labels intentionally exercise longer strings than the English baseline.
- Added Compose instrumentation cases for Hindi resource resolution, RTL layout direction, and a 2× font-scale composition.
- Added an ActivityScenario recreation case for selected destination, priority feedback and Overview scroll restoration. This is authored coverage only; it has not been executed.
- The app manifest declares supportsRtl=true; actual system-locale switching and visual RTL review remain manual/device checks.
- Current authored instrumentation test methods: **22** across the dashboard and Activity restoration test classes, verified by counting `@Test fun` declarations in the current source. None are claimed as passing.
- Process death, force-stop/relaunch persistence, TalkBack, keyboard/switch access, and physical touch-target dimensions remain unqualified.


## P2 execution audit link

**Scope clarification (2026-12-23):** Earlier backlog entries used UniRetail screens/POS as the P2 implementation target. That target is superseded: UniDesign Showcase and its Business Space are the active product. The supplied UniRetail screenshot is a visual-quality/composition reference only; consuming product repositories and systems remain out of scope. Historical source/test observations below retain their original dates and are not new verification.

The current source-level baseline and first P2.1 token findings are recorded in [P2_BASELINE_AUDIT_AND_PROGRESS.md](P2_BASELINE_AUDIT_AND_PROGRESS.md). Its 22-test inventory supersedes older counts in this backlog. Runtime qualification remains pending; no tests are represented as passing.


## P2.1 / P2.2 completion update — 2026-12-21

### P2.1 — Token system
- Canonical registry is now v0.2.0 with light/dark semantic color roles, shape, spacing, elevation, typography and motion families.
- Compose theme maps the semantic color roles and typography; shell and shared panel consume spacing/elevation tokens.
- Added a 21-pair light/dark text contrast matrix and `tools/validate_design_tokens.py` to check registry-to-Compose parity and recompute declared contrast ratios.
- Added [token system guide](../design/UNIDESIGN_TOKEN_SYSTEM.md).
- `python3 tools/validate_design_tokens.py` passed locally on 2026-12-21 (29 light and 19 dark color roles, 5 radii, 7 spacing values, 4 motion values, 10 typography roles, and 21 contrast pairs validated). Component-state compositing and manual visual/accessibility review remain pending.

### P2.2 — Universal Application Shell
- Added product-neutral `UniWindowClass`, navigation item contract, optional header slot and optional contextual panel slot.
- Contextual panel auto-places beside workspace when width permits and stacks below it otherwise.
- The current showcase consumes the shared shell's header and contextual slots. Product navigation identity, presentation state and content remain host-owned.
- Added six shell instrumentation tests.

### Current test inventory
- `DashboardScreenTest.kt`: 22 authored `@Test` methods.
- `UniversalAppShellTest.kt`: 6 authored `@Test` methods.
- **Total: 28 authored; 0 executed in this environment.** This is test inventory, not a passing test report.

**Disposition:** P2.1 and P2.2 implementation complete; runtime, accessibility and visual qualification pending. P2 overall remains IN PROGRESS. The hosted emulator/CI deferral remains unchanged.

### P2.3.1 — Component contracts and semantic theme foundation (2026-12-21)
- Preserved approved Warm Editorial light palette and brand tokens unchanged.
- Completed dark semantic status tokens in `design/tokens/unidesign.tokens.json` (`success`, `onSuccess`, `warning`, `onWarning`, `info`, `onInfo`, `danger`, `onDanger`) and added verified WCAG contrast pairs (`7.37–9.24:1`, all `>= 4.5:1`).
- Extended `tools/validate_design_tokens.py` `DARK_SYMBOLS` to enforce parity for all 8 dark semantic roles.
- Added `UniSemanticColors.kt` (`LocalUniSemanticColors` / `UniTheme.semanticColors`) bound strictly to `UniColors` via `UniDesignTheme`.
- Documented all 6 component families × 14 standardized fields + backward-compatibility matrix in `docs/design/UNIDESIGN_COMPONENT_CONTRACTS.md` (status: **Review corrections applied — pending freeze approval**).
- Added `UniSemanticColorsTest.kt` verifying light/dark canonical mappings and brand-vs-status distinction.
- P2.3.2–P2.3.7 component implementation intentionally deferred until P2.3.1 diff/evidence review completes.


## Plan refinement — Continuity Surface and ecosystem quality bar (2026-12-23)

This section records the approved target and the evidence still required. It does not change implementation status. Source-level references below were inspected at UniDesign HEAD `8a6d403`; no build, test, emulator, visual runtime or accessibility qualification was run for this plan refinement.

**Scope boundary:** UniRetail reference work means synthetic fixtures and screens inside UniDesign. The original UniRetail repository, its files, tests, services, devices and data must not be accessed or modified for UniDesign work.

| Requirement ID | Requirement | Source-level status at `8a6d403` | Evidence required before marking verified |
|---|---|---|---|
| CS-01 | Keep the user's current task, selection, draft input, scroll position and progress when the layout reflows. | Partial foundation: destination and scroll state preservation are described in existing audit notes; no stable task reference or end-to-end continuity proof is recorded. | Synthetic state-fixture coverage across compact/medium/expanded reflow and recreation; exact commit and result. |
| CS-02 | Explain non-trivial presentation changes and let the user preview, accept/dismiss and reverse them. | Not implemented as a complete lifecycle; current L1 surface is described as static. | P2.5 deterministic proposal cases, interaction evidence, undo/rejection and invalid/stale-context fallback cases. |
| CS-03 | A user-pinned layout remains stable until unpinned, subject to an explicit safe platform fallback. | Planned only. | Preference precedence and pin/unpin behavior covered in P2.5 fixtures and interaction checks. |
| CS-04 | Adaptation cannot change host application, authorization or transaction state. | Documented invariant; runtime proof is not claimed. | Boundary tests proving UI proposals cannot execute or commit business actions; P3/P4 contract and security review. |
| CS-05 | UniDesign showcase uses synthetic retail data and never targets the original UniRetail project. | Scope rule. No original UniRetail test or modification is authorized by this plan. | Review command/configuration targets before any later test run; record only UniDesign-local fixture evidence. |
| EC-01 | Bring shared UniDesign refinement and adaptive quality to every Uni app/project while retaining each product's workflow and authority. | Long-term target; no cross-product rollout is claimed. | P2 synthetic cross-domain proof, P5 SDK/conformance, then staged P7 adoption reviews per product. |
| BS-01 | Validate flagship user jobs before fixing the Business Space hierarchy. | Hypotheses documented; no user walkthrough evidence recorded. | Record walkthrough task, participant/context, observed priority comprehension, confusion and changes to the hierarchy; do not invent thresholds before baseline. |
| BS-02 | Keep the six shell regions product-configurable and avoid forcing assistant/KPI/dashboard regions where they do not serve work. | Blueprint contract; no second-domain evidence yet. | Map a UniDesign-local synthetic second-domain scenario to regions, explicitly remove irrelevant regions, and review for domain leakage. |
| BS-03 | Keep Ask → Plan → Run → Return tied to scoped intent and host-confirmed outcomes. | Design contract; no end-to-end host handoff implemented. | P2.5 deterministic fixtures cover proposal review/reject/revert and uncertain host result; P3 validates proposal-bound confirmation and host outcome contracts. |
| BS-04 | Make L0–L3 truthful, inspectable and reversible; do not silently adapt business/authorization/transaction state. | Invariant documented; no complete lifecycle evidence. | State/transition table plus deterministic accept, reject, stale, unavailable and rollback cases; record stable fallback and user reset behavior. |
| BS-05 | Declare continuity by field and transition, including resize, navigation, process recreation and host reload. | Existing destination/scroll preservation is partial; field-owner matrix added to blueprint. | Synthetic fixture matrix declares preserved/best-effort/not-preserved per field; tests or records focus, scroll, draft and task-reference recovery; unsupported cases explain recovery. |
| BS-06 | Preserve accessibility, responsive usability and honest failure states across compact/medium/expanded presentations. | Requirements documented; runtime qualification pending. | UniDesign-local screenshots/state checks and accessibility review for large text, RTL, reduced motion, offline, stale context, assistant unavailable and focus recovery. |
| BS-07 | Keep shared UDES semantics portable across Android/Web/Desktop, with adapter capability declarations and safe fallback. | Direction documented; SDK adapters not yet released. | P5 contract version and compatibility matrix; unsupported capability tests demonstrate safe baseline without weakened safety/accessibility. |

### Evidence record format for future gate updates

Every changed status must include: requirement ID; status (`planned`, `implemented-unverified`, `verified`, `blocked`, or `deferred`); exact commit; evidence artifact/path; test or review environment; reviewer/date; and limitation or deferred reason. Authored tests, executed tests and manual reviews are recorded separately. Deferred laptop/emulator checks remain deferred unless the user authorizes that verification.


## 4. UniDesign Business Space update — 2026-12-23

Implemented in the working tree: UniDesign-specific overview content, synthetic space fixtures, L0–L3 strip with “Composed” wording, Ask/Plan/Run presentation tabs, adaptive assistant placement, richer component variants/states and six component contract tests. The old retail destination assertions were replaced, and the Hindi navigation test now asserts the five translated labels.

Verification evidence: Android debug APK build passed; Android instrumentation-test Kotlin compilation passed after forced full task execution; JVM unit tests passed. Instrumentation tests have not been executed on an emulator/device. No screenshot capture or region-wise similarity score exists yet, so visual fidelity remains unverified. P2 exit gates remain open.
