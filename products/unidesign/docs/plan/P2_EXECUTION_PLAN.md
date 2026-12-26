# UniDesign P2 — Core Design System Execution Plan

**Plan version:** 1.0.0  
**Phase:** P2 — Core Design System  
**Status:** Execution plan approved for implementation; P2 is NOT complete.  
**Baseline branch:** `feature/unidesign-showcase-v0.1`  
**Governing references:** [Master Plan](MASTER_PLAN.md), [Roadmap](ROADMAP.md), [Architecture](ARCHITECTURE.md), [Visual System Specification](VISUAL_SYSTEM_SPECIFICATION.md), [Component Architecture](COMPONENT_ARCHITECTURE.md), [Universal Experience Standard](UNIVERSAL_EXPERIENCE_STANDARD.md), [Android Compose Contract Mapping](ANDROID_COMPOSE_CONTRACT_MAPPING.md).  
**Primary validation target:** UniDesign Showcase. **Portability evidence:** synthetic, UniDesign-local examples from distinct product domains.
**Primary implementation target in P2:** Android / Kotlin / Jetpack Compose.

**Scope boundary:** UniDesign Showcase is the product under development. UniRetail and UniMed may appear only as synthetic domain labels/fixtures to test configurability; their repositories, services, data, tests and devices are outside this plan.

---

## 1. Executive objective

P2 converts the selected Warm Editorial visual direction and the Universal Experience Standard (UDES) into a deterministic, reusable, accessible and testable native design-system foundation.

P2 also tests one user-approved interaction hypothesis, the **Continuity Surface**. Here, continuity means that when a layout changes, the user's current task, selected item, draft input, scroll position and progress remain intact. It does not mean network synchronization or business-data continuity.

At P2 exit, a developer must be able to build a new Uni product screen from the shared tokens, shell and component contracts without inventing a new visual language or copying product-specific UI code. The same shell and component grammar must support a different domain through configuration rather than a fork.

P2 is a **design-system foundation and validated showcase**, not a production ERP implementation, not the full adaptive intelligence runtime, and not a cross-platform SDK release.

### P2 success statement

A qualified Android showcase demonstrates:
1. One canonical, versioned Warm Editorial token source.
2. A reusable Universal Application Shell for compact, medium and expanded windows.
3. A governed core component catalogue with explicit contracts and state coverage.
4. A UniDesign Business Space showcase that demonstrates the shared shell, components, contextual intelligence and adaptive states with synthetic, host-neutral content.
5. Stable L0 operation and safe, bounded L1/L2 presentation adaptations.
6. Accessibility, responsive, localization, resilience and visual-regression evidence.
7. Portability proof using at least one synthetic example from a distinct product domain, without connecting to that product.
8. Reproducible build/test evidence and documentation sufficient for another developer to adopt the system.
9. A small synthetic-data prototype showing the same task in Focus, Workbench and Review arrangements without losing the user's place.

---

## 2. Scope boundaries

### In scope
- Warm Editorial semantic visual system, light and dark themes.
- Token registry, platform mapping and generated/validated Compose theme bridge.
- Android Compose module boundaries, public semantic APIs and showcase app.
- Desktop/large-tablet shell and task-first compact/mobile shell.
- Configurable navigation, global header/search affordances, workspace content region and optional contextual intelligence panel.
- Core primitives, interaction controls, information components, workspace patterns and governed intelligence presentation patterns.
- Stable identity, state ownership, save/restore, responsive reflow and deterministic fallback.
- A bounded Continuity Surface prototype with a stable task reference, previewable presentation changes and preservation of user work across supported reflow.
- L0 baseline and bounded L1/L2 demonstrations; L3 only as a static/typed-catalog feasibility demonstration if all prerequisites pass.
- Automated tests, manual accessibility review, visual review, performance baseline and conformance documentation.
- User-provided visual references as repository assets when binary upload is available.

### Explicitly out of scope for P2
- Real sales, purchase, stock, customer, pharmacy or repair transactions.
- Firebase/Room business repositories or production synchronization.
- AI-driven free-form UI generation, arbitrary code execution or model-controlled business actions.
- Production UniAER reasoning/orchestration engine; P2 only establishes safe presentation contracts and a deterministic showcase.
- A2UI/AG-UI/MCP adoption as a mandatory runtime dependency. Protocol candidates remain isolated until separate evidence-based decisions.
- Web/React or desktop SDK implementation. P2 documents platform-neutral contracts and Android proof; cross-platform SDK work belongs to P5.
- Production release, external developer preview or a claim of accessibility certification.

---

## 3. Non-negotiable product and design decisions

