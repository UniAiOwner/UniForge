# UniDesign — Component Anatomy & State Matrix

**Version:** 1.0.0-draft  
**Status:** Contract baseline for prototype planning; APIs and numeric thresholds remain unimplemented and require validation.  
**Date:** 2026-12-21  
**Related:** [Component Architecture](COMPONENT_ARCHITECTURE.md), [Visual System Specification](VISUAL_SYSTEM_SPECIFICATION.md), [Visual Constitution](VISUAL_CONSTITUTION.md)

## 1. Purpose and scope

This document specifies the first 20 shared component families approved for detailed design. It is a semantic and behavioural contract, not a finished component SDK or a mandate to implement every component immediately.

All components must:
- use semantic tokens, native platform accessibility semantics and stable identity;
- expose typed properties and semantic intent events;
- keep presentation state separate from application, authorization and transaction state;
- preserve user input, focus and task progress through supported layout/density changes;
- provide deterministic L0 behaviour and graceful fallback;
- declare which L1–L3 adaptations are allowed;
- avoid hidden side effects and untrusted executable content.

## 2. Shared state vocabulary

| State | Meaning | Required handling |
|---|---|---|
| Idle | Available, no active interaction | Clear affordance and semantic role |
| Hovered | Pointer is over control | Optional pointer feedback; never sole feedback |
| Focused | Keyboard/accessibility focus | Visible focus indicator and logical order |
| Pressed | Activation in progress | Immediate feedback; no false success |
| Selected | Current choice/state | Programmatic selected state plus visual cue |
| Disabled | Not currently operable | Explain reason when useful; preserve discoverability |
| Loading | Work requested and pending | Announce progress; prevent duplicate submission where relevant |
| Success | Host-confirmed success | Only show after authoritative result |
| Warning | Attention required | Explain risk and next step |
| Error | Operation/validation failed | Explain recovery; preserve safe user input |
| Empty | No content/results | Explain why and offer relevant next step |
| Read-only | Visible but not editable | Expose read-only semantics |
| Stale | Data may not be current | Show freshness and safe refresh path |

Not every state applies to every component. Component contracts must specify applicable states and transitions.

## 3. Adaptation levels

- **L0 Stable:** canonical baseline; full essential task completion.
- **L1 Assistive:** emphasis, inline help, recommendations and explanations; no unrequested structural rearrangement.
- **L2 Adaptive:** bounded, reversible grouping, density, prominence and supported layout changes.
- **L3 Composed:** composition from trusted, typed, registered components and approved slots only. Generative authoring is not implied by this label.

No adaptation level grants data mutation, permission or transaction authority.

## 4. Component anatomy and state matrix

### C01 — Button

**Purpose:** Initiate a clearly described user-requested action.

**Anatomy:** container; label; optional leading/trailing icon; optional progress indicator; optional supporting/disabled reason.

**Variants:** primary, secondary, tertiary, destructive, quiet, full-width. Avoid multiple primary actions in one local decision region without workflow justification.

**States:** idle, hovered, focused, pressed, disabled, loading, success feedback, error feedback. Loading must not be confused with success.

**Inputs:** stable id, label, semantic action intent, hierarchy, enabled state, loading state, optional icon, optional accessible description.

**Events:** activate intent; request explanation where supported. Host resolves and authorizes the action.

**Accessibility:** native button role; accessible name from label; keyboard activation; visible focus; touch target follows platform accessibility guidance; announce disabled/loading state.

**Responsive:** label may wrap; icon may be hidden only if meaning remains clear; hit area must remain usable.

**Adaptation:** L1 may emphasize; L2 may move within an explicitly declared action group but cannot hide the primary action; L3 may compose from catalog. Action capability never increases through adaptation.

**Failure/fallback:** disabled reason, retry or safe error state; no optimistic success.

### C02 — Icon Button

**Purpose:** Compact action with a universally understandable icon or explicit accessible name.

