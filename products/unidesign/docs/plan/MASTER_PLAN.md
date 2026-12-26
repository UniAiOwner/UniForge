# UniDesign — Master Plan

**Document:** UDES-MP-001  
**Version:** 1.0.0  
**Status:** Governing strategic plan; execution remains phase-gated  
**Last reconciled:** 2026-12-22  
**Product identity:** UniDesign — The Adaptive Experience Architecture

## 1. Executive mandate

UniDesign is an independent, human-centred experience architecture. It extends beyond a visual theme or component library: it defines how software expresses intent, organizes relevant context, composes validated experiences, renders them natively and learns from outcomes without taking authority away from people or host applications.

**North star:** software should adapt to the work while the user's mental model, agency, privacy and control remain intact.

**Proposed paradigm:** Intent-Centric Experience Architecture (ICEA).  
**Shared experience contract:** Universal Experience Standard (UDES).  
**Adaptive runtime target:** UniAER — UniDesign Adaptive Experience Runtime.  
**Current implementation proof:** Android / Kotlin / Jetpack Compose.  
**First domain proof:** UniRetail. **Second-domain portability proof:** UniMed.  
**Long-term flagship pilot:** UniCortex, as a consumer of UniDesign rather than its owner.

This plan governs sequencing and scope. It does not claim that future architecture has already been implemented or that any phase is complete merely because its documents exist.

## 2. Product definition and boundaries

UniDesign owns:
- experience principles, semantic design language and canonical tokens;
- shared shell and component contracts;
- declarative experience and adaptation contracts;
- trusted validation rules and runtime interfaces;
- platform rendering adapters and conformance requirements;
- versioning, compatibility, governance and adoption guidance.

A consuming product owns:
- its domain model, business rules and authoritative data;
- navigation destinations and domain information architecture within UDES;
- authentication, permissions and authorization;
- business workflow validation and transaction execution;
- product-specific components and integrations.

### Ecosystem quality target

The user's target is to bring this level of interface refinement, adaptive intelligence and interaction quality to every Uni app and project. This is a shared quality bar, not a requirement to give every product the same dashboard or workflow. UDES should provide reusable tokens, shell grammar, component and adaptation contracts, accessibility rules and conformance checks; each product keeps its own domain information architecture and business authority. Adoption is staged: prove the foundation in UniDesign, validate across UniRetail and UniMed reference domains without touching their original projects, then roll out through supported SDKs and per-product conformance reviews. P7 owns broad ecosystem adoption; this goal does not authorize edits or tests in other product repositories.

## 3. Proposed paradigm: Intent-Centric Experience Architecture (ICEA)

## 3. Core paradigm — ICEA

The intended experience lifecycle is:

`Intent → Permitted Context → Experience Proposal → Validation → Authorization → Native Rendering → Explanation → Outcome Evaluation`

The architecture must distinguish:
1. **Experience state:** what is visible and how it is organized.
2. **Application state:** host-owned business and workflow data.
3. **Authorization state:** what the user/policy permits.
4. **Transaction state:** what the host has actually committed.

No transition in experience state implicitly changes the other three.

### Experience modes

- **Discover:** orient, explore and understand capabilities.
- **Focus:** concentrate on a goal and relevant information.
- **Operate:** complete a task with clear controls.
- **Understand:** inspect evidence, status, explanations and outcomes.

These are compositional modes, not fixed pages or mandatory navigation destinations.

### Adaptation dimensions

- Structural: layout, grouping and arrangement.
- Informational: relevance, detail and prioritization.
- Functional: surfacing registered, host-authorized capabilities.
- Interactional: input and control affordances.
- Visual: density, emphasis and presentation.

### Experience levels

### User-approved P2 prototype direction — Continuity Surface

The working name **Continuity Surface** describes a design hypothesis approved for a narrow P2 showcase prototype. Here, *continuity* means that when the layout changes, the user's current task, selected item, draft input, scroll position and progress remain intact. It does not mean network sync or business-data continuity. Its rule is: **the layout may change; the user should not have to find or rebuild their place in the work.** A stable task reference identifies the current task or record while its presentation can reflow for available space and task phase.

The prototype may present Focus, Workbench and Review compositions. These are responsive arrangements, not separate workflow models or mandatory screen destinations. User-controlled layout pinning is an explicit preference. Any non-trivial adaptation must expose what changes and why, allow the user to accept or dismiss it, and provide reversal where applicable. Low-confidence, stale or disallowed context must not trigger an automatic change.

This is a UniDesign design hypothesis, not a claim of global novelty or measured benefit. P2 validates the interaction with synthetic showcase data. It must not connect to, test, modify or transact against the original UniRetail project. P3 may generalize the stable task reference and proposal contracts only after P2 evidence and exit review.

Adaptation dimensions:
- Structural — arrangement and grouping.
- Informational — relevance, detail and prioritization.
- Functional — approved capabilities surfaced for the task.
- Interactional — input and control patterns.
- Visual — density, emphasis and presentation.

Adaptation levels:
- **L0 Stable:** core navigation and workflows remain consistent.
- **L1 Assistive:** highlight, annotate or recommend.
- **L2 Adaptive:** apply bounded, reversible layout and density changes.
- **L3 Composed:** compose task-specific experiences only from approved, typed components and validated contracts; generative authoring is not implied.

## 4. Constitutional principles