1. **Warm Editorial is canonical:** warm porcelain/ivory canvas, sand surfaces, terracotta primary action, peach supporting accent, sage/evergreen supporting roles, restrained marigold/coral semantic status roles and deep neutral text.
2. **No violet-dominant AI aesthetic:** violet/purple is not a default brand surface, primary action or mandatory intelligence colour.
3. **Same shell grammar, not identical screens:** navigation placement, global utility language, content hierarchy and interaction conventions remain recognizable; domain information architecture remains configurable.
4. **Mobile is task-first:** never scale a desktop multi-column dashboard down mechanically. Use native compact navigation and prioritize the current task.
5. **Assistant is contextual and optional:** it must not displace primary work, obscure content or be forced onto every screen.
6. **Semantic before decorative:** colour, icons, labels and shape cannot be the sole carriers of meaning.
7. **L0 always works:** core showcase tasks remain usable with no model, network or adaptive service.
8. **Adaptation cannot authorize transactions:** UI events are intents; host/domain services own authorization and commit truth.
9. **Preserve user state:** selection, input, scroll and stable record identity survive supported reflow and recreation.
10. **Native accessibility wins over pixel uniformity:** use platform-appropriate semantics, focus and navigation patterns.
11. **Preserve the user's place in the task:** layout changes retain the task reference, selection, draft input, scroll position and progress. Host-owned business state remains authoritative.
12. **Keep the product boundary clear:** validate UniDesign using local synthetic fixtures only; do not access or modify consuming product projects.

---

## 4. Architecture and repository target

### 4.1 Proposed Android module boundary

Use a deliberately small modular structure; do not create every module up front if the repository/build setup makes a staged extraction safer.

| Module | Responsibility | Must not contain |
|---|---|---|
| `:unidesign-tokens` | Semantic token definitions, theme mappings, scales and token metadata | Product workflows, AI or business data |
| `:unidesign-compose` | Platform-native semantic composables, contracts, variants and UI intents | Business authorization or transaction commits |
| `:unidesign-compose-material3` | Optional Material 3 implementation bridge if a clean separation proves valuable | Mandatory dependency leakage into platform-neutral contracts |
| `:unidesign-showcase` | Reference app, sample fixtures, previews, test harness and visual specimens | Production customer or retailer data |

**Migration rule:** first stabilize packages and APIs in the existing app module; extract Gradle modules only after a compiling dependency graph and reusable API boundary are demonstrated. Avoid premature module churn.

### 4.2 Runtime state ownership

- Design-system component: ephemeral visual mechanics and semantic UI events.
- Showcase screen/state holder: presentation state, selection, filters, sample fixture state.
- Product host: business objects, workflow state and validation.
- Authorization layer: permission decisions.
- Transaction service: authoritative commit result.
- Adaptation layer: presentation proposal only.

No component callback or adaptive proposal may be treated as a successful business operation.

---

## 5. Work breakdown structure

### P2.0 — Baseline audit and execution controls

**Goal:** establish a trustworthy implementation baseline before adding abstractions.

**Tasks**
- P2.0.1 Re-fetch current branch head and inspect all relevant source, tests, build configuration and plan docs.
- P2.0.2 Audit existing authored instrumentation tests for syntax, duplicate insertion, invalid imports and unsupported assertions.
- P2.0.3 Inventory existing components, theme values, navigation, sample fixtures and current responsive behaviour.
- P2.0.4 Establish a requirements-to-code-to-test traceability matrix with unique IDs.
- P2.0.5 Record deferred CI/emulator constraints separately; do not silently classify unexecuted tests as passing.
- P2.0.6 Create a component contribution checklist and definition-of-done template.
- P2.0.7 Define one evidence record for every gate claim: requirement ID, exact commit, artifact/path, status (planned / implemented-unverified / verified / blocked / deferred), environment, reviewer/date, and limitation or deferred reason.

**Deliverables**
- Baseline audit report.
- Clean P2 backlog with each item marked Not started / In progress / Implemented-unverified / Verified / Deferred.
- Reconciled test inventory and known-risk register.
- Evidence-record template applied to each gate; a missing artifact remains unverified rather than inferred complete.

**Exit gate**
- Every existing implementation claim maps to a source file and a test/evidence record.
- No malformed or duplicated test additions remain hidden in the baseline.
- Build/test execution status is explicit.

### P2.1 — Canonical Warm Editorial token system

**Goal:** one source of truth for visual semantics across the showcase and future Uni products.