**Anatomy:** hit target; icon; optional badge; focus/pressed surface; tooltip/label when available.

**Variants:** standard, quiet, selected, destructive, toggle.

**States:** idle, hover, focus, pressed, selected, disabled, loading, error.

**Inputs:** stable id, icon token, accessible label, action intent, toggle state if applicable.

**Events:** activate; toggle request only for true toggle semantics.

**Accessibility:** never icon-only without accessible name; tooltip is supplementary, not the only label; announce toggle state.

**Responsive:** preserve hit target even when visual glyph is small.

**Adaptation:** may become labelled button at larger density/assistive needs; cannot silently change action meaning.

**Fallback:** render labelled text action if icon unavailable.

### C03 — Text / Numeric Input

**Purpose:** Collect or edit user-provided data.

**Anatomy:** persistent label; input surface; optional leading/trailing affordance; helper text; validation message; character/format hint.

**Variants:** text, multiline, numeric, currency, password/secure (host-controlled), read-only.

**States:** empty, populated, focused, disabled, read-only, validating, invalid, valid, loading where remote validation exists.

**Inputs:** stable field id, label, value, input type, constraints, required flag, helper, validation result, formatting/locale policy.

**Events:** value-change intent; focus/blur; validation request. Submission is a separate host-owned action.

**Accessibility:** persistent programmatic label; error associated with field; keyboard/input mode appropriate to type; screen reader announces required and invalid states.

**Responsive:** wraps helper/error text; retains value across reflow, density changes and recoverable failures.

**Adaptation:** L1 may show contextual help; L2 may group fields but not reorder dependencies or hide errors; L3 may generate a form only from approved field schemas. Prefill is never consent to submit.

**Fallback:** local editing remains possible where safe; preserve draft if validation/network fails.

### C04 — Search Field

**Purpose:** Find content or invoke a clearly scoped query.

**Anatomy:** label/placeholder; query input; search affordance; clear action; optional scope/filter chip; result/status region.

**Variants:** global command search, local list search, filter search, predictive search.

**States:** empty, typing, focused, loading, results, no results, error, cleared.

**Inputs:** stable id, query, scope, hint, debounce policy, suggestion source and freshness.

**Events:** query-change, submit-query, clear, select-suggestion. Selecting a suggestion does not execute a consequential operation.

**Accessibility:** named search role; keyboard submit/clear; announce result count and loading/no-result status.

**Responsive:** query field expands within available space; suggestions remain navigable without pointer.

**Adaptation:** L1 may offer relevant query suggestions; L2 may expose task-specific scope; L3 may compose approved filters. Never silently broaden data scope or permissions.

**Fallback:** deterministic local search or explicit unavailable state.

### C05 — Select / Combobox

**Purpose:** Choose one or more values from a constrained option set.

**Anatomy:** label; trigger/input; selected value(s); option list; optional search; validation/help.

**Variants:** single select, multi-select, searchable, grouped, async.

**States:** closed, open, focused, highlighted, selected, disabled, loading, empty, error.

**Inputs:** options with stable ids, selection, cardinality, searchability, disabled options, validation.

**Events:** open, option-highlight, selection-change, dismiss. Host handles persistence.

**Accessibility:** platform-native listbox/combobox semantics; keyboard navigation; announce selected/disabled options; focus returns to trigger on close.

**Responsive:** popover may become a full-screen or bottom-sheet selector on constrained surfaces without changing option identity.

**Adaptation:** can recommend an option only with rationale; cannot auto-commit a consequential selection without explicit user intent.

**Fallback:** native platform picker or plain accessible list.

### C06 — Checkbox

**Purpose:** Toggle an independent boolean or a clearly defined group selection.

**Anatomy:** checkbox indicator; persistent label; optional description; optional indeterminate state.

**Variants:** standalone, list row, group parent.

**States:** unchecked, checked, indeterminate, focused, disabled, invalid.

**Inputs:** checked, label, description, required/disabled.

