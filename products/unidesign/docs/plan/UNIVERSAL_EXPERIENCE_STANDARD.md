# UniDesign Universal Experience Standard (UDES)
**Status:** Accepted product direction; implementation specification in progress.
**Applies to:** UniDesign and future Uni ecosystem products.
**Primary visual reference:** Warm Editorial — the user-supplied UniRetail desktop dashboard, mobile dashboard/POS, and UniDesign P1 identity boards.

**Flagship experience blueprint:** [Business Space Experience Blueprint](../design/BUSINESS_SPACE_EXPERIENCE_BLUEPRINT.md) defines the approved single-screen workspace direction and its interaction grammar. It does not require other products to copy the Business Space page.

## 1. Decision

Future Uni products must share the same recognizable application skeleton, visual language, component grammar and interaction conventions. Product-specific workflows and information architecture remain domain-configurable.

The requirement is **same design system and shell, not identical screens**. Do not force retail concepts, KPI cards, charts, or assistant panels into products where they do not serve the task.

## 2. Non-negotiable experience invariants

- Warm Editorial is the default canonical visual direction: warm, human, calm, business-oriented and distinctive.
- Avoid a purple/violet-dominant AI aesthetic. Violet may appear only as a restrained semantic/product accent where justified, never as the default brand surface or primary action colour.
- Preserve the shared shell anatomy: product identity/workspace context, global command/search area, global utilities/profile, product navigation, primary work area, and optional contextual intelligence surface.
- Preserve typography hierarchy, spacing rhythm, corner-radius scale, elevation restraint, icon language, feedback patterns and motion principles.
- Keep business-critical actions explicit, reversible where possible, and confirmed before consequential execution.
- Preserve native platform conventions and accessibility; visual consistency must not override usability.

## 3. Canonical visual foundations

The initial semantic palette is based on the supplied P1 Warm Editorial reference:
- Porcelain / Canvas: warm neutral application background.
- Sand / Surface: secondary structural surface.
- Card: elevated content surface.
- Terracotta: primary brand/action role.
- Peach: soft accent and selected emphasis.
- Sage / Evergreen: success and healthy state.
- Marigold: warning state.
- Coral: critical/destructive state.
- Neutral: text, dividers and low-emphasis structure.

Exact token names and values must be consolidated into one machine-readable source before SDK release. Existing P1 boards contain variant values; do not silently treat every displayed hex value as canonical. Contrast pairs must be tested for each semantic role.

Typography direction: Inter for primary UI text and Manrope for selected display/alternate roles, subject to platform font availability and legibility validation.

Spacing: 8pt base rhythm with a documented scale. Radius and elevation must be tokenized and used with restraint; not every surface needs a shadow or card container.

## 4. Universal application shell

### Desktop / large tablet
1. Product identity and workspace context.
2. Global search/command entry.
3. Global utilities: notifications, intelligence entry, app switcher and profile as applicable.
4. Persistent left navigation with product-configured destinations.
5. Main workspace with title/context, task actions, content and operational data.
6. Optional contextual intelligence panel, docked or collapsible according to task and available width.

### Phone / compact
1. Compact product header with navigation access and essential global actions.
2. Task-first content hierarchy; do not scale desktop columns down mechanically.
3. Native bottom navigation or another platform-appropriate navigation pattern.
4. Contextual assistant available without obscuring the primary task.
5. Sticky primary action only when it materially improves task completion and does not cover content.

### Responsive rules
- Breakpoints are based on available content width, not device marketing labels.
- Navigation, assistant visibility, content density and column count adapt as a coordinated layout.
- Reflow must preserve user task, selection, scroll context and entered data.
- Never require horizontal scrolling for core workflows unless the domain data genuinely requires it; provide an accessible alternative.

## 5. Domain variability contract

