# UniDesign — Visual System Specification

**Version:** 1.0.0-draft  
**Status:** Specification baseline; token values are candidate seeds pending contrast, platform and prototype validation.  
**Date:** 2026-12-21  
**Governing document:** [Visual Constitution v1.0](VISUAL_CONSTITUTION.md)

## 1. Scope

This document translates the approved visual direction—**Hybrid / Intelligent / Adaptive density**—into a platform-neutral visual vocabulary that can be implemented by native renderers.

It defines semantic token families, scales, component contracts, responsive behaviour and conformance checks. It does not mandate a specific UI framework, CSS strategy, Android Compose API, font license or wire protocol.

The flagship dashboard image is a visual reference. Its layout and sample business data are not universal component requirements.

## 2. Status and token policy

All values below are **candidate seed values**, not frozen production tokens. The semantic names and relationships are the stable contract; platform adapters may map them to different physical values when required for accessibility, display technology or native conventions.

A token MUST have:
- stable semantic name and documented intent;
- light/dark values or an explicit reason why it is theme-independent;
- contrast and state requirements;
- usage guidance and prohibited use;
- platform mapping and version history.

Product teams SHOULD consume semantic tokens rather than hardcode raw colors, spacing, radii or motion values.

## 3. Color system

### 3.1 Candidate light palette

| Token | Candidate value | Semantic use |
|---|---|---|
| color.canvas | #F8F4F0 | Main warm neutral canvas |
| color.surface | #FFFCFA | Primary content surface |
| color.surface.subtle | #F3ECE7 | Quiet grouping surface |
| color.surface.raised | #FFFFFF | Raised surface where contrast supports elevation |
| color.surface.inverse | #252B3A | Inverse/dark surface |
| color.text.primary | #24232A | Primary text |
| color.text.secondary | #625D66 | Secondary text |
| color.text.muted | #77717A | Muted text; not for essential small text until contrast verified |
| color.text.inverse | #FFFFFF | Text on verified dark surfaces |
| color.border.subtle | #E8DED8 | Subtle boundaries |
| color.border.strong | #B9ADB0 | Strong boundaries |
| color.accent.primary | #D97852 | Terracotta primary action and selected emphasis |
| color.accent.primary.soft | #FCE5DA | Soft peach/terracotta supporting surface |
| color.accent.secondary | #293B3A | Deep evergreen secondary emphasis and strong contrast |
| color.accent.sage | #78947D | Restrained supportive/positive visual role; not a substitute for status semantics |
| color.accent.marigold | #E8C96D | Selective attention/highlight role; not a substitute for warning semantics |
| color.status.success | #237A52 | Success state |
| color.status.warning | #9A5B0B | Warning state |
| color.status.danger | #B42332 | Error/danger state |
| color.status.info | #245F9E | Informational state |

These values are visual starting points only. A token must not be used for text, focus, borders or chart marks until the relevant foreground/background pair has been contrast-tested. Soft tint tokens are generally backgrounds, not text colors.

### 3.2 Theme and semantic constraints

- Dark theme MUST be independently composed for semantic equivalence; do not mechanically invert light values.
- Status colors MUST be accompanied by text, iconography or shape.
- Selected, focused, hovered, pressed, disabled, loading and error states need explicit token mappings.
- Focus indicators MUST remain visible against adjacent surfaces.
- Data visualization palettes MUST be tested for color-vision accessibility and distinguishability in grayscale.
- Brand accents MUST NOT replace semantic status colors.
- Opacity MUST NOT be used to make essential text or controls inaccessible.

### 3.3 Color roles

Use warm porcelain/ivory neutrals for the general environment, terracotta for primary emphasis, peach for restrained supporting warmth, sage/evergreen for supporting structure, and deep neutral for precision and contrast. Do not encode intelligence with a mandatory violet hue, purple glow or AI gradient. Accent intensity is proportional to semantic importance, not decoration.