**Events:** toggle intent.

**Accessibility:** checkbox role and checked/mixed state; label and description associated; keyboard Space activation.

**Responsive:** entire labelled row may be the hit region.

**Adaptation:** may be grouped or compacted; must not change checked values due to layout changes.

**Fallback:** native checkbox.

### C07 — Switch

**Purpose:** Enable/disable a persistent setting with immediate, reversible effect.

**Anatomy:** switch control; persistent setting label; explanation; optional current status.

**Variants:** standard, settings row, guarded/managed.

**States:** on, off, focused, disabled, pending, error.

**Inputs:** value, label, description, pending, managed/locked reason.

**Events:** change request; host returns confirmed value or rejection.

**Accessibility:** switch role, on/off state, accessible name; do not rely on colour alone.

**Responsive:** label and description wrap; control remains associated.

**Adaptation:** may suggest a setting but cannot toggle it autonomously when privacy, security, billing or access is affected. No hidden changes.

**Fallback:** native switch and explicit failure rollback.

### C08 — Tabs

**Purpose:** Switch among peer views within the same context.

**Anatomy:** tab list; tab items; selected indicator; associated panel.

**Variants:** primary, secondary, scrollable, compact.

**States:** selected, unselected, focused, disabled, loading panel, panel error.

**Inputs:** stable tab ids, labels, selected id, panel mapping.

**Events:** select-tab.

**Accessibility:** tablist/tab/tabpanel semantics where appropriate; keyboard navigation; selected state announced; focus and panel association preserved.

**Responsive:** overflow may scroll or transform into a labelled selector; do not silently drop destinations.

**Adaptation:** may recommend a tab or highlight relevant one; must not switch user context unexpectedly during active editing.

**Fallback:** accessible list of destinations.

### C09 — Badge

**Purpose:** Show a short category, count or non-authoritative label.

**Anatomy:** text/icon; optional semantic status; optional count.

**Variants:** neutral, accent, success, warning, danger, info, count.

**States:** static; loading only for asynchronously resolved count if needed.

**Inputs:** label, semantic category, optional count and accessible expansion.

**Events:** none by default; interactive filters must use a separate control contract.

**Accessibility:** status meaning expressed in text; decorative badges hidden from accessibility tree only when redundant.

**Responsive:** truncate only nonessential labels with accessible full text; counts must preserve meaning.

**Adaptation:** may collapse into text or icon-plus-label; cannot be the only indication of critical status.

**Fallback:** plain text label.

### C10 — Status Indicator

**Purpose:** Communicate authoritative or clearly attributed state.

**Anatomy:** status icon/shape; label; optional timestamp/source; optional detail action.

**Variants:** neutral, success, warning, critical, informational, pending, stale/offline.

**States:** current status plus pending transition where relevant.

**Inputs:** status enum, label, source/provenance, timestamp/freshness, severity.

**Events:** optional request-details.

**Accessibility:** announce textual status and severity; never colour-only; live announcements only for meaningful changes.

**Responsive:** preserve critical text; metadata may move to details.

**Adaptation:** may increase emphasis based on task relevance; cannot invent or upgrade status severity.

**Fallback:** text and timestamp/source.

### C11 — Card

**Purpose:** Group a coherent unit of content or a single summary.

**Anatomy:** optional header; main content; metadata/footer; optional action region.

**Variants:** summary, metric, actionable, media, selectable, compact.

**States:** default, hover, focused/selectable, selected, loading, empty, error.

**Inputs:** semantic role, content slots, stable id, optional action intent.

**Events:** selection or explicit action; whole-card activation only when interaction semantics are unambiguous.

**Accessibility:** meaningful grouping and heading hierarchy; nested interactive controls remain independently reachable.

**Responsive:** reflow content; do not force a fixed card height for variable text.

**Adaptation:** L1 emphasize; L2 summarize/expand with disclosure and stable identity; L3 compose from trusted slots. Critical content cannot be silently discarded.