Every product may configure:
- Navigation destinations and their hierarchy.
- Workspace modules and content ordering.
- Domain-specific data visualizations and operational objects.
- Role/permission-aware actions.
- Task-specific assistant prompts and context.
- Density defaults within approved design tokens.

Every product must retain:
- Shell geometry and navigation conventions.
- Semantic tokens and component contracts.
- Accessibility, focus and feedback behaviour.
- Responsive and state-transition rules.
- Human approval boundaries for consequential actions.

Examples:
- UniRetail: POS, inventory, purchases, customers, repair and accounts.
- UniMed: medicine, batch, FEFO, purchase, inventory, dispensing and supplier ledger.
- UniGuard: device, case, service workflow and lifecycle.
- UniForge / AiForge: projects, agents, execution, verification and engineering intelligence.

## 6. Component and interaction contracts

Shared components must specify anatomy, semantics, inputs, events, variants, states, responsive behaviour, accessibility, adaptation permissions, test tags, error handling and graceful fallback.

Minimum shared families:
- AppShell, ProductHeader, GlobalCommandBar, NavigationRail, BottomNavigation.
- PageHeader, Breadcrumbs, WorkspaceTabs, FilterBar.
- MetricCard, DataRow, DataTable, ChartFrame, StatusBadge.
- PrimaryButton, SecondaryButton, IconButton, SearchField, SelectField.
- EmptyState, LoadingState, OfflineState, ErrorState, ConfirmationDialog.
- ContextPanel, AssistantEntry, SuggestionCard, ActivityFeed.

Components must not encode product business logic or authorization decisions.

## 7. Intelligence and adaptation

L0–L3 remain governed:
- L0 Stable: persistent shell and predictable baseline.
- L1 Assistive: suggestions, highlights and annotations.
- L2 Adaptive: bounded, reversible changes to layout, density and prioritization.
- L3 Composed: composition only from approved typed components and validated contracts; generative authoring is not implied.

AI may propose experience changes; deterministic validation and explicit policy decide what may render. Experience adaptation must never silently mutate business, authorization or transaction state.

### Contract portability

UDES standardizes meaning and invariants; platform adapters provide native presentation and interaction. Shared contract semantics include stable identity, state ownership, accessibility intent, proposal scope, adaptation limits and version compatibility. Each adapter declares supported capabilities and contract versions. Unsupported behavior falls back to a safe stable experience and is observable to the host; adapters cannot silently drop accessibility, state-preservation or authorization guarantees. Pixel identity is not a portability requirement.

## 8. Conformance gates for every future Uni product

A product is not UDES-conformant merely because it uses the palette. It must pass:
1. Shell anatomy and navigation consistency review.
2. Token and typography conformance.
3. Component contract and state coverage.
4. Phone, medium and expanded layout review.
5. Keyboard, TalkBack/screen-reader, RTL and large-font checks.
6. Contrast and touch-target checks.
7. Focus, selection and input preservation during reflow.
8. Consequential-action and assistant-governance review.
9. Visual regression against approved reference screens.
10. Contract-version and adapter-capability compatibility, including safe fallback when a capability is unsupported.

## 9. Implementation sequence

1. Consolidate the P1 Warm Editorial tokens and resolve conflicting palette values.
2. Stabilize platform-neutral shell/component semantics and state/accessibility contracts.
3. Build the Android/Compose and Web/React adapters against those contracts; delivery order is decided after compatibility review.
4. Validate the UniDesign Business Space with synthetic, host-neutral content, then prove portability with a synthetic second-domain scenario. The UniRetail reference image informs visual quality only; consuming product projects are not accessed.
5. Add conformance tests and a versioned adoption guide for both adapters.

## 10. Explicit non-goals

- Pixel-identical screens across every product and device.
- Forcing the assistant panel into every screen.
- Applying shadows, gradients, glass or rounded cards to every element.
- Allowing product teams to fork the canonical tokens without governance.
- Treating a static visual mockup as proof of accessibility, responsive behaviour or production readiness.
