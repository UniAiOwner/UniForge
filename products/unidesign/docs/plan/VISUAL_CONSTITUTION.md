# UniDesign — Visual Constitution

**Version:** 1.0.0  
**Status:** User-approved visual direction; constitution text is the formalization baseline pending design/architecture review.  
**Date:** 2026-12-21  
**Working identity:** UniDesign — The Adaptive Experience Architecture  
**Visual thesis:** Warm Intelligent Minimalism within an Intelligent Hybrid Experience.

## 1. Purpose and authority

This constitution defines the visual and interaction principles that govern UniDesign-powered experiences. It is a platform-level design contract, not a single-product theme, dashboard template, component implementation or renderer specification.

It establishes what must remain coherent across products while allowing each product to retain its domain identity and native platform conventions.

The user-approved flagship reference is **UniDesign Adaptive Business Dashboard**, reinforced by the UniRetail desktop and mobile dashboard concepts. Its approved direction is:
- Visual direction: **Hybrid**
- Interface feel: **Intelligent**
- Information density: **Adaptive**
- Color direction: **Warm Editorial** — warm porcelain/ivory, terracotta, peach, sage, muted marigold and deep evergreen; exact tokens remain candidates pending validation.

The reference is a north-star artifact, not a pixel-perfect implementation specification. Its sample business values, date, account identity, labels and product metrics are illustrative content, not canonical product data or required UI copy.

## 2. Constitutional design intent

UniDesign should make software feel as though it understands the user's current work without making the user learn an arbitrary interface or surrender control.

The visual system must express:
1. Intelligence without spectacle.
2. Human warmth without informality or loss of precision.
3. Professional clarity without sterile uniformity.
4. Adaptation without instability.
5. Depth without visual noise.
6. Consistency without forcing every product into one layout.
7. Personal relevance without invasive personalization.

**Design promise:** the experience adapts to the work; the user's mental model remains intact.

## 3. Normative language

The terms **MUST**, **MUST NOT**, **SHOULD**, **SHOULD NOT** and **MAY** express requirement strength.

- MUST / MUST NOT: constitutional requirement.
- SHOULD / SHOULD NOT: default requirement; deviations need a documented rationale.
- MAY: permitted option, not a platform-wide mandate.

## 4. Approved visual identity

### 4.1 Hybrid visual language

Hybrid means a deliberate synthesis of:
- Organic warmth: calm, approachable foundational surfaces.
- Spatial depth: restrained layering that clarifies relationships and hierarchy.
- Precision: strong typography, alignment, grids and data legibility.
- Dynamic composition: context-aware emphasis, grouping and density.

These are not four competing themes and must not be applied at equal intensity everywhere. The task, domain, platform and accessibility needs determine their expression.

### 4.2 Intelligent interface personality

The interface SHOULD feel capable, composed, perceptive and trustworthy. Intelligence is expressed through relevance, hierarchy, timing, useful explanations and well-placed assistance—not through constant animation, decorative AI effects or anthropomorphic claims.

AI surfaces MUST remain distinguishable from authoritative application data and controls. Suggestions, explanations, previews and committed outcomes must not be visually conflated.

### 4.3 Adaptive information density

Density is a governed experience variable, not a free-form layout mutation.

The system MAY vary:
- amount of supporting detail shown;
- grouping and prioritization;
- summary versus expanded presentation;
- secondary panel visibility;
- spacing within defined responsive and accessibility bounds.

The system MUST preserve critical actions, object identity, stable navigation, status visibility and a clear route back to the full workspace. Density changes MUST NOT silently remove essential information or make controls harder to discover.

## 5. Visual foundations

### 5.1 Color and semantic roles

The approved visual direction establishes a warm neutral foundation with terracotta/coral warmth, restrained peach surfaces, sage/evergreen support colors and deep neutral precision. **Violet is not a default UniDesign brand or intelligence accent**: it may appear only in a separately justified product theme or user-selected theme, never as the visual shorthand for "AI".

Color tokens MUST be semantic rather than component-specific. Initial token families:
- **Canvas / Surface:** warm neutral foundations and elevated surfaces.
- **Text:** primary, secondary, muted, inverse and disabled.
- **Border / Divider:** subtle, strong and focus boundaries.
- **Accent / Primary:** terracotta/coral family for primary actions and selected emphasis.
- **Accent / Secondary:** restrained peach, sage and evergreen roles where their semantics justify use.
- **Status:** success, warning, danger and informational roles.
- **Data visualization:** categorical and sequential palettes with contrast-safe mappings.