**Fallback:** semantic section/list item.

### C12 — Panel

**Purpose:** Persistent or contextual region for related content/work.

**Anatomy:** header/title; optional controls; body; optional footer; resize/collapse affordance where supported.

**Variants:** base, contextual, inspector, assistant, side panel, full-width.

**States:** expanded, collapsed, focused, loading, empty, error, pinned.

**Inputs:** stable panel id, title, content, placement constraints, collapse/pin state.

**Events:** collapse/expand, pin/unpin, close, request-focus.

**Accessibility:** region landmark with accessible name; controls labelled; focus management when opened/closed.

**Responsive:** side panel may become sheet or stacked region; preserve content and return path.

**Adaptation:** may resize/reposition within declared layouts; user pin/lock overrides automatic changes; never cover critical controls.

**Fallback:** inline region in reading order.

### C13 — Dialog / Sheet

**Purpose:** Present focused information or request a deliberate decision.

**Anatomy:** title; description; content; primary/secondary actions; close/dismiss control; optional severity.

**Variants:** informational, form, confirmation, destructive confirmation, bottom sheet, full-screen.

**States:** opening, open, validating, submitting, success, error, closing.

**Inputs:** title, description, content, modality, dismissal policy, actions and focus target.

**Events:** confirm, cancel, dismiss, field intents. Host owns operation and authorization.

**Accessibility:** modal semantics where appropriate; initial focus; focus trap only for modal surfaces; Escape/back behaviour; return focus to invoker; announce validation and outcome.

**Responsive:** dialog may become full-screen sheet; actions remain discoverable and correctly ordered.

**Adaptation:** cannot be opened as an interruption during high-risk work without policy; generated confirmation must accurately describe the host operation.

**Fallback:** inline confirmation flow with equivalent semantics.

### C14 — Navigation

**Purpose:** Move between stable application destinations and expose current location.

**Anatomy:** navigation container; destination items; icons/labels; selected state; optional grouping and overflow.

**Variants:** rail, drawer, bottom navigation, top navigation, compact rail.

**States:** current, inactive, focused, disabled, expanded/collapsed, badge.

**Inputs:** stable destination ids, labels, hierarchy, selected destination, availability.

**Events:** navigate intent.

**Accessibility:** navigation landmark; labelled destinations; selected/current state announced; keyboard order and back behaviour defined.

**Responsive:** transform among supported forms without changing destination identity or order; overflow must remain discoverable.

**Adaptation:** L0 preserves canonical navigation; L1 may highlight; L2 may expose a contextual shortcut but cannot remove canonical access; L3 cannot invent privileged destinations.

**Fallback:** complete accessible destination list.

### C15 — Metric / KPI

**Purpose:** Present a decision-relevant quantitative value.

**Anatomy:** metric label; value and unit; comparison/baseline; time window; trend/status; provenance/freshness.

**Variants:** headline, compact, comparison, target/progress, trend.

**States:** current, loading, empty, stale, error, unavailable.

**Inputs:** value, unit/currency, precision, time range, comparison basis, source, freshness and status.

**Events:** optional open-detail.

**Accessibility:** value and context read as one meaningful phrase; trend has textual explanation; formatting respects locale and units.

**Responsive:** value may scale/wrap; precision must not be silently rounded in ways that change decisions.

**Adaptation:** may prioritize relevant metrics or show compact form; cannot change units, timeframe or comparison basis without disclosure.

**Fallback:** labelled text value with freshness and source.

### C16 — Chart

**Purpose:** Reveal patterns, comparisons and change over time.

**Anatomy:** title; chart plot; axes/labels; legend; selected datum/tooltip; summary; accessible table/data alternative.

**Variants:** line, bar, stacked, area, distribution, sparkline (only when context is explicit).

**States:** loading, populated, empty, stale, error, selected point.

**Inputs:** typed series, values, units, x-domain, y-domain, aggregation, time range, source and freshness.

