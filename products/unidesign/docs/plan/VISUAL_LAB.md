# UniDesign — Visual Identity Laboratory

**Version:** 1.1.0  
**Status:** Visual direction selected for prototype; comparative design definition complete; empirical usability/accessibility/technical exit evidence remains open.  
**Working visual direction:** Warm Editorial × Natural Enterprise restraint.  
**Branch:** `feature/unidesign-showcase-v0.1`

## 1. Purpose and decision

P1 defines the visual identity and interaction feel that P2 will implement. It does not freeze unvalidated production token values or claim usability certification.

The user-approved north star is the UniDesign Adaptive Business Dashboard, supported by the UniRetail desktop and mobile concepts.

**Selected direction for the next prototype: Warm Editorial × Natural Enterprise restraint.**

- Warm Editorial supplies warmth, approachability and recognizable personality.
- Natural Enterprise supplies precision, mature information hierarchy and operational trust.
- Soft Modern remains a supporting alternative for product surfaces where lighter, more open presentation is appropriate.
- Violet is not a default brand or AI color. Intelligence is communicated through useful hierarchy, context, timing, explanation and controlled assistance.

## 2. Four independent visual territories

These are deliberately distinct alternatives, not ingredients to blend before evaluation.

### T1 — Warm Editorial (selected prototype direction)
**Moodboard:** warm porcelain and ivory canvas; terracotta/orange action accent; restrained peach; sage and muted marigold support; deep evergreen/charcoal typography; subtle paper-like tonal surfaces; editorial spacing and confident numeric hierarchy.

**Personality:** human, composed, crafted, premium, approachable.

**Best suited:** business workspaces, retail operations, owner dashboards, customer-facing workflows.

**Risks:** too much warmth can reduce enterprise precision; pale surfaces can fail contrast; overuse of rounded cards can create visual noise.

### T2 — Natural Enterprise
**Moodboard:** mineral white, stone, warm grey, evergreen, muted brass and restrained blue-grey; crisp borders; disciplined grids; minimal shadow; high information density and compact data views.

**Personality:** dependable, analytical, quiet, highly operational.

**Best suited:** inventory, finance, analytics, security and administrative consoles.

**Risks:** can become cold or generic; may under-express the distinctive human warmth of UniDesign.

### T3 — Soft Modern
**Moodboard:** porcelain, mist blue, pale peach, soft graphite and limited coral; open whitespace; lightweight surfaces; simple geometry; restrained translucency.

**Personality:** contemporary, light, approachable, calm.

**Best suited:** mobile onboarding, consumer-oriented workflows, lightweight task surfaces.

**Risks:** can appear generic; weak contrast and excess whitespace can impair dense operational work.

### T4 — Precision Contrast
**Moodboard:** warm near-white or deep charcoal foundations; strong ink typography; one disciplined terracotta or evergreen accent; clear grid, crisp dividers and minimal elevation.

**Personality:** exact, serious, efficient, high-signal.

**Best suited:** POS, reconciliation, approvals, exception handling and high-consequence tasks.

**Risks:** may feel severe; less suitable as the only visual personality across the ecosystem.

## 3. Comparative evaluation — hypothesis, not user-study result

Scores are design-team hypotheses on a 1–5 scale. They are not measured usability outcomes and must be replaced or supplemented by representative user evaluation.

| Criterion | Weight | T1 Warm Editorial | T2 Natural Enterprise | T3 Soft Modern | T4 Precision Contrast |
|---|---:|---:|---:|---:|---:|
| Distinctiveness | 20% | 5 | 3 | 3 | 4 |
| Adaptive potential | 20% | 4 | 4 | 4 | 3 |
| Usability potential | 15% | 4 | 5 | 4 | 4 |
| Cross-product consistency | 15% | 5 | 5 | 4 | 4 |
| Visual sophistication | 10% | 5 | 4 | 4 | 4 |
| Accessibility potential | 10% | 3 | 5 | 3 | 5 |
| Technical feasibility | 10% | 5 | 5 | 5 | 5 |
| **Weighted hypothesis** | **100%** | **4.40** | **4.25** | **3.75** | **4.05** |

**Decision:** prototype T1 as the primary identity, borrow T2's discipline for data-dense screens, and allow T3/T4 patterns where task context justifies them. Do not call this an empirically proven winner until user testing and contrast validation are complete.

## 4. Selected visual DNA

### 4.1 Color roles — candidate seeds