For the P2 Continuity Surface prototype, task identity and user work are the stable anchor; layout, density and contextual detail are the parts that may adapt. The host remains authoritative for task/business state.

## 7. Experience adaptation lifecycle

## 5. Universal Experience Standard (UDES)

UDES is the shared design and interaction contract across Uni products.

**Invariant:** same design language and shell grammar; configurable domain information architecture; native platform behaviour.

UDES governs:
- canonical semantic tokens and theme mappings;
- responsive shell grammar and navigation conventions;
- component anatomy, states, semantics and interaction contracts;
- content hierarchy, density and resilience states;
- accessibility, localization, focus and input behaviour;
- safe distinction between suggestions, previews, pending actions and confirmed outcomes;
- adaptation capability declarations and conformance gates.

UDES does not require identical screens, identical navigation trees or identical product workflows.

### Visual authority

The user-selected direction is **Hybrid / Intelligent / Adaptive density**, with **Warm Editorial** as the canonical visual language: warm porcelain/ivory and sand foundations, terracotta primary, peach support, sage/evergreen support, restrained marigold/coral status roles and deep neutral text. Violet is not a default brand or AI accent.

Authority order:
1. [Visual Constitution](VISUAL_CONSTITUTION.md) — principles and invariants.
2. [Visual System Specification](VISUAL_SYSTEM_SPECIFICATION.md) — semantic visual rules and candidate specifications.
3. [Canonical token registry](../../design/tokens/unidesign.tokens.json) — machine-readable token values and version.
4. Compose theme bridge — implementation mapping, which must be validated against the registry.

Do not change approved direction or token values casually. Record changes and evidence in the decision register.

## 6. Target architecture

The target is a governed pipeline, not a direct model-to-renderer connection:

`Intent + Permitted Context → Reasoning Proposal → Typed Declarative Contract → Schema / Policy / Accessibility / Platform Validation → Approved Render Plan → Native Adapter`

The ten conceptual subsystems are:
1. Experience Constitution and Governance.
2. Intent Intelligence Engine.
3. Context Engine.
4. User Experience Model (explicit preferences and bounded inferred signals kept distinct).
5. Experience Reasoning Engine.
6. Experience Compiler / deterministic validation boundary.
7. Design Runtime (tokens, themes, components, layout and motion).
8. Interaction Runtime (touch, pointer, keyboard, voice and assistive input).
9. Platform Rendering Adapters.
10. Experience Observability and Learning.

Security, privacy, accessibility, policy, data provenance and observability are cross-cutting.

**Trust invariant:** models propose; trusted validators constrain; host applications authorize; host services execute and confirm. Unknown components, unsupported operations, stale context, invalid policy or validator failure must fail closed to L0.

The user's newer Business Space references add a richer workspace direction: persistent system and product navigation, a global task command, a central business overview, a contextual UniCortex Ask/Plan/Run surface, active product spaces and a visible governed-adaptation ladder. This is a shared experience grammar to prototype and validate, not a required identical page for every product. UniCortex violet may be a restrained product/intelligence cue where semantically justified; it does not replace the shared Warm Editorial foundation.

The approved single-screen direction is now expanded into the [Business Space Experience Blueprint](../design/BUSINESS_SPACE_EXPERIENCE_BLUEPRINT.md). It defines the screen's six logical regions, the Ask → Plan → Run → Return interaction thread, truthful L0–L3 cues, responsive translations and evidence gates. It is a design-planning artifact; no implementation or original UniRetail access is implied.

This is a shared shell and design-system mandate, not a mandate for identical product screens. Product navigation, domain information architecture and task workflows remain configurable. Native platform conventions, accessibility and human control take precedence over superficial pixel uniformity.

## 7. Strategic phase roadmap

| Phase | Mission | Exit outcome |
|---|---|---|
| P0 | Research and Constitution | Evidence-backed problem, prior art, principles, threat/privacy model and governance decisions |
| P1 | Visual Identity Laboratory | Evaluated visual territories and selected visual DNA |
| P2 | Core Design System | Qualified UDES foundation, Android showcase, UniRetail references and UniMed portability |
| P3 | Experience Intelligence | Typed, declarative, auditable, rejectable proposals and deterministic validation contracts |
| P4 | Adaptive Runtime | UniAER lifecycle, stability, authorization boundaries, explanation and reversibility |
| P5 | Platform SDKs | Conformant platform adapters, Android first; Web and Desktop after contract stabilization |
| P6 | UniCortex flagship pilot | Measured end-to-end workflow demonstrating user benefit and safe adaptation |
| P7 | Ecosystem expansion | Governed adoption by Uni products and, later, external developers |

Strategic phase order is authoritative. Research may continue ahead of implementation, but downstream implementation cannot bypass dependency gates.

## 8. Current execution baseline — 2026-12-22

The complete phase execution sequence, work packages, dependencies, risk register and evidence-based exit criteria are defined in [P2_EXECUTION_PLAN.md](P2_EXECUTION_PLAN.md). P2 is recorded CLOSED by [P2_EXIT_REVIEW.md](../implementation/P2_EXIT_REVIEW.md); the P0–P7 phase/sub-phase map is maintained in [UNIDESIGN_MASTER_EXECUTION_BLUEPRINT.md](UNIDESIGN_MASTER_EXECUTION_BLUEPRINT.md).