**Events:** select datum, change range/filter, request table view.

**Accessibility:** textual summary and data table alternative; keyboard/screen-reader exploration; no colour-only series encoding; chart scale/units explained.

**Responsive:** simplify labels or switch to table on narrow surfaces; do not hide important data silently.

**Adaptation:** may change visualization type only if semantics remain valid and user can inspect data; no misleading axis/domain manipulation.

**Fallback:** table plus concise trend summary.

### C17 — Data Table

**Purpose:** Compare, scan and act on structured records.

**Anatomy:** caption/title; column headers; rows/cells; row identity; sorting/filtering; selection; pagination/virtualization status.

**Variants:** read-only, selectable, sortable, editable, compact, responsive card/list transformation.

**States:** loading, populated, empty, filtered-empty, selected, editing, stale, error.

**Inputs:** stable row keys, typed columns, sort/filter model, selection model, pagination and provenance.

**Events:** sort, filter, select, open-row, edit intent. Host owns persistence and mutation.

**Accessibility:** table/grid semantics chosen correctly; header associations; keyboard navigation; announce sort and selection; responsive alternative preserves labels.

**Responsive:** horizontal scroll or semantic row transformation; never drop columns without an explicit reveal path.

**Adaptation:** may prioritize columns, summarize or group with explanation; preserve row identity, selection, edits and sort/filter state. Cannot mutate data.

**Fallback:** labelled record list or downloadable/exportable data where supported.

### C18 — List

**Purpose:** Present ordered or unordered collections of related items.

**Anatomy:** list container; stable item; primary text; optional secondary text; metadata; leading/trailing affordance.

**Variants:** plain, interactive, grouped, selectable, timeline-like.

**States:** default, selected, focused, disabled, loading, empty, error.

**Inputs:** stable item ids, ordering, grouping, content slots and actions.

**Events:** select, open, reorder request where explicitly supported.

**Accessibility:** list/list-item semantics; meaningful item labels; actions independently labelled; selection announced.

**Responsive:** metadata may wrap or move to detail; preserve item identity and order semantics.

**Adaptation:** may group or compact with reversible expansion; user reorder/selection and scroll position preserved.

**Fallback:** simple semantic list.

### C19 — Assistant Surface

**Purpose:** Provide contextual intelligence, explanation and task assistance without impersonating application authority.

**Anatomy:** assistant identity; mode/context header; conversation or task body; source/provenance area; composer; suggested prompts; capability/status controls.

**Variants:** side panel, inline assistant, full-screen workspace, compact command surface.

**States:** idle, listening/input, thinking, streaming, proposal-ready, waiting-for-authorization, executing, confirmed, failed, unavailable, paused.

**Inputs:** context scope, messages, source citations/provenance, capabilities, status and user preference.

**Events:** submit prompt, stop, dismiss, request source, accept proposal, request edit. Tool execution is host-mediated.

**Accessibility:** streaming announcements throttled and user-controllable; keyboard navigation; focus not stolen; status changes announced; full transcript available.

**Responsive:** side panel may become dedicated workspace; preserve conversation and task context.

**Adaptation:** may change presentation density and surface placement within user preference; must disclose context scope and distinguish generated content from source data. Cannot execute tools solely because a message was generated.

**Fallback:** static help, search or clear unavailable state; preserve draft input.

### C20 — Suggestion / Approval Surface

**Purpose:** Present a recommendation or proposed operation, then collect explicit human decision when required.

**Anatomy:** proposal label; concise rationale; expected effect/scope; source/confidence context where meaningful; preview/diff; risk/reversibility; accept/edit/reject controls; status.

**Variants:** suggestion, ranked recommendation, plan preview, approval request, consequential action confirmation.

**States:** proposed, expanded, edited, accepted, rejected, awaiting authorization, authorized, executing, confirmed, failed, expired.

**Inputs:** proposal id/version, source/provenance, target scope, expected effect, risk class, reversibility, expiration, host policy status.