**Tasks**
- P2.1.1 Reconcile candidate values from the Visual System Specification, P1 reference boards and current `UniDesignTheme.kt`; record intentional changes and remove ambiguous duplicates.
- P2.1.2 Define semantic tokens for canvas, surface, raised surface, inverse surface, primary/secondary text, muted text, border, divider, focus, selection, disabled, overlay and scrim.
- P2.1.3 Define brand roles: terracotta primary, peach support, sage/evergreen support; keep status roles separate.
- P2.1.4 Define success, warning, danger, info and neutral status pairs for foreground, background, icon and border.
- P2.1.5 Define independent light and dark mappings; do not mechanically invert light values.
- P2.1.6 Define typography roles, scale, weights, line heights, tabular numeric usage and script fallbacks. Inter/Manrope remain candidates until licensing, Android rendering and script coverage are verified.
- P2.1.7 Define spacing, layout grid, content max widths, density levels, radii, elevation, border widths and motion durations/easing.
- P2.1.8 Define interaction-state tokens: default, hover, pressed, focused, selected, disabled, loading and error.
- P2.1.9 Build a machine-readable token registry (JSON or another simple validated format) and a documented mapping to Compose. Avoid maintaining divergent hand-edited copies.
- P2.1.10 Generate or validate a contrast matrix for actual text/control foreground-background pairs; include non-text control boundaries and focus visibility.
- P2.1.11 Define chart palette rules that remain distinguishable without relying on hue alone.
- P2.1.12 Add token preview screen and automated token/theme regression tests.

**Deliverables**
- Canonical token registry and version.
- Light/dark semantic token map.
- Typography/spacing/shape/elevation/motion specification.
- Contrast report with measured ratios and remediation decisions.
- Compose theme bridge and token preview.

**Exit gate**
- Every used token has semantic intent, allowed use, theme mapping and version.
- No unresolved conflicting primary/semantic values remain in the Android showcase.
- All essential text and controls meet the adopted contrast target, or documented exceptions are redesigned rather than waived.
- Theme tests pass on the exact reviewed commit.

### P2.2 — Universal Application Shell (UDES)

**Goal:** make the same recognizable Uni product skeleton reusable across desktop/tablet and phone.

**Tasks**
- P2.2.1 Define shell configuration contracts: product identity, workspace context, navigation destinations, global actions, assistant availability, content slots and responsive policy.
- P2.2.2 Implement desktop/expanded shell: persistent navigation rail/sidebar, global header/command entry, workspace content and optional contextual intelligence pane.
- P2.2.3 Implement medium shell: compact rail/navigation and content layout appropriate to available width.
- P2.2.4 Implement compact shell: compact header, native bottom navigation or task-appropriate alternative, single-column/task-first content and non-obstructive assistant entry.
- P2.2.5 Derive layout from available window/content constraints, not device brand or fixed device assumptions.
- P2.2.6 Define breakpoints and content minimums; document exceptions for data grids and specialist workflows.
- P2.2.7 Preserve selected destination, scroll, filters, entered input and stable identity across reflow and recreation.
- P2.2.8 Define navigation/back-stack policy and deep-link destination semantics.
- P2.2.9 Define global search/command affordance as an entry point only; no fake global search results or unimplemented command execution.
- P2.2.10 Make assistant pane dockable/collapsible/hidden where appropriate; it must never cover primary actions or essential content.
- P2.2.11 Validate split-screen, resizing, foldable posture where supported, landscape and large font.
- P2.2.12 Build shell previews for compact, medium and expanded classes.
- P2.2.13 Define a stable task reference and minimum presentation state to preserve; do not copy host business state into the design-system shell.

**Deliverables**
- Universal shell API and configuration model.
- Three responsive shell compositions.
- Navigation and state-preservation tests.
- Reference shell previews and usage guide.
- State-ownership note distinguishing presentation/task references from host-owned business state.

**Exit gate**
- Same shell contract supports two distinct product configurations without copying shell implementation.
- Compact, medium and expanded layouts preserve task context and avoid unintended horizontal overflow.
- Navigation and state restoration tests pass.
- Assistant is optional and never blocks L0 workflows.

### P2.3 — Core component contracts and catalogue v0.1

**Implementation status — 2026-12-22:** Six shared component families and the v0.1 catalogue are implemented on `feature/unidesign-showcase-v0.1`. Component API documentation has been reconciled with current Compose source. Source-level fixes now enforce Interactive-only panel callbacks, minimum touch height for interactive panels/data rows, and consistent semantic severity marker/badge tones. Additional interaction tests are authored.

**Qualification status — updated 2026-12-22:** Exact-head GitHub Actions run `50979013814` for commit `290cccc801cec2024e654516a21a24a729a8d3e0` completed successfully. Its `Unit tests and debug APK` step passed. Emulator disk-space and Compose UI test steps were intentionally skipped by the workflow's manual-dispatch gate; this is not an instrumentation pass. The six component families, catalogue and contracts are implemented, but P2.3 remains **Implemented / Qualification Pending** until Compose instrumentation, touch-target measurement, accessibility semantics/TalkBack, responsive/large-font/RTL visual checks and independent review are completed. No P2.4 implementation is authorized by this status.

### P2.3 — Core component contracts and catalogue v0.1

**Goal:** convert the component taxonomy into a small, dependable, reusable implementation.

**Implementation priority**

**Foundation**
- Text/value, icon label, divider, spacing, surface/container, badge/status indicator, progress/loading, focus/selection marker.

**Actions and inputs**
- Primary/secondary/icon button, text/numeric field, search field, checkbox, radio, switch, segmented control, select, date/time entry, menu, tabs, disclosure.

**Surfaces**
- Card, panel, sheet, dialog, popover, tooltip.

**Information**
- Metric/KPI, status, list/data row, table pattern, chart frame, timeline/activity feed, filter bar, empty state, inline alert, detail panel, provenance/freshness indicator.

**Workspace**
- Page header, breadcrumbs, workspace tabs, dashboard grid, master-detail pattern, contextual panel, notification/attention item.

**Intelligence**
- Suggestion, explanation, plan, draft/preview, authorization request, progress, confirmed outcome, failure/retry, adaptation explanation/revert.

**Tasks**
- P2.3.1 Prioritize the minimum useful subset based on the UniDesign Business Space, component catalogue and experience-state demonstrations; do not implement all taxonomy items as isolated abstractions.
- P2.3.2 For every shipped component, define type/version, purpose, anatomy, slots, typed inputs, semantic events, variants, states, accessibility, responsive behaviour, density rules, adaptation permissions, security boundaries, tests and fallback.
- P2.3.3 Define stable identity/key requirements for repeated data components.
- P2.3.4 Define empty/loading/error/offline/stale/disabled states where relevant.
- P2.3.5 Define component-level previews with deterministic fixtures.
- P2.3.6 Add semantics and interaction tests, including invalid/disabled states.
- P2.3.7 Ensure generated/AI-originated content is visually distinct from authoritative business data.
- P2.3.8 Establish catalog registration/versioning and deprecation rules.
- P2.3.9 Keep domain-specific components in product extensions; do not put retail/pharmacy business rules in shared primitives.

**Deliverables**
- Component catalogue v0.1.
- Anatomy/state/variant matrix.
- Compose semantic component subset.
- Previews and tests for each implemented component.
- Catalog contribution and versioning rules.

**Exit gate**
- Every component promoted to the shared catalogue has a complete contract and test evidence.
- Unknown/unsupported component input fails closed to a stable fallback.
- Reordering does not transfer local state between records.
- UI intents do not directly execute privileged or transactional operations.

### P2.4 — UniDesign Business Space showcase

**Frozen showcase terminology:** assistant modes are Ask / Plan / Run; L3 is labelled Composed. Run is a host handoff only, and L3 is not presented as live generative capability.

**Goal:** turn the approved UniDesign Business Space direction into a responsive Compose showcase using the shared shell and component contracts. The supplied UniRetail image is only a visual-quality/composition benchmark; screen content and behavior are UniDesign-specific.

**Expanded workspace specimen**
- UniDesign identity, global navigation, workspace context and command/search affordance.
- Synthetic summary cards for active spaces, open priorities, pending reviews and experience health.
- Workspace pulse/trend with explicit fixture provenance and accessible data alternative.
- Ranked attention items that show source, age and review status.
- Active product-space tiles using synthetic labels (for example UniRetail, UniMed, UniGuard and UniForge); these are not integrations or product implementations.
- Contextual UniCortex surface showing the approved candidate interaction modes, proposal evidence, scope, approval boundary and outcome state.
- L0–L3 experience indicator with truthful state, explanation and a stable-layout control.

**Adaptive specimens**
- Compact: task-first, one-pane composition with native compact navigation.
- Medium: related content may reveal a secondary pane when constraints permit.
- Expanded: balanced workspace and contextual panes, based on available window constraints.
- Reflow must preserve task reference, selection, draft, focus, scroll and progress where the state contract allows.

**Synthetic-data and project boundary**
- Use deterministic fixtures authored for UniDesign. Mark them illustrative and keep provenance visible.
- Do not connect the showcase, tests or scripts to any consuming product repository, API, database, account or device.
- Do not implement retail workflows, real transactions, business rules or product-specific data integration in UniDesign.

**Deliverables**
- Expanded UniDesign Business Space showcase.
- Compact and medium adaptive specimens.
- Synthetic fixture set and provenance labels.
- UniCortex proposal/approval/outcome presentation states.

**Exit gate**
- All specimens use shared tokens, shell and catalogue components.
- UniDesign-specific content is clear; product-domain examples remain synthetic and visibly illustrative.
- Interactions remain presentation prototypes and do not imply host authorization or completed business operations.
- Responsive, semantics and state tests cover key transitions.

### P2.5 — Adaptation and experience-state demonstration

**Goal:** demonstrate that the design system supports controlled adaptation without requiring a production AI runtime.