| Semantic token | Candidate | Intended role |
|---|---|---|
| canvas | #F5F0E9 | Warm foundational environment |
| surface | #FFFCF8 | Primary content plane |
| surface.subtle | #EEE7DF | Quiet grouping |
| surface.raised | #FFFFFF | Raised content |
| text.primary | #26312F | Main text |
| text.secondary | #5F625D | Supporting text |
| border.subtle | #E3D9D0 | Quiet separation |
| border.strong | #B9AA9E | Strong boundary |
| accent.primary | #B96545 | Primary action / selected emphasis |
| accent.primary.soft | #F6E1D6 | Supporting warm tint |
| accent.sage | #78917B | Supportive visual accent |
| accent.evergreen | #293B36 | Strong secondary emphasis |
| accent.marigold | #D6B45E | Selective highlight |
| status.success | #237A52 | Success, with label/icon |
| status.warning | #9A5B0B | Warning, with label/icon |
| status.danger | #B42332 | Danger, with label/icon |
| status.info | #245F9E | Information, with label/icon |

These are prototype seeds only. No token is approved for production text, focus or status use until contrast pairs and dark-theme mappings are measured. Soft tints are backgrounds, not text colors. Status colors are not replaced by brand accents.

### 4.2 Color-use budget

- Neutral canvas and surfaces dominate.
- One primary accent per local decision region.
- Secondary accents appear only when their meaning is clear.
- Charts use a tested categorical palette; they do not inherit decorative brand gradients.
- AI/assistant identity has no mandatory purple, glow, orb or gradient.
- Product themes may specialize within the shared semantic roles without changing their meanings.

### 4.3 Typography, geometry and materials

- Typeface direction: Inter/Manrope-like modern sans; final family requires license, Hindi/Arabic script coverage and Android rendering review.
- Numeric data: tabular numerals where supported.
- Spacing: 4-unit base scale; use semantic steps rather than arbitrary local values.
- Radius: 6 / 10 / 14 / 20 / 28; reserve pill geometry for controls that benefit from it.
- Surfaces: tonal contrast first, subtle border second, shadow third; blur/translucency optional.
- Motion: purposeful, short, interruptible; respect reduced motion.
- No nested-card proliferation; use tables/lists for comparison-heavy content.

## 5. Six screen explorations

Each screen is specified across the same four territories before visual lock. The selected prototype uses T1 with T2's information discipline.

### S1 — Discover / Home
**Goal:** orient the user and expose the next useful task.
- Desktop: persistent navigation, workspace greeting/context, priority actions, KPI strip, business overview, attention queue and workspace shortcuts.
- Mobile: compact greeting, one primary action, horizontally scannable KPI summaries, prioritized attention list and bottom navigation.
- States: first-run, populated, no data, stale data, offline, loading and error.
- Avoid: excessive greeting artwork, decorative charts without decisions, more than one dominant primary action.

### S2 — Focus Workspace
**Goal:** complete one task with minimum distraction.
- Desktop: task header, object identity/status, central work area, contextual detail rail where useful.
- Mobile: single-column task flow, sticky contextual action only when safe, progressive disclosure.
- States: normal, validation error, pending, paused, recoverable failure and completed.
- Invariant: entered data and current object survive responsive transitions.

### S3 — Intelligence View
**Goal:** inspect an insight, its evidence and suggested next steps.
- Desktop: insight summary, evidence/provenance, impact, confidence/context caveats and proposed actions.
- Mobile: summary first, expandable evidence, explicit action preview.
- States: suggestion, explanation, stale evidence, low confidence, dismissed and unavailable.
- Invariant: generated insight never appears as authoritative business data or completed action.

### S4 — Interaction Surface
**Goal:** search, command, ask or invoke a tool.
- Desktop: command/search entry with scoped suggestions, recent tasks and permission-aware tool/action preview.
- Mobile: full-screen or bottom-sheet interaction with clear keyboard/focus handling and visible scope.
- States: idle, typing, suggestions, tool proposal, confirmation, running, success, failure and cancellation.
- Invariant: a suggested or prepared action is not submitted without host authorization.

### S5 — Multi-task Workspace
**Goal:** monitor and switch between related work without losing orientation.
- Desktop: resizable/stacked work regions, stable object identities, clear active task and contextual side panel.
- Mobile: one active task at a time with explicit task switcher and preserved per-task state.
- States: one task, multiple tasks, background update, conflict, offline and restored session.
- Invariant: adaptation cannot silently reorder critical navigation or discard task progress.

### S6 — Experience Control
**Goal:** understand and govern how the interface adapts.
- Desktop: stable/assistive/adaptive mode controls, density preference, explanation/history and reset.
- Mobile: simple mode selector, preview before workflow-affecting changes, clear reset/undo.
- States: L0, L1, L2 preview, applied adaptation, rejected adaptation and reset.
- Invariant: stable baseline is always available; user can reduce/disable nonessential adaptation.

## 6. Adaptive-state prototype contract