**Events:** inspect, edit, accept intent, reject, request changes, request authorization, cancel. Accepting a proposal is not itself a transaction commit unless the host explicitly defines and confirms that workflow.

**Accessibility:** clearly announce that content is a proposal; explain consequences in plain language; keyboard-accessible preview and controls; result status announced.

**Responsive:** preserve full consequence text and preview; never hide risk behind hover-only affordance.

**Adaptation:** may improve explanation and emphasize risk; may not preselect acceptance, auto-approve or conceal material consequences at any L-level.

**Fallback:** plain text proposal with explicit host-controlled actions; if provenance is missing, label it accordingly.

## 5. Cross-component invariants

1. **No false success:** only host-confirmed outcomes may enter success state.
2. **No implicit consent:** suggestion, prefill, selection or preview is not authorization to submit or commit.
3. **No state leakage:** visual adaptation cannot mutate business, authorization or transaction state.
4. **Stable identity:** keys are semantic identifiers, not list indices or transient visual positions.
5. **Preserve user work:** layout, density, theme and renderer changes preserve draft values and task progress where technically possible.
6. **Accessible equivalence:** every essential action and data point has an accessible representation.
7. **Provenance:** generated recommendations and business facts are visually distinguishable.
8. **Safe fallback:** unknown, unsupported or invalid components render a stable fallback or are rejected; they never execute arbitrary code.
9. **User control:** users can dismiss, pause or override nonessential adaptation; pinned/manual preferences take precedence.
10. **No surprise navigation:** automatic changes cannot steal focus or silently change the active workflow.

## 6. Cross-component test matrix

| Test class | Required scenarios | Evidence |
|---|---|---|
| Schema | Valid, missing, malformed, unknown fields/types | Validation results |
| Identity | Insert, delete, sort, reorder, filter | Stable keys and state snapshots |
| Input preservation | Reflow, density change, renderer recreation, recoverable error | Before/after value comparison |
| Accessibility | Screen reader, keyboard, focus, touch, text scaling | Automated checks plus manual audit |
| Visual | Light/dark, contrast, high contrast, reduced motion, localization | Screenshot and contrast reports |
| Adaptation | L0, L1, L2, L3 permitted and forbidden changes | Policy decision logs |
| State isolation | Attempt to mutate business/permission/transaction state via presentation event | Rejection and unchanged authoritative state |
| Resilience | Offline, stale, loading, empty, timeout, host failure | Fallback snapshots and recovery |
| Security | Untrusted label/content, unknown component, unsafe URL/action metadata | Sanitization/rejection evidence |
| User agency | Dismiss, pause, revert, manual override | Interaction traces and user study |

## 7. Prioritized implementation sequence

Do not implement all 20 components simultaneously.

**Batch 1 — foundation showcase**
- Button and Icon Button
- Text/Numeric Input and Search
- Badge and Status Indicator
- Card and Panel
- Navigation

**Batch 2 — data and selection**
- Select, Checkbox, Switch, Tabs
- Metric/KPI, Chart, Data Table, List

**Batch 3 — intelligence and decision**
- Dialog/Sheet
- Assistant Surface
- Suggestion/Approval Surface

The first Compose showcase should implement a narrow subset with test coverage and stable L0 baseline. Additional components are added only when the prototype requires them.

## 8. Exit criteria for this specification

- [x] First 20 component families have purpose, anatomy, variants, states, events and adaptation boundaries.
- [x] Cross-component state and authority invariants documented.
- [x] Cross-component test classes and evidence expectations defined.
- [ ] Android Compose mapping and API signatures reviewed.
- [ ] WCAG 2.2 AA and applicable native accessibility requirements mapped to concrete tests.
- [ ] Contrast/token verification completed.
- [ ] Prototype usability tests and task baselines completed.
- [ ] Independent component architecture review completed.

This document is a draft contract, not a claim that these exit criteria have all passed.
