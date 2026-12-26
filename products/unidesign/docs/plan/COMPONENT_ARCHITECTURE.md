# UniDesign — Component Architecture

**Version:** 1.0.0-draft  
**Status:** Architecture proposal for review; no production component SDK is implemented or authorized by this document.  
**Date:** 2026-12-21  
**Governing documents:** [Visual Constitution](VISUAL_CONSTITUTION.md), [Visual System Specification](VISUAL_SYSTEM_SPECIFICATION.md)

## 1. Purpose

Define a reusable, accessible, adaptive component architecture for UniDesign-powered products. The architecture must support a coherent experience grammar across Android, web and desktop without forcing identical pixels, layouts or domain workflows.

The flagship UniCortex Business Workspace is the first reference environment. It is not the universal template.

## 2. Architectural principles

1. **Semantic identity before appearance:** components express meaning and behaviour; renderers own platform-native presentation.
2. **Stable identity:** component and data identity must survive updates, reordering and density changes.
3. **Composition over monoliths:** complex patterns compose smaller primitives and domain components.
4. **Adaptation by contract:** components declare which properties may adapt and which are invariant.
5. **Accessible by construction:** semantics, focus, keyboard/touch operation and text scaling are part of component contracts.
6. **Explicit state ownership:** presentation state is separate from application, authorization and transaction state.
7. **Deterministic fallback:** unsupported or invalid adaptive content falls back to a known stable representation.
8. **Progressive capability:** L0 baseline works without an AI service; L1–L3 add governed capabilities.
9. **Platform respect:** use native controls and conventions where they improve usability and accessibility.
10. **Evidence before abstraction:** add shared primitives only when multiple real use cases justify them.

## 3. Component taxonomy

### Layer A — Foundation primitives

Small semantic building blocks, not complete workflows:
- Text and numeric value
- Icon and icon label
- Divider and spacing
- Surface and container
- Badge and status indicator
- Progress and loading indicator
- Focus ring and selection marker
- Tooltip / supporting description

### Layer B — Interaction primitives

Reusable controls with explicit input and output contracts:
- Button and icon button
- Text input, numeric input, search field
- Checkbox, radio, switch, segmented control
- Select / combobox
- Date/time picker
- Menu, popover and tooltip
- Tabs and disclosure
- Dialog, sheet and confirmation surface
- Keyboard command / shortcut affordance

### Layer C — Information components

Components optimized for understanding and scanning:
- Metric / KPI
- Trend and chart
- Table and data grid
- List and grouped list
- Timeline and activity feed
- Empty state
- Alert / inline validation
- Summary and detail panel
- Filter and query builder
- Provenance / source indicator

### Layer D — Workspace patterns

Compositions of primitives and information components:
- Application shell
- Primary navigation (rail, drawer, bottom bar)
- Workspace header and breadcrumb
- Contextual assistant panel
- Command/search surface
- Dashboard grid
- Master-detail workspace
- Task/focus workspace
- Multi-panel analysis workspace
- Notification centre
- Settings and experience controls

### Layer E — Intelligence patterns

Governed patterns for AI-mediated interaction:
- Suggestion card
- Explanation / rationale panel
- Draft or preview surface
- Plan with ordered steps
- Approval / authorization request
- Tool/action progress
- Confirmed result / failure
- Human handoff / escalation
- Adaptation explanation and revert control

### Layer F — Domain extensions

Product-owned, semantically typed extensions:
- Retail: stock item, purchase, sale, supplier balance.
- Pharmacy: medicine, batch, expiry, FEFO warning.
- Device service: device case, repair status, warranty.
- Engineering: repository, build, test, issue, deployment.

Domain components MUST reuse foundation tokens and accessibility contracts, but MUST NOT be forced into generic cards if a domain-native table, timeline, form or workflow is clearer.

## 4. Component contract

Every shared component specification MUST define:

| Contract field | Required content |
|---|---|
| Identity | Stable component type, version and instance key semantics |
| Purpose | User problem and semantic role |
| Anatomy | Named internal regions and content slots |
| Inputs | Typed properties, data shape, defaults and validation |
| Outputs | Events/callback intents; no hidden side effects |
| Variants | Supported visual/behavioural variants and intended use |
| States | Default, hover, focus, pressed, selected, disabled, loading, error, empty, success as applicable |
| Accessibility | Role, name, description, state, focus order, keyboard and screen-reader behaviour |
| Responsive | Minimum usable size, reflow, overflow and platform adaptation |
| Density | Which content/spacing may change and which content is invariant |
| Adaptation | L0–L3 capability declaration and restrictions |
| Security | Untrusted content handling, action boundary and data sensitivity |
| Testing | Unit, interaction, accessibility and visual regression cases |
| Fallback | Stable behaviour when data, model, network or component capability is unavailable |

A component without a complete contract is experimental and MUST NOT enter the trusted shared catalog.

## 5. State model

Component state is partitioned into four domains:

1. **Presentation state:** expanded/collapsed, selected tab, local filter display, density and transient focus.
2. **Application state:** actual business objects, values, workflow status and user-entered data.
3. **Authorization state:** permissions and host policy decisions.
4. **Transaction state:** operation lifecycle and authoritative commit result.

A presentation update MUST NOT mutate the other three domains. An event emitted by a component expresses user intent; the host application decides whether the intent is permitted and how to execute it.

Component state ownership:
- Renderer owns ephemeral visual mechanics.
- Feature/application layer owns business state.
- Host authorization layer owns permission decisions.
- Transaction service owns commit truth.
- Adaptive runtime may propose presentation changes but cannot claim authority over application or transaction state.

## 6. Stable identity and composition