## 4. Typography system

### 4.1 Typeface strategy

Use a modern, highly legible sans-serif family with broad script coverage and robust platform fallbacks. Inter and Manrope are visual candidates only; final selection requires licensing, script coverage, rendering and platform review.

### 4.2 Candidate type scale

| Token | Candidate size | Typical role |
|---|---:|---|
| type.display | 32 sp/px | Rare hero or workspace greeting |
| type.heading.large | 24 sp/px | Major page heading |
| type.heading.medium | 20 sp/px | Section heading |
| type.heading.small | 18 sp/px | Card/panel heading |
| type.body.large | 16 sp/px | Primary body and controls |
| type.body.medium | 14 sp/px | Dense supporting content |
| type.label | 13 sp/px | Labels and metadata |
| type.caption | 12 sp/px | Secondary metadata only |
| type.numeric.large | 28 sp/px | Primary KPI value |
| type.code | Platform monospace | Code, identifiers and technical values |

Sizes are starting points, not fixed-height layout requirements. Line height, weight, letter spacing and scaling behaviour must be separately specified by semantic role. Essential information MUST NOT rely on caption-sized text alone.

### 4.3 Typography requirements

- Respect OS/user font scaling.
- Avoid clipping and truncation of essential content.
- Use tabular numerals for aligned financial and quantitative comparisons where supported.
- Use sentence case for most labels and actions.
- Preserve language-specific shaping, script fallback and locale formatting.
- Avoid communicating hierarchy through font size alone.

## 5. Spacing and geometry

### 5.1 Base spacing scale

Candidate base unit: **4 dp/pt/CSS px equivalent**, interpreted by each platform density system.

| Token | Candidate value |
|---|---:|
| space.1 | 4 |
| space.2 | 8 |
| space.3 | 12 |
| space.4 | 16 |
| space.5 | 20 |
| space.6 | 24 |
| space.8 | 32 |
| space.10 | 40 |
| space.12 | 48 |
| space.16 | 64 |

Do not force every layout to use every step. Dense data tables and touch-first interfaces may require different local rules while retaining the same semantic spacing vocabulary.

### 5.2 Radius scale

| Token | Candidate value | Intended role |
|---|---:|---|
| radius.xs | 6 | Small controls and compact tags |
| radius.sm | 10 | Inputs and compact components |
| radius.md | 14 | Standard cards and panels |
| radius.lg | 20 | Large workspace surfaces |
| radius.xl | 28 | Distinct hero/assistant surfaces |
| radius.pill | 999 | Fully rounded controls only when appropriate |

Avoid using pill geometry indiscriminately. Shape must communicate grouping and interaction role.

### 5.3 Layout grid

Use content-first responsive grids. Breakpoints are defined by available usable width and component minimums, not by named devices. Navigation may move between rail, drawer and bottom navigation only through explicit responsive rules; adaptive task prioritization must not silently change navigation identity.

## 6. Surface and depth system

Define five surface roles:
1. **Canvas:** application environment.
2. **Base surface:** primary content plane.
3. **Raised surface:** content with meaningful elevation.
4. **Context surface:** temporary or task-related panel.
5. **Overlay surface:** modal, popover or transient command surface.

Depth may use tonal contrast, borders, elevation or translucency. Prefer the least visually expensive method that communicates hierarchy. Blur and translucency are optional enhancements, never prerequisites for comprehension.

Candidate elevation levels: 0 (flat), 1 (subtle separation), 2 (raised card/panel), 3 (overlay). Exact platform shadow metrics are adapter-specific and must be validated against performance and contrast.

## 7. Motion system

Motion tokens describe intent, not mandatory animation. Candidate durations:
- motion.fast: 100–140 ms;
- motion.standard: 160–220 ms;
- motion.emphasis: 240–320 ms.

Use motion for:
- continuity when a panel or item changes location;
- state transitions and feedback;
- progressive disclosure;
- loading only when it improves status comprehension.