Use the same representative UniRetail workflow—review low-stock items and prepare a replenishment draft—to compare levels.

| Level | Prototype behaviour | User-visible explanation | Required safeguard |
|---|---|---|---|
| L0 Stable | Fixed dashboard, standard inventory route and stable list | No adaptation claim | Full task remains usable without AI/network |
| L1 Assistive | Highlight low-stock items and suggest filters/next steps | "Suggested because stock is below your threshold" | Dismissible; no layout takeover |
| L2 Adaptive | Offer a preview that groups urgent items and opens a focused replenishment workspace | Explain what moves, what remains and why | User accepts; undo/reset; preserve selected items and draft |
| L3 Composed | Compose a task review from approved typed components | Show layout preview and component provenance | Showcase fixture only; no production authorization or arbitrary executable UI |

L3 is a concept prototype, not an implementation commitment or permission to execute inventory/purchase transactions.

## 7. Signature component studies

| Component | Visual study | Required states |
|---|---|---|
| Navigation | Rail, drawer, bottom bar with stable labels | selected, unselected, focus, disabled |
| KPI / Metric | Strong number, unit, comparison and trend | loading, populated, stale, error, empty |
| Attention item | Severity + concise reason + next step | normal, warning, critical, resolved |
| Data table/list | Scannable rows, stable identity, sort/filter | selected, expanded, empty, loading, error |
| Context panel | Supporting evidence/actions without competing with task | open, collapsed, dismissed |
| Assistant proposal | Distinct suggestion, preview, approval and outcome | draft, awaiting approval, running, success, failure |
| Primary action | Outcome-oriented label and clear hierarchy | enabled, pressed, loading, disabled, destructive |
| Density control | Compact / comfortable / focus / expanded | current, preview, applied, reset |

## 8. Responsive and accessibility exploration

Every screen must be reviewed at:
- narrow phone width and large phone text scale;
- medium/tablet width;
- expanded desktop width;
- light and independently composed dark themes;
- RTL and long localized labels;
- keyboard, touch, screen reader and switch input;
- reduced-motion and high-contrast settings;
- offline, stale and agent-unavailable states.

No screenshot-only accessibility claim. Manual evaluation with assistive-technology users remains required.

## 9. P1 evidence and exit gate

| P1 output | Current evidence | Status |
|---|---|---|
| Four independent visual territories | T1–T4 documented above | Complete as design definition |
| Moodboards | Palette/material/typography moodboard briefs documented for each territory | Complete as written briefs; rendered boards still useful |
| Six screen explorations | S1–S6 desktop/mobile behaviour and states documented | Complete as specification; rendered prototype coverage pending |
| Signature component studies | Eight component study contracts documented | Complete as study briefs; component implementation belongs to P2 |
| Adaptive-state prototypes | L0–L3 same-workflow contract documented | Complete as prototype definition; working prototypes pending |
| Comparative evaluation | Weighted expert hypothesis and trade-offs documented; generated visual board is illustrative only | Provisional; not user-study evidence |
| Selected visual direction | T1 selected for prototype, T2 discipline retained | Selected for prototype, not production-frozen |
| Usability evidence | No representative moderated/unmoderated study recorded | **Open** |
| Accessibility evidence | Contrast, assistive technology and co-design validation not complete | **Open** |
| Technical evidence | P2 Compose implementation and rendering qualification pending | **Open** |

**P1 exit decision: NOT YET PASSED.** The visual design definition is complete enough to enter implementation, but the roadmap's evidence-based exit gate is not met until usability, accessibility and technical validation are recorded. This distinction prevents a paper-complete phase from being misreported as a qualified design.

## 10. Generated visual artefact limitations

The generated four-territory comparison and summary boards are exploratory moodboard images, not authoritative specifications. Any incidental text, labels, sample metrics, scores, token hex values or completion badges rendered inside those images are not canonical. The Markdown specifications and decision register are authoritative. The generated images have not yet been committed as versioned repository assets.

## 11. Immediate P2 handoff

1. Implement semantic tokens from the selected T1 candidate palette, with measured contrast before production use.
2. Build S1 Home and S2 Focus Workspace as responsive Compose prototypes.
3. Implement signature component subset: navigation, metric, attention item, data list, context panel and assistant proposal.
4. Demonstrate L0 and bounded L1 first; add L2 only with preview/reversal.
5. Keep L3 as a static/typed concept until schema, catalog, host authorization and accessibility gates exist.
6. Capture device screenshots and record accessibility/task-test evidence before closing P1.

## 12. Change control

Any change to the selected direction, semantic token meaning, product-theme boundary or adaptation contract requires a dated decision-register entry. Candidate hex values may change during validation without changing semantic token names.