Intelligence MUST be communicated through useful hierarchy, context, timing and explanation—not through a mandatory hue, glow or gradient. The palette MUST support light and dark themes, high-contrast needs and color-vision differences. Status MUST never be communicated by color alone. Accent colors MUST be used sparingly enough that primary actions and meaningful states remain distinguishable.

Exact production hex values, contrast pairs and dark-mode mappings are **not frozen by this constitution**; they belong in the versioned token specification and must pass contrast validation.

### 5.2 Typography

Typography MUST prioritize legibility, hierarchy, localization and data scanning.

The visual reference suggests a modern sans-serif direction (Inter/Manrope-like); these are candidates, not mandatory dependencies or a final font decision. The token specification must define semantic roles for display, heading, body, label, caption, numeric/data, code and interactive text.

Requirements:
- Respect platform text scaling and font fallback.
- Avoid fixed-height text containers that clip enlarged text.
- Use tabular numerals where comparison and alignment benefit.
- Maintain readable line lengths and clear hierarchy.
- Do not use weight, size or color as the only signal of meaning.

### 5.3 Geometry and spacing

Geometry SHOULD be soft and purposeful: rounded surfaces are welcome, but radii must communicate component hierarchy rather than become decoration. Spacing MUST use a documented scale with platform-aware adaptation. Alignment, grouping and consistent hit areas take precedence over ornamental symmetry.

### 5.4 Surfaces, depth and translucency

Use a layered material vocabulary:
- base canvas;
- primary content surface;
- elevated or contextual surface;
- transient overlay;
- focused/selected surface.

Shadows, blur, gradients and translucency MAY reinforce hierarchy, but MUST NOT reduce text contrast, obscure content, create ambiguous stacking or become a prerequisite for understanding the interface. Provide a low-effects path where performance, accessibility or user preference requires it.

### 5.5 Iconography and illustration

Icons MUST be coherent, recognizable and paired with labels when meaning is ambiguous or actions are consequential. Product-specific symbols MAY exist within the shared visual grammar. Decorative illustration MUST NOT compete with operational information.

## 6. Layout and composition

1. Navigation and core object identity SHOULD remain stable across adaptive states.
2. Layouts MUST respond to available space, input modality, text scaling and platform conventions.
3. Responsive breakpoints MUST be based on usable space and content constraints, not device labels alone.
4. A workspace MAY use persistent side navigation, contextual panels, command surfaces or task-focused regions where appropriate.
5. Cards MUST represent meaningful grouping; do not turn every piece of information into a card.
6. Data-dense experiences MUST provide clear scanning, sorting, filtering and comparison patterns.
7. Empty, loading, error, offline, permission-denied and stale-data states are first-class design states.
8. Critical controls MUST remain discoverable and operable when density or layout changes.

## 7. Motion and feedback

Motion exists to communicate continuity, cause and effect, hierarchy or system status.

- Transitions SHOULD be brief, purposeful and interruptible.
- Reduced-motion preferences MUST be respected.
- No essential information may depend on animation.
- Avoid continuous ambient motion and attention-seeking pulses.
- Feedback MUST distinguish pending, successful, failed and unconfirmed operations.
- A visual transition MUST NOT imply that a business transaction has completed when it has only been proposed or staged.

## 8. Adaptive experience contract

The visual constitution applies across the proposed experience levels:

| Level | Visual behaviour | Required safeguard |
|---|---|---|
| L0 — Stable | Familiar baseline, consistent navigation and structure | Always-available stable route |
| L1 — Assistive | Highlight, annotate, recommend and explain | Suggestions remain distinguishable and dismissible |
| L2 — Adaptive | Reorganize bounded content, grouping and density | Preview or user preference for workflow-affecting changes; reversal |
| L3 — Composed | Compose task-specific views from approved typed components | Schema, policy, accessibility and host validation before rendering |

The lifecycle is: **Observe → Interpret → Propose → Evaluate → Authorize → Apply → Explain → Evaluate Outcome**.

Adaptation MUST be bounded, explainable where meaningful, and reversible where possible. A user MUST have a stable/manual baseline and a discoverable way to reduce or disable nonessential adaptation.

## 9. Human agency and state separation