Requirements:
- honor reduced-motion settings;
- do not animate essential information into view without an accessible alternative;
- avoid looping ambient animation;
- do not imply a consequential action succeeded before the host confirms it;
- preserve focus and reading position when content changes;
- provide immediate response for direct manipulation.

## 8. Adaptive density contract

Density is a presentation policy with user and accessibility constraints.

### 8.1 Density modes

| Mode | Behaviour | Suitable conditions |
|---|---|---|
| Compact | More rows/metadata, tighter spacing, reduced decoration | User preference, large usable display, scanning-heavy task |
| Comfortable | Balanced spacing and detail | General-purpose default |
| Focus | Only task-relevant details and controls are prominent | User explicitly enters or accepts a focused task |
| Expanded | Additional explanations, metadata and supporting context | Learning, investigation or complex decision-making |

The default is **context-adaptive**, but the runtime must retain a stable preference and a manual override. A mode change must not change business data or transaction state.

### 8.2 Adaptation boundaries

The system MAY adjust grouping, ordering of noncritical content, supporting detail and secondary panel visibility. It MUST preserve:
- primary navigation identity;
- current object and workflow identity;
- critical action visibility;
- status and error visibility;
- accessible focus order;
- user-entered data and task progress;
- an understandable path to the full information set.

A material workflow change requires preview, explanation or explicit user acceptance, depending on risk. Users must be able to reverse or dismiss an adaptation where possible.

## 9. Component language and minimum contracts

Every component specification must include semantic purpose, anatomy, variants, states, accessibility, responsive rules, data contract and prohibited use.

### 9.1 Navigation

- Stable labels and selected state.
- Icon-only navigation requires accessible names and must not be the sole discoverability path for unfamiliar actions.
- Responsive transformations preserve destination identity and logical order.
- Critical navigation cannot disappear as an AI density optimization.

### 9.2 Buttons and actions

Variants: primary, secondary, tertiary, destructive and icon action.

- One visually dominant primary action per local decision region, unless workflow evidence justifies otherwise.
- Labels describe outcomes, not vague intelligence claims.
- Destructive or consequential actions require clear consequence and confirmation according to application policy.
- Loading, disabled and success states must be distinct.
- A suggested action is not a committed action.

### 9.3 Cards and panels

Cards represent meaningful semantic groups, not arbitrary containers. Each needs a clear title/role, content hierarchy and optional action. Avoid nested-card proliferation and use tables/lists when comparison or scanning is primary.

### 9.4 Data visualization

- Always state metric, unit, time range and comparison basis where applicable.
- Provide accessible text summaries or tabular alternatives.
- Use consistent scales and honest axes.
- Do not rely on hue alone to distinguish series or status.
- Highlight only the data point or trend relevant to the current decision.

### 9.5 AI / intelligence surfaces

AI surfaces must visibly distinguish:
- suggestion;
- generated explanation;
- preview or draft;
- tool/action request;
- host-authorized execution;
- confirmed result or failure.

Never make generated content look like authoritative business data without provenance. Show relevant scope and source context where needed. Ask for authorization before consequential operations; visual affordances cannot bypass host permission checks.

### 9.6 Inputs and forms

- Labels remain visible when values are entered.
- Validation appears near the affected field and is announced accessibly.
- Preserve values across layout changes and recoverable errors.
- Distinguish optional, required, invalid, pending and saved states.
- Autofill or AI-prefill does not equal user consent to submit.

### 9.7 Feedback and notifications

Use clear severity, concise description, next step and persistence rules. Do not rely on transient toast messages for critical failures or irreversible outcomes.

## 10. Responsive and platform adaptation

- Android first for validation; web and desktop remain part of the platform-neutral contract.
- Render with native platform controls and accessibility semantics wherever possible.
- Respect pointer, touch, keyboard, screen reader, text scaling and window resizing.
- Component geometry may vary by platform; semantic roles and behaviour should remain consistent.
- Do not force pixel-identical UI across Android, web and desktop.
- Offline, stale-data, low-performance and agent-unavailable conditions must retain a usable stable experience.