**Tasks**
- P2.5.1 Define deterministic fixture proposals for L0, L1 and L2.
- P2.5.2 L0: stable baseline, no network/AI dependency.
- P2.5.3 L1: explicit suggestions/highlights with provenance, dismiss and explain controls.
- P2.5.4 L2: bounded layout/density/grouping changes only where component contracts permit; preserve focus, data, selection and navigation.
- P2.5.5 Add adaptation explanation and revert/restore baseline controls.
- P2.5.6 Test low-confidence, invalid proposal, unsupported component, stale context and policy rejection.
- P2.5.7 Ensure the showcase never represents a proposal as an authorized action or committed transaction.
- P2.5.8 L3 remains gated. A typed static catalog composition may be prototyped only after schema, registry, policy and accessibility validation exist; no arbitrary model-generated executable UI.
- P2.5.9 Demonstrate one synthetic task in Focus, Workbench and Review arrangements. These are layouts, not separate workflow or business-state models.
- P2.5.10 Across supported reflow, preserve task reference, selected item, draft input, scroll position and progress. Define recovery for any state that cannot be preserved.
- P2.5.11 For non-trivial adaptation, show a preview and reason, then allow accept/dismiss and undo where applicable. A pinned layout remains stable until the user unpins it or a documented platform constraint requires a safe fallback.
- P2.5.12 Do not adapt from stale, low-confidence or disallowed context, and do not trigger a layout change during a critical input or confirmation step.
- P2.5.13 Select the showcased task from validated candidate user-job walkthroughs; record hypotheses that remain unvalidated rather than treating the sample as representative research.
- P2.5.14 Use a UniDesign-local synthetic host adapter to demonstrate that a changed/expired proposal invalidates confirmation and that UI confirmation/request acknowledgement cannot be rendered as a completed business operation.
- P2.5.15 Declare each continuity field as preserved, best-effort or not-preserved for resize, navigation, process recreation and host reload; provide an explicit recovery path for unsupported cases.

**Deliverables**
- L0/L1/L2 showcase modes and deterministic fixtures.
- Adaptation capability declarations for participating components.
- Explain/revert interaction.
- Rejection and fallback tests.

**Exit gate**
- L0 remains complete and usable without network/AI.
- L1/L2 changes are bounded, explainable and reversible where applicable.
- Adaptation cannot alter application, authorization or transaction state.
- Invalid proposals deterministically fall back.
- Continuity cases pass for compact/medium/expanded reflow using synthetic state fixtures; any state that cannot be preserved has an explicit recovery path.
- Proposal freshness and host-result fixtures show no success state before an authoritative host outcome; uncertain outcomes provide a safe status recovery path without blind retry.
- The chosen task and attention hierarchy have documented walkthrough evidence, or remain explicitly marked as unvalidated hypotheses.
- No test or fixture accesses any consuming product project, service or data.

### P2.6 — Accessibility, localization and resilience qualification

**Goal:** qualify the core system for real use rather than visual-only approval.

**Automated coverage**
- Compose semantics: role, label, state, selected, content description and action semantics.
- Keyboard focus traversal and activation where applicable.
- Touch target size and spacing assertions.
- Font scaling at normal and large settings; verify no clipped essential content.
- RTL layout and text shaping.
- Hindi and English localization; Arabic RTL fixture where supported.
- Dark/light semantic mapping.
- Reduced-motion behaviour and no essential information conveyed by animation alone.
- Empty/loading/offline/stale/error/permission-denied states.

**Manual qualification**
- TalkBack traversal and announcements.
- Keyboard-only workflow.
- Switch Access or equivalent interaction review.
- Contrast measurement and visual inspection.
- Screen magnification and large-font review.
- Focus order, focus restoration and focus visibility after reflow.
- Colour-vision and grayscale chart review.
- Phone, tablet, split-screen and landscape review on representative hardware/emulator.

**Deliverables**
- Accessibility test matrix and results.
- Localization/RTL test results.
- Resilience-state gallery.
- Known limitations and remediation backlog.

**Exit gate**
- No critical accessibility blocker in the reference workflows.
- Essential content/actions remain available at supported text scales and input modes.
- All known failures are fixed or explicitly block phase exit; manual checks cannot be marked passed without actual execution.

### P2.7 — Quality, performance and visual conformance

**Goal:** establish reproducible proof that the system behaves consistently.

**Tasks**
- P2.7.1 Pin compatible stable Kotlin, Compose, Material 3, Gradle, JDK and Android SDK versions.
- P2.7.2 Compile all production and test source on the exact reviewed commit.
- P2.7.3 Run unit tests and instrumentation tests; separate authored from executed results.
- P2.7.4 Add screenshot/visual regression baselines for token specimens, shell classes and UniDesign Business Space specimens.
- P2.7.5 Add layout/semantics checks at compact/medium/expanded widths.
- P2.7.6 Profile initial render, scroll, recomposition and memory on representative hardware; set budgets only after baseline measurement.
- P2.7.7 Validate offline/no-AI startup and fallback.
- P2.7.8 Record test artifacts, commit SHA, environment and failures.
- P2.7.9 Revisit hosted emulator issue only when the user authorizes laptop/CI verification; until then mark runtime evidence deferred, not passed.
- P2.7.10 Bind every acceptance claim to a requirement ID, exact commit, evidence artifact/path, status, environment and reviewer/date; record a reason for blocked or deferred evidence.
- P2.7.11 Measure the static task baseline before claiming the adaptive prototype improves task time or errors. Record the task, participants/sample, method and observed results; do not invent a benefit threshold before baseline measurement.