The visual system MUST distinguish four domains:
- **Experience state:** what is visible and how it is arranged.
- **Application state:** business data and workflow state.
- **Authorization state:** what the user or policy permits.
- **Transaction state:** whether an operation has actually committed.

A layout change MUST NOT mutate business data, permissions or transaction state. A recommendation MUST NOT look like an executed action. Preparing or prefilling an operation MUST NOT imply permission to submit, pay, delete, publish or commit.

Users SHOULD be able to inspect why a meaningful adaptation occurred, dismiss it, undo it or return to a stable presentation without losing task progress.

## 10. Accessibility and inclusive operation

Accessibility is a release constraint, not a visual polish phase.

Every UniDesign experience MUST:
- support keyboard and assistive-technology navigation appropriate to its platform;
- expose semantic roles, names, states and relationships;
- preserve logical focus order when content is rearranged;
- provide visible focus and sufficiently large interaction targets;
- support text scaling, contrast requirements and reduced motion;
- avoid color-only, position-only or animation-only communication;
- provide accessible alternatives for charts, complex visuals and gestures;
- maintain usable layouts under localization and longer text;
- include disabled users in research and validation, not rely only on automated checks.

Platform-specific accessibility APIs and native conventions take precedence over pixel-identical rendering.

## 11. Cross-product identity

UniDesign defines a shared experience grammar, not one universal dashboard.

Products MAY vary:
- domain-specific information architecture;
- specialist workflows and terminology;
- component extensions and data visualizations;
- accent emphasis within approved semantic tokens;
- density defaults based on task complexity.

Products MUST preserve shared foundations: semantic tokens, interaction clarity, accessibility, adaptation governance, status communication and user agency.

The flagship Business Workspace is a validation environment. It is not the required home screen for UniRetail, UniMed, UniGuard, UniForge or any external product.

## 12. Conformance and evidence

A product MUST NOT claim UniDesign conformance solely because it uses the palette, typography or component library.

Conformance requires evidence across:
1. Visual token and component rules.
2. Responsive behaviour and platform adaptation.
3. Accessibility semantics and interaction.
4. L0–L3 adaptation safeguards where those levels are implemented.
5. State-domain separation and authorization boundaries.
6. Reversibility, stable fallback and failure states.
7. User comprehension, task outcomes and unwanted adaptation.

The future Visual Conformance Engine SHOULD provide machine-checkable rules where possible, plus human review for qualities that cannot be reliably automated.

No numerical acceptance thresholds are set here. They must be defined from representative task baselines, accessibility requirements and user-study evidence.

## 13. Anti-patterns

UniDesign-powered products MUST avoid:
- glassmorphism, gradients or neumorphism used as decoration without hierarchy value;
- excessive cards, pills, glow, blur or floating panels;
- arbitrary layout changes that disorient users;
- hiding critical navigation or actions to create a cleaner screenshot;
- AI-generated arbitrary executable UI;
- AI suggestions visually impersonating authoritative system status;
- color-only status or chart encoding;
- motion that interrupts focused work;
- forced visual uniformity across platforms and product domains;
- claiming adaptive intelligence without measurable user benefit.

## 14. Relationship to implementation specifications

This constitution is the authority for visual principles. It does not freeze:
- exact token values or font files;
- component APIs or implementation frameworks;
- a wire protocol, Experience IR or runtime architecture;
- A2UI, AG-UI or MCP adoption;
- final autonomy thresholds or model policies.

Those decisions require separate specifications, feasibility evidence and review.

## 15. Approval and change control

This v1.0 baseline records the user's approval of the **visual direction and flagship concept**. The detailed constitution is the formalized specification for review and implementation planning; individual token values and component behaviours remain open until their specifications and conformance tests are approved.

Any constitutional change must record:
- the requirement changed and why;
- affected products, components and adaptation levels;
- accessibility and migration implications;
- evidence and alternatives considered;
- approval and version impact.

## 16. Reference

**Approved reference asset:** *UniDesign Adaptive Business Dashboard* (user-provided image, saved as a reference image). Use it to guide overall atmosphere, composition and visual identity. Do not copy its illustrative data, personal labels or exact layout into unrelated products.

**Related documents**
- [Master vision and plan](MASTER_PLAN.md)
- [Visual laboratory](VISUAL_LAB.md)
- [Human factors research](HUMAN_FACTORS_RESEARCH.md)
- [Decision register](DECISIONS.md)
- [Execution roadmap](ROADMAP.md)