## 11. Conformance checklist

A visual system release candidate must pass:

### Tokens
- [ ] Semantic tokens are used instead of arbitrary one-off values.
- [ ] Light and dark semantic mappings exist.
- [ ] Contrast is measured for text, controls, focus and status.
- [ ] Typography and spacing survive localization and user scaling.

### Components
- [ ] All interactive states are specified.
- [ ] Touch targets, focus and semantic labels are validated.
- [ ] Components do not rely on color or motion alone.
- [ ] Data and AI surfaces expose provenance/status appropriately.

### Adaptive behaviour
- [ ] L0 stable baseline remains available.
- [ ] Density and composition changes preserve task identity.
- [ ] Focus and user-entered state survive transitions.
- [ ] Reversal, dismissal and manual override are tested.
- [ ] Presentation state cannot mutate business, authorization or transaction state.

### Platform and resilience
- [ ] Android native rendering and accessibility are tested.
- [ ] Narrow/wide layouts and text scaling are tested.
- [ ] Reduced motion and high-contrast paths are tested.
- [ ] Offline and agent-failure fallback is tested.

No conformance claim is permitted until evidence is attached to the relevant checks. Numerical thresholds must be set from applicable accessibility standards, representative device testing and task baselines; they are intentionally not fabricated here.

## 12. Next deliverables

1. Contrast-verified light/dark semantic palette.
2. Complete type, spacing, radius, elevation and motion token tables.
3. Component anatomy and state matrices.
4. Responsive layout patterns for navigation, workspace and contextual assistant.
5. Compose feasibility mapping and a small native component showcase.
6. Visual regression and accessibility test plan.
7. Flagship dashboard prototype at L0–L3, measured against a stable baseline.

## 13. Change control

Changes to semantic token names, component contracts or adaptive density rules require a versioned decision and migration note. Platform-specific mapping changes may be adapter-level changes if semantic meaning and conformance remain intact.


## 12. Universal Experience Standard alignment

The accepted cross-product direction is documented in [UDES](UNIVERSAL_EXPERIENCE_STANDARD.md). This visual specification remains the semantic token and component foundation; UDES adds the shared application-shell and product-adoption contract.

### 12.1 Canonical visual direction

Warm Editorial is the default visual direction for Uni ecosystem products. It uses warm neutral foundations, terracotta primary emphasis, peach supporting accents, sage/evergreen supporting structure, and explicit semantic status colours. Violet/purple is not a default brand or primary-action colour. Any violet use must be limited, purposeful and documented.

### 12.2 Token reconciliation is required

The candidate palette in this document and the current Android `UniColors` seed values are not yet a single canonical token source. Before P2 token freeze:
- Create one machine-readable semantic token registry.
- Reconcile Canvas/Porcelain, Surface/Sand, Card/Raised, Terracotta/Primary, Peach, Sage, Evergreen, Marigold, Coral/Danger and Neutral roles.
- Define light and dark mappings, foreground/background pairings, focus, disabled, hover, pressed and selected states.
- Calculate contrast for each actual text/control pairing and document exceptions.
- Generate or validate platform mappings from the canonical registry; avoid manually drifting copies.

### 12.3 Universal shell contract

The shell must provide stable product identity, workspace context, global search/command access, global utilities, configurable product navigation, a primary work region and an optional contextual intelligence surface. Compact layouts use native-appropriate navigation and task-first content rather than shrinking desktop columns. Exact anatomy and conformance gates are specified in UDES.

### 12.4 Product adaptation

Products may configure navigation destinations, domain modules, task actions, data visualizations, roles and assistant context. They must not fork canonical tokens, core component semantics, focus behaviour, accessibility rules or responsive shell contracts without an approved versioned extension.