**Deliverables**
- Build and test report tied to commit SHA.
- Visual regression suite and baseline images.
- Performance baseline report.
- Conformance checklist and issue register.
- Evidence-linked gate report that separates authored, executed, manually reviewed and deferred checks.

**Exit gate**
- Build and required automated tests pass on exact head.
- No unexplained visual regressions.
- Manual qualification results are recorded.
- Performance budgets are evidence-based and no critical regressions remain.

### P2.8 — Synthetic cross-domain portability proof

**Goal:** demonstrate that UDES is reusable across distinct synthetic domain scenarios rather than being coupled to one showcase composition.

**Tasks**
- P2.8.1 Create a synthetic second-domain shell configuration using the same shared shell package and tokens; a UniMed label may be used only as illustrative fixture text.
- P2.8.2 Configure domain-specific navigation and workspace content with synthetic fixture concepts; do not reproduce or integrate a real product workflow.
- P2.8.3 Demonstrate one domain-specific attention pattern and data-row extension while keeping it outside shared primitives.
- P2.8.4 Preserve same global shell, typography, navigation behaviour, surfaces, controls and assistant entry conventions.
- P2.8.5 Verify no assumptions from either sample domain leak into the shared shell or contracts.
- P2.8.6 Record extension points that should remain product-owned rather than generalized.

**Deliverables**
- Synthetic second-domain shell and one representative screen.
- Shared-vs-domain component boundary report.
- Reuse/extension findings.

**Exit gate**
- The synthetic second-domain example uses the same shell and shared tokens/components without forking them.
- At least one domain-specific workflow is clear and usable.
- Domain-specific needs are expressed through explicit extension points, not hacks in shared components.

### P2.9 — Documentation, release candidate and phase review

**Tasks**
- P2.9.1 Publish token usage and migration guide.
- P2.9.2 Publish Universal Shell configuration guide.
- P2.9.3 Publish component contract and contribution guide.
- P2.9.4 Publish accessibility/responsive checklist.
- P2.9.5 Publish sample app and reference screen guide.
- P2.9.6 Publish API compatibility/versioning and deprecation policy.
- P2.9.7 Complete independent architecture, accessibility and visual review.
- P2.9.8 Resolve all P2 blockers or explicitly defer them with owner, rationale and downstream impact.
- P2.9.9 Record a formal P2 exit decision; do not infer completion from implementation volume.

**Deliverables**
- P2 Design System v0.1 release candidate.
- Adoption documentation.
- Independent review record.
- P2 exit report and P3 handoff.

**Exit gate**
- All mandatory P2 gates pass.
- No open critical/high-severity blocker affecting shell correctness, accessibility, state integrity or safety.
- Release candidate is reproducible from a clean checkout.
- P3 dependencies and deferred work are explicitly listed.

---

## 6. Cross-cutting test matrix

| Dimension | Required cases | Evidence |
|---|---|---|
| Window size | Compact, medium, expanded, resize, split-screen | Compose UI tests + screenshots |
| Orientation/posture | Portrait, landscape, foldable posture where supported | Device/emulator manual record |
| Typography | Default, large and maximum supported text scale | UI tests + manual inspection |
| Locale | English, Hindi, RTL Arabic | Resource and layout tests |
| Theme | Light, dark, system theme transition | Token/theme tests + screenshots |
| Input | Touch, keyboard, TalkBack, Switch Access | Automated semantics + manual review |
| State | Navigation return, activity recreation, process restoration where practical, list reorder | State and interaction tests |
| Resilience | Empty, no results, loading, offline, stale, error, permission denied | Deterministic fixture tests |
| Adaptation | L0, L1, L2, invalid proposal, reject, revert | Policy/interaction tests |
| Identity | Insert, remove, sort, reorder repeated items | Stable-key tests |
| Visual | Token specimens, shell, Business Space, dark/light | Screenshot regression |
| Performance | Startup/first render, scrolling, recomposition, memory | Profile report |

---

## 7. Dependency order and critical path

The critical path is:

**P2.0 baseline audit → P2.1 token freeze → P2.2 Universal Shell → P2.3 core components → P2.4 UniDesign Business Space showcase → P2.5 Continuity Surface/adaptation demonstration → P2.6/P2.7 qualification → P2.8 synthetic cross-domain portability → P2.9 independent review and formal P2 exit.**

Parallel work allowed:
- Component contracts can be refined while token work proceeds, but implementations must consume the canonical tokens.
- Accessibility test design begins in P2.0 and continues throughout; it is not a final-only phase.
- A synthetic second-domain scenario can be specified in parallel, but implementation waits until the shared shell contract stabilizes.
- Binary visual-reference upload can proceed independently when a binary-capable route is available.

