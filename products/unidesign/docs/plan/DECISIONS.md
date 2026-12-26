# UniDesign — Architecture and Product Decision Register

**Version:** 1.0.0  
**Last reconciled:** 2026-12-22

This register records decisions and accepted constraints. A proposal is not an accepted decision. Changes to a decision require a new entry with rationale, alternatives, impact and approval evidence.

## Accepted decisions

### UD-ADR-001 — Independent product identity
- **Status:** Accepted
- **Decision:** UniDesign is an independent experience architecture and design ecosystem, not a UniForge subsystem or a UniCortex-owned framework.
- **Consequence:** consuming products integrate through governed contracts; they do not own the constitution or shared runtime.

### UD-ADR-002 — ICEA north star
- **Status:** Accepted strategic direction
- **Decision:** UniDesign's long-term paradigm is Intent-Centric Experience Architecture (ICEA), extending beyond tokens/components to intent, permitted context, validated experience composition, native rendering and outcome evaluation.
- **Consequence:** implementation is staged; no claim that all ICEA subsystems currently exist.

### UD-ADR-003 — UDES shared experience standard
- **Status:** Accepted direction
- **Decision:** future Uni products share the Warm Editorial design language and shell grammar while retaining configurable domain information architecture and native platform conventions.
- **Consequence:** same design language, not identical screens.

### UD-ADR-004 — Warm Editorial visual direction
- **Status:** User-selected direction; token qualification remains open
- **Decision:** Hybrid / Intelligent / Adaptive density with warm porcelain/ivory, sand, terracotta, peach, sage/evergreen, restrained marigold/coral status roles and deep neutral text. Violet is not the default brand or AI accent.
- **Consequence:** visual values are governed by the Visual Constitution, Visual System Specification and canonical token registry. Do not change values without validation and recorded rationale.

### UD-ADR-005 — Human authority and transaction separation
- **Status:** Accepted invariant
- **Decision:** AI/reasoning may propose experience changes; trusted validation constrains; host products authorize; host services execute and confirm transactions.
- **Consequence:** presentation state cannot imply or mutate business, permission or transaction state.

### UD-ADR-006 — Progressive experience levels
- **Status:** Accepted strategic model
- **Decision:** L0 Stable → L1 Assistive → L2 Adaptive → L3 constrained Generative.
- **Consequence:** L0 must remain complete; L1/L2 precede L3; L3 is limited to approved typed components and never arbitrary generated executable UI.

### UD-ADR-007 — Android-first proof
- **Status:** Accepted for P2
- **Decision:** Kotlin + Jetpack Compose is the initial implementation and qualification target.
- **Consequence:** Web/React and Desktop adapters remain P5, after semantic contract stabilization.

### UD-ADR-008 — UniRetail then UniMed
- **Status:** Accepted validation sequence
- **Decision:** UniRetail is the first reference domain; UniMed is the second-domain portability proof. UniCortex is the proposed later flagship pilot.
- **Consequence:** no parallel multi-product implementation before shared contracts are qualified.

### UD-ADR-009 — Phase-gated execution
- **Status:** Accepted execution rule
- **Decision:** P2 must pass P2.0–P2.9 and formal independent exit before P3 implementation. P2.4 is gated by P2.3 qualification. P4 is gated by P3.
- **Consequence:** future planning/specification may be refined, but downstream implementation cannot bypass gates.

### UD-ADR-010 — Defer emulator execution
- **Status:** Active user constraint, 2026-12-22
- **Decision:** Do not run emulator/device UI qualification until the user explicitly authorizes it.
- **Consequence:** authored tests and CI jobs with skipped emulator steps are not runtime qualification evidence.

### UD-ADR-011 — Reuse before proprietary protocol
- **Status:** Accepted design rule
- **Decision:** assess existing protocols and formats before introducing a bespoke Experience IR or mandatory protocol dependency.
- **Consequence:** P3 must document a concrete gap before creating a new IR. A2UI/AG-UI/MCP remain optional candidates, not mandatory runtime dependencies.

## Open decisions / research questions