- Every stateful repeated component MUST have a stable key derived from semantic data identity, not current list position.
- Reordering or density changes MUST preserve user input, focus where feasible, scroll position and selection.
- Composition MUST declare parent/child constraints and supported slots.
- A component MUST NOT inspect arbitrary sibling internals to infer business meaning.
- Unknown component types MUST fail closed to a safe fallback; they MUST NOT execute supplied code.
- Component catalogs MUST be versioned and capability-scoped.

## 7. Adaptive capability declarations

Each component declares adaptation permissions using a typed capability profile.

| Capability | Meaning | Default |
|---|---|---|
| Emphasis | Change prominence without changing meaning | Allowed within bounds |
| Density | Show summary or expanded detail | Allowed if no essential information is lost |
| Grouping | Group related items | Allowed with stable item identity |
| Ordering | Reorder noncritical items | Restricted; preserve semantic order where meaningful |
| Visibility | Collapse secondary content | Restricted; disclose how to reveal it |
| Structure | Change component composition | Requires declared supported layouts |
| Action | Add, remove or invoke operations | Not granted by visual adaptation |
| Data mutation | Change business data | Never granted by component adaptation |

### Level behaviour

- **L0 Stable:** render canonical baseline. All core workflows must work here.
- **L1 Assistive:** add highlights, recommendations and explanations. No unrequested structural rearrangement.
- **L2 Adaptive:** apply declared emphasis, grouping, density and supported layout variants. Preserve identity, state and reversibility.
- **L3 Composed:** compose only from registered, typed, versioned catalog components and approved slots. Generative authoring is not implied by the user-facing label. Validate schema, policy, accessibility and host constraints before rendering.

No level grants transaction authority. L3 does not mean arbitrary code generation.

## 8. Interaction event model

Components emit typed semantic intents such as:
- Activate
- Select
- Expand / collapse
- Change value
- Submit request
- Dismiss suggestion
- Request explanation
- Request undo
- Request authorization

These are not direct transaction commands. The host resolves identity, validates input, checks authorization, performs operations and returns authoritative outcomes. Consequential operations require application-specific confirmation and permission checks even if the user interacts with a component labelled “Run” or “Approve”.

## 9. Core component families — first specification priority

### 9.1 Action family

Button, icon button, split button and action menu. Must declare hierarchy, consequence, disabled reason, loading state and keyboard/touch behaviour. Destructive and irreversible actions require clear consequence disclosure and host authorization.

### 9.2 Navigation family

Application shell, rail, drawer, bottom navigation, tabs and breadcrumb. Destination identity and current location must remain clear across responsive transformations. AI density adaptation cannot silently remove primary navigation.

### 9.3 Surface family

Card, panel, sheet, dialog and popover. Use semantic grouping; avoid nested-card proliferation. Modal surfaces must manage focus, dismissal and return focus correctly.

### 9.4 Information family

Metric, status, chart, table, list, timeline and detail panel. Must provide units, time range, data freshness/provenance where relevant and accessible nonvisual alternatives.

### 9.5 Input family

Text, numeric, search, date/time, select and selection controls. Labels remain available; validation is announced; entered data survives reflow, adaptation and recoverable errors. Prefill is not consent to submit.

### 9.6 Intelligence family

Suggestion, explanation, plan, draft, authorization, progress and outcome. The visual system must distinguish generated proposal, pending action, authorized action and confirmed result. AI-originated content must not impersonate authoritative application data.

## 10. Component catalog governance

The trusted catalog must include:
- component type and semantic version;
- schema and validation rules;
- supported renderer/platform capabilities;
- accessibility declaration;
- adaptation capability profile;
- security classification and allowed data classes;
- test evidence and deprecation policy.

Only registered components can be composed by L3. External developers may extend catalogs through an explicit registration and review process. Untrusted catalogs are isolated and cannot inherit privileged host actions by default.

## 11. Testing and conformance

For every component, validate:
1. Contract/schema validation and invalid-input rejection.
2. Stable identity under insertion, deletion, sorting and reordering.
3. Keyboard, touch, screen-reader and focus behaviour.
4. Text scaling, localization, contrast and reduced motion.
5. Responsive layout and overflow.
6. L0 baseline and declared L1–L3 adaptation permissions.
7. Preservation of application and transaction state.
8. Offline, stale data, loading, failure and unknown-component fallback.
9. Visual regression across supported themes and renderers.
10. User comprehension for suggestions, pending operations and confirmed outcomes.

The first prototype should compare a stable native baseline with bounded adaptive composition; no universal performance or usability threshold is asserted before baseline measurements exist.

## 12. First implementation-neutral showcase

Build a showcase specification with:
- Application shell and responsive navigation.
- Metric and status components.
- Table/list with stable item identity.
- Contextual assistant surface.
- Suggestion, plan, approval and outcome states.
- Density controls and adaptation explanation.
- Light/dark, text scaling, reduced motion and offline states.

Android Jetpack Compose is the first validation target. The showcase should be implementable with native Compose components whether or not A2UI is used. A2UI remains an isolated protocol/renderer candidate, not a required dependency.

## 13. Non-goals

This document does not:
- define final Compose APIs, web component APIs or SDK package boundaries;
- approve A2UI, AG-UI, MCP or a proprietary wire protocol;
- define business workflows for every Uni product;
- authorize AI execution or data mutation;
- claim novelty for component catalogs, typed UI descriptions or deterministic renderers;
- establish production conformance before tests and review exist.

## 14. Next deliverables

1. Component anatomy and state matrices for the first 15–20 shared components.
2. Responsive layout pattern specifications.
3. Native Compose showcase implementation plan and isolated feasibility spike.
4. Accessibility and visual regression test matrix.
5. Catalog versioning and extension governance.
6. Flagship workspace prototype using the approved reference as visual direction.