Do not start broad web/desktop SDK work during this critical path.

---

## 8. Prioritization and delivery discipline

Each work item is tagged:
- **P0-blocker:** must pass for P2 exit.
- **P1-required:** required for the reference showcase and adoption.
- **P2-deferred:** valuable but not necessary for P2 exit; must not block the core foundation.

### P0-blockers
- Canonical tokens and measured contrast.
- Universal responsive shell.
- Core component contracts and stable state/identity.
- L0 complete baseline and safe L1/L2 boundaries.
- UniDesign Business Space showcase across compact, medium and expanded constraints.
- Critical accessibility/responsive/localization checks.
- Exact-head build/test evidence.
- Synthetic cross-domain reuse proof.
- Independent P2 exit review.

### P1-required
- Full component taxonomy coverage beyond the minimum reference set.
- More extensive chart and data-grid capabilities.
- Advanced motion and interaction polish.
- Additional foldable-specific optimizations.
- Extended theme customization tooling.

### P2-deferred
- Web/React and desktop renderers.
- Production UniAER/AI reasoning runtime.
- External developer SDK and public component registry.
- L3 live generative composition.
- Real product backend/transaction integrations.
- Advanced analytics and learning loop.

**Execution rule:** finish one vertical slice to verified quality before expanding breadth. Never count a component as complete because a composable exists; it needs a contract, tests, accessibility and fallback evidence.

---

## 9. Risk register

| Risk | Impact | Mitigation / decision |
|---|---|---|
| Token values conflict across docs and Compose | Visual drift | Canonical registry, contrast matrix and generated/validated bridge |
| Shell becomes a rigid dashboard template | Poor domain fit | Configurable navigation/content slots; validate with synthetic cross-domain fixtures |
| Compact layout becomes compressed desktop | Task friction | Task-first compact composition and continuity tests |
| Over-abstraction before repeated use | API churn | Start with justified components; extract modules only after proof |
| Static mock data appears authoritative | User/business confusion | Label fixtures; no live/committed status without host truth |
| AI panel dominates workspace | Reduced task focus | Optional contextual pane and compact assistant entry |
| AI proposal mutates business state | Safety failure | Typed intents; host authorization and transaction boundary |
| Accessibility deferred until polish | Structural rework | Accessibility acceptance in each component contract |
| Tests authored but never executed | False confidence | Track authored/executed separately; exact-head test report |
| CI emulator constraints remain unresolved | Delayed qualification | Respect deferred laptop verification; no false pass claim |
| Visual references uploaded only as an index | Lost source assets | Track binary upload as separate pending task |
| Sample-domain assumptions leak into core | Ecosystem lock-in | Synthetic cross-domain gate and explicit extension boundary |

---

## 10. P2 Definition of Done

P2 is complete only when every mandatory item below is evidenced:

- [ ] Canonical Warm Editorial token registry versioned and consumed by Compose.
- [ ] Light and dark semantic themes reviewed; essential contrast pairs measured and pass.
- [ ] Typography, spacing, radius, elevation, density and motion tokens documented.
- [ ] Universal shell supports compact, medium and expanded layouts.
- [ ] Navigation and user state survive supported reflow/recreation.
- [ ] Core component catalogue v0.1 has complete contracts and tests.
- [ ] UniDesign Business Space showcase demonstrates shared components and host-neutral fixture states.
- [ ] Compact, medium and expanded arrangements preserve the current task where supported.
- [ ] UniCortex presentation covers proposal, approval boundary, outcome, unavailable and failure states.
- [ ] Synthetic examples cover loading, empty, stale, offline, error and no-results states.
- [ ] L0 is fully usable without AI/network; L1/L2 are bounded, explainable and reversible.
- [ ] No component/adaptation path bypasses authorization or transaction state.
- [ ] Accessibility, keyboard, TalkBack, text scaling, RTL and touch-target evidence recorded.
- [ ] Visual regression baselines exist for core screens and themes.
- [ ] Build, unit tests and required instrumentation tests pass on the exact reviewed commit.
- [ ] A synthetic second-domain example uses the same shell/tokens/components without forking the shared system.
- [ ] Adoption docs, versioning policy and independent review are complete.
- [ ] No unresolved critical/high-severity P2 blocker remains.

A checked box requires a linked artifact, test result or review record. A source change alone is not proof of qualification.

---

## 11. P2 exit review template

The final review must record:
- Reviewed commit SHA and branch.
- Token registry version.
- Shell and component catalogue versions.
- Build/test commands, environment and exact results.
- Accessibility/manual review date, device and findings.
- Contrast matrix and visual regression report.
- UniDesign showcase and synthetic cross-domain proof links.
- Open defects with severity, owner and accepted disposition.
- Independent reviewer decision: PASS / CONDITIONAL PASS / FAIL.
- Explicit authorization to proceed to P3.

**Current status:** This document defines the complete P2 execution plan. It does not claim that P2 implementation or exit criteria are complete.


## 12. Live execution status — 2026-12-21

This section records source changes and evidence from the first execution slice. It does not mark P2 complete.

| Work package | Current status | Evidence / remaining gate |
|---|---|---|
| P2.0 baseline audit | Source audit recorded | [P2 baseline audit](../implementation/P2_BASELINE_AUDIT_AND_PROGRESS.md); runtime/build/test evidence pending |
| P2.1 token system | Implementation complete; qualification pending | Registry v0.2.0, Compose semantic colors/typography/spacing/radius/elevation/motion, 21-pair text contrast matrix, parity/contrast validator and usage guide. Validator and UI runtime tests still need execution; component tint/compositing states remain outside the matrix |
| P2.2 Universal Shell | Implementation complete for P2.2 shared-shell contract; qualification pending | Product-neutral `UniWindowClass`, configurable navigation, header and contextual-panel slots, auto side/stack placement, compact bottom bar and medium/expanded rail; Dashboard uses header/context slots; 6 shell UI tests authored, not executed. synthetic cross-domain proof remains P2.8 |
| P2.3 component catalogue | Initial components exist | Contracts, states, previews and component-level qualification incomplete |
| P2.4 UniDesign Business Space showcase | Existing dashboard prototype partial | Adaptive showcase and visual qualification remain |
| P2.5 adaptation | Static L1 surface | Governed L1/L2 proposal lifecycle, explain/reject/revert remain |
| P2.6/P2.7 qualification | Not qualified | 28 authored instrumentation tests across Dashboard and Universal Shell; none executed; manual checks pending |
| P2.8 synthetic cross-domain proof | Not started | Reuse proof with synthetic fixtures pending |
| P2.9 phase review | Not started | Requires all mandatory gates and independent review |

### Source-level findings and corrections
- Corrected the current instrumentation inventory to 22 `@Test` methods in `DashboardScreenTest.kt` (authored, not executed).
- Added a machine-readable candidate Warm Editorial token registry.
- Measured white on the previous primary `#B96545` at 4.19:1; changed the light primary to `#A95638`, measuring 5.15:1 for white text.
- Updated the theme regression assertion to match the revised primary token.
- The contrast calculations cover selected colour pairs only and are not a full WCAG conformance result.

**Execution discipline:** continue on `feature/unidesign-showcase-v0.1`; do not merge/release or modify main. Hosted emulator/CI verification remains deferred per user direction.

- Added product-neutral `UniversalAppShell.kt` and refactored the UniDesign showcase to use it. Compact navigation and medium/expanded rail preserve stable destination test tags. This is a first extraction slice, not completion of P2.2.


### P2.1 and P2.2 implementation completion — 2026-12-21

- **P2.1 implementation:** token registry advanced to v0.2.0 and expanded to 29 light / 19 dark color roles, five shape radii, spacing scale, elevation, typography and motion. Compose theme now maps the semantic values; shell and shared panel consume spacing/elevation tokens. Added a 21-pair light/dark text contrast matrix, Python standard-library parity/contrast validator and token-system guide. `python3 tools/validate_design_tokens.py` passed locally on 2026-12-21 (`29 light and 19 dark color roles, 5 radii, 7 spacing values, 4 motion values, 10 typography roles, and 21 contrast pairs validated`). Translucent status badge composition, component state variants, chart colors, non-text boundaries and manual visual review remain qualification work.
- **P2.2 implementation:** shared shell now owns product-neutral `UniWindowClass`, navigation chrome, optional global header and contextual panel slots. Context panel is placed beside workspace when available width satisfies the configured minimum and stacked otherwise. Dashboard is refactored to use both slots. Six Universal Shell instrumentation tests were added.
- **Test inventory:** 22 Dashboard methods + 6 Universal Shell methods = 28 authored instrumentation methods (+ 1 unit test). None is claimed executed.
- **Phase decision:** P2.1 and P2.2 implementation slices are complete; runtime/accessibility/visual qualification remains pending. P2 overall remains IN PROGRESS.


### P2.3 implementation status note — 2026-12-21

The initial shared subset is implemented in Compose: `UniActionButton`, `UniIconActionButton`, `UniStatusBadge`, `UniPanel`, `UniMetricCard`, `UniAttentionItem`, and `UniDataRow`. The interactive catalogue is reachable from the showcase navigation. A versioned stable-ID registry, unknown/deprecated fail-closed resolution, deterministic catalogue preview, and explicit suggested-content provenance marker have been added.

This is an implementation checkpoint, **not P2.3 exit approval**. Remaining gates: final-head CI green (unit tests, APK build, Compose instrumentation), stable-key/reorder identity proof for repeated rows (test authored), review of every 14-field contract against source, responsive/200% font-scale and RTL visual checks, accessibility/TalkBack and touch-target verification, and independent review. Do not start P2.4 until these gates are evidenced and P2.3 exit is approved.