| ID | Question | Required evidence | Decision gate |
|---|---|---|---|
| UD-D001 | Strategic ambition | Invent a new paradigm rather than merely copy or combine existing systems | User-confirmed direction |
| UD-D002 | Primary differentiation | Adaptive intelligence | User-confirmed direction |
| UD-D003 | Scope | Internal products and future external developers/platforms | User-confirmed direction |
| UD-D004 | Paradigm | Intent-Centric Experience Architecture (ICEA) | Proposed; novelty not established |
| UD-D005 | Runtime | UniAER — UniDesign Adaptive Experience Runtime | Proposed |
| UD-D006 | AI/UI boundary | Typed declarative contract; no unrestricted AI-generated executable UI | Proposed invariant; overlaps existing work and requires threat-model validation |
| UD-D007 | Visual personality | Intelligent interface feel | User-approved |
| UD-D008 | Surface philosophy | Hybrid visual direction combining warmth, spatial depth, precision and dynamic composition | User-approved direction; exact material tokens remain open |
| UD-D009 | Visual expression | Intelligent, warm, precise and restrained | Formalized interpretation of approved direction; detailed validation pending |
| UD-D010 | Information density | Adaptive | User-approved |
| UD-D011 | Pilot | UniCortex Business Workspace flagship concept | Approved visual concept; pilot implementation still proposed |
| UD-D012 | Initial platform order | Android-first sequencing was the earlier proposal | Superseded as a single-platform target by UD-D028; delivery order remains open |
| UD-D013 | Protocol strategy | Compare and reuse/adapt existing protocols before designing a new one | Research recommendation; pending architecture approval |
| UD-D014 | Differentiation claim | Governed end-to-end experience lifecycle, state-domain separation, stability and evidence-linked conformance | Research hypothesis; not a novelty claim |
| UD-D015 | Candidate protocol stack | A2UI for UI surfaces; AG-UI for agent events when needed; MCP for tools/data; host-owned policy layer | Preliminary candidate; requires implementation spike |
| UD-D016 | Flagship visual reference | User-provided UniDesign Adaptive Business Dashboard image | User-approved reference asset; visual north star, not a pixel-perfect template |
| UD-D017 | Visual Constitution | VISUAL_CONSTITUTION.md v1.0.0 | Formalized baseline; review and conformance specifications pending |
| UD-D018 | Visual System Specification | VISUAL_SYSTEM_SPECIFICATION.md v1.0.0-draft | Candidate tokens and component contracts pending validation |
| UD-D019 | Component Architecture | COMPONENT_ARCHITECTURE.md v1.0.0-draft | Architecture proposal; component-level validation pending |
| UD-D020 | Component Anatomy & State Matrix | COMPONENT_ANATOMY_STATE_MATRIX.md v1.0.0-draft | 20 component contracts drafted; platform/accessibility validation pending |
| UD-D021 | Android Compose mapping | Native Foundation/Material 3 mapping with UniDesign semantic wrappers; no required A2UI dependency | Draft implementation direction; exact versions and API compilation pending |
| UD-D022 | P1 visual territories | Four independent territories documented; Warm Editorial selected as the leading prototype direction with Natural Enterprise restraint | Working prototype decision; comparative user validation pending |
| UD-D023 | AI visual identity | Violet is not mandatory across UniDesign; the user's Business Space references use a restrained violet identity for UniCortex while Warm Editorial remains the shared foundation | User reference direction; exact semantic role and contrast qualification pending |
| UD-D024 | P1 comparative evaluation | Current weighted scores are expert hypotheses, not measured usability findings | Provisional; replace/supplement with representative user-study evidence |
| UD-D025 | Continuity Surface prototype | Test a task-centered surface that preserves the user's current task, selected item, draft input, scroll position and progress while presentation reflows. “Continuity” means preserving user place in the work, not sync/business-data continuity. Prototype uses synthetic data inside UniDesign; original UniRetail remains untouched. | User-approved for a narrow P2 prototype; benefit and novelty unproven |
| UD-D026 | Ecosystem quality bar | Bring UniDesign-level refinement, adaptive intelligence and interaction quality to every Uni app through shared UDES contracts and staged per-product conformance; preserve each product's domain workflows and authority. | User-confirmed long-term target; rollout remains phased |
| UD-D027 | Business Space visual north star | Use the user-approved single-screen Business Space concept as the flagship direction: persistent system/product navigation, global task command, central business overview, contextual UniCortex Ask/Plan/Run surface, active product spaces and visible governed adaptation levels | User-approved visual direction (2026-12-23); six-region logical anatomy and interaction rules are in [BUSINESS_SPACE_EXPERIENCE_BLUEPRINT.md](../design/BUSINESS_SPACE_EXPERIENCE_BLUEPRINT.md); exact visual composition and implementation contracts remain open for validation |
| UD-D028 | UniDesign cross-platform target | UniDesign targets both TypeScript 7.x + React Web and Kotlin + Jetpack Compose Android through separate native adapters over shared UDES experience/design contracts; the user-supplied UniRetail dashboard is a visual-quality reference for the UniDesign Business Space, not the active product | User-locked strategic direction (2026-12-23); toolchain details and delivery order remain subject to UniDesign compatibility review |
| UD-D029 | UniCortex mode labels | Use Ask / Plan / Run in the UniDesign Business Space. Analyse is a capability within Ask or Plan, not a separate authority mode; Run is a host handoff and never means UniDesign itself committed an operation. | Accepted for UniDesign showcase v1 (2026-12-23); host confirmation and outcome remain authoritative |
| UD-D030 | Adaptation level wording | Use L3 “Composed” in user-facing UniDesign surfaces. Composition uses approved, typed, registered components; generative authoring remains a future capability and must not be implied by this label. | Accepted for UniDesign showcase v1 (2026-12-23); L3 runtime remains gated |

## Change-record template

For a new or changed decision record:
- ID and date:
- Status: Proposed / Accepted / Rejected / Superseded
- Context and problem:
- Decision:
- Alternatives considered:
- Evidence and rationale:
- Consequences and risks:
- Affected phases/documents:
- Approval reference:
