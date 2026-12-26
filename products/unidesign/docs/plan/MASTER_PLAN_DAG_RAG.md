# UniDesign Master Plan: DAG and RAG Map

**Purpose:** turn the approved conversational master plan into a dependency map and a source map that UniForge can retrieve with provenance.

**Authority:** the founder-approved “UniDesign — Complete Master Plan & UI Architecture” shared on 2026-12-23 is the product target. Existing plan and implementation documents provide detail and evidence, but do not silently redefine that target. This file reconciles the target with the repository's phase vocabulary.

**Status rule:** this is a target roadmap. A phase or node is not complete because it appears here; implementation status must come from current repository evidence and explicit exit checks.

**Detailed phase plan:** [UniDesign Master Execution Blueprint](UNIDESIGN_MASTER_EXECUTION_BLUEPRINT.md) contains the P0–P7 sub-phase map, per-stage work/deliverables/exits, critical path, quality gates and retrieval guide. P4–P7 task breakdowns are proposals until their phase plans are reviewed. The machine DAG points to that blueprint; it does not promote target nodes to completed status.

## Product model

UniDesign is an Adaptive Experience Architecture based on Intent-Centric Experience Architecture (ICEA). The Universal Experience Standard (UDES) is the shared contract direction; UniDesign Adaptive Experience Runtime (UniAER) is the planned runtime. Design, intelligence, and runtime cooperate through explicit contracts while the host application retains business, authorization, transaction, and persistence authority.

The user-confirmed ecosystem quality target is to bring this level of refinement, adaptive intelligence and interaction quality to every Uni app/project through shared UDES contracts and staged conformance. Products keep their own domain workflows and business authority. Consuming product projects are out of bounds for UniDesign tests and modifications; product names may appear only as synthetic showcase labels.

The four state owners stay separate:

| State | Owner |
| --- | --- |
| Experience | UniDesign / UniAER |
| Application | Host application |
| Authorization | Host security and policy layer |
| Transaction | Host business services |

## Master dependency DAG

```mermaid
flowchart TD
  P0["P0 Research and Constitution"] --> P1["P1 Visual Identity Lab"]
  P1 --> P20["P2.0 Baseline Audit and Controls"]
  P20 --> P21["P2.1 Canonical Tokens"]
  P21 --> P22["P2.2 Universal App Shell"]
  P22 --> P23["P2.3 Component Contracts and Catalogue"]
  P23 --> P24["P2.4 UniDesign Business Space Showcase"]
  P24 --> P25["P2.5 L0/L1/L2 Adaptation Demonstration"]
  P25 --> P26["P2.6 Accessibility, Localization and Resilience"]
  P25 --> P27["P2.7 Quality, Performance and Visual Conformance"]
  P26 --> P28["P2.8 Synthetic Cross-Domain Portability Proof"]
  P27 --> P28
  P28 --> P29["P2.9 Documentation and Independent Review / P2 Exit"]
  P29 --> P3["P3 Experience Intelligence"]
  P3 --> P4["P4 UniAER Adaptive Runtime"]
  P4 --> P5["P5 Platform SDKs"]
  P5 --> P6["P6 UniCortex Flagship Pilot"]
  P6 --> P7["P7 Ecosystem Expansion"]
  P5 --> DNA031["DNA v0.3.1 Tactile & Parity"]
  P7 --> DNA031
```

### Dependency interpretation

- P0/P1 establish principles and visual direction; P2 proves a dependable Android/Compose foundation before runtime ambition expands.
- P2.5 is a product-facing, deterministic L0/L1/L2 demonstration: typed proposal, policy checks, user accept/reject, explanation, bounded application, and reversal. It is not unrestricted AI code generation.
- P2.5 also tests Continuity Surface: when the layout changes, the user's task, selection, draft input, scroll position and progress remain intact. This means task-context preservation, not network synchronization or business-data continuity.
- P3 formalizes reusable intent/context/proposal/validation contracts and adaptation policy. That resolves the apparent P2.5/P3 overlap: P2.5 proves the interaction end-to-end with narrow deterministic fixtures; P3 generalizes and versions the contracts.
- The Authorization Gateway is an interface to host authorization. UniDesign may validate and request approval; it cannot grant host permission or execute business transactions.
- UniDesign showcase workflows use synthetic fixtures. No consuming product project, its tests, files, services, data or devices are used for validation.
- P4 owns runtime lifecycle, safe composition/rendering, versioning and rollback. Outcome evaluation can be represented as a contract earlier, but runtime evaluation/feedback belongs here and in the P6 pilot.
- P5 depends on stabilized runtime contracts. P6 depends on P5 and validates the system in UniCortex; P7 follows a successful pilot and conformance/release gates.
- Each P2 subphase needs measurable acceptance evidence. Device-level checks that cannot be run must remain explicitly open at P2.9.

## Phase deliverables and gates

**Live P2 evidence snapshot (2026-12-23):** P2 is recorded CLOSED in [P2 Exit Review](../implementation/P2_EXIT_REVIEW.md). The latest retained RMX3998 Android 16 instrumentation XML reports 45 tests, 0 failures, 0 errors and 0 skipped. The previous 32/45 run is superseded. The machine-readable target DAG snapshot is `PLANNING/unidesign_master_dag.json`; its status fields describe evidence recorded in the exit review, not automatic completion. The exit review records UniGov's P2.0–P2.9 completion state; refresh the live graph from that evidence if its database has drifted.

| Node | Required result / exit evidence |
| --- | --- |
| P0 | Constitution, ICEA/UDES direction, state ownership, privacy and human-control rules, architecture and roadmap approved. |
| P1 | Warm Editorial identity documented; tokens and visual choices tested for contrast/usability; open research limits recorded. |
| P2.0 | Exact-head baseline, CI/test inventory, dependency and gap map, traceability established. |
| P2.1 | Canonical light/dark semantic tokens, typography, dimensions, shapes, motion; contrast and token checks pass. |
| P2.2 | Responsive shell with phone/tablet/window classes, native navigation behavior and optional contextual surface. |
| P2.3 | Component APIs/contracts, variants, states, semantics, constraints and catalogue; no business logic in shared components. |
| P2.4 | UniDesign Business Space showcase with synthetic host-neutral content; the UniRetail image is a visual/composition benchmark only, not an implementation target. |
| P2.5 | L0 stable fallback plus L1 suggestions and L2 bounded adaptation; typed proposals, validation, explanation, user decision, task continuity and undo. |
| P2.6 | TalkBack, touch targets, localization/RTL, reduced motion, offline/loading/empty/stale/error states qualified. |
| P2.7 | Automated checks, architecture/conformance, visual verification and performance evidence. |
| P2.8 | Same shared foundations demonstrated with synthetic cross-domain fixtures; no consuming product integration. |
| P2.9 | Traceability, independent review, open risks and formal P2 exit decision. |
| P3 | Versioned intent/context/capability/proposal/validation/audit contracts; policy, ranking, explanation, rejection/feedback and deterministic fallback. |
| P4 | Typed experience graph, registry, validation, host authorization integration, safe renderer, lifecycle/state/versioning/rollback and outcome evaluation. |
| P5 | Android/Kotlin/Compose and Web/TypeScript/React adapters over shared contracts; sequencing remains open pending compatibility review, then Desktop when justified. |
| P6 | UniCortex pilot for context-aware workspace, density/navigation adaptation and user-controlled proposals. |
| P7 | Public/versioned contracts, SDKs, themes/extensions, templates, interoperability and staged conformance rollout across Uni apps/projects. |

## Target logical architecture

```text
Products and third-party apps
  -> UDES contracts (components, navigation, layouts, semantics, states, capabilities)
  -> UniAER runtime (intent -> permitted context -> proposal -> policy validation
     -> host authorization -> native render -> explanation -> outcome)
  -> Design foundation (tokens, typography, semantic color, dimensions, shape,
     elevation, motion, iconography, accessibility)
  -> Native/Web adapters (Android/Compose; Web/React; Desktop after feasibility)
  -> Host services (business data, identity, authorization, transactions, storage)
```

The showcase navigation should demonstrate the architecture: Overview, Design Foundations, Components, Application Shell, Experience Lab, Business Space, Accessibility Lab, and Governance & Quality. Synthetic product-domain examples may appear inside Business Space to demonstrate configurability. This is target information architecture; actual routes may be a smaller initial implementation.

## Target code organization (logical, extracted incrementally)

```text
app/showcase/{Overview,DesignFoundations,ComponentCatalogue,ExperienceLab,
              BusinessSpace,AccessibilityLab}
core/{tokens,theme,typography,dimensions,semantics,motion}
components/{actions,navigation,containers,data,feedback,inputs,intelligence}
shell/{application,navigation,workspace,adaptive-layout}
contracts/{UDES,component-contracts,experience-schema,adaptation-contracts}
intelligence/{intent,context,proposal,evaluation}
runtime/{planner,validator,authorization,renderer,state,rollback}
platform/android
quality/{accessibility,visual-conformance,performance,test-support}
docs/{architecture,design,implementation,governance,decisions}
```

This is not an instruction to create all modules now. First stabilize the current app; extract modules only when boundaries and contracts are proven.

## Component catalogue direction

Organize by responsibility: actions, navigation, containers, data display, feedback, input, intelligence, layout, accessibility. The current six foundations named in the master plan are `UniActionButton` / `UniIconActionButton`, `UniStatusBadge`, `UniPanel`, `UniMetricCard`, `UniAttentionItem`, and `UniDataRow`; they are the initial catalogue, not completion of the full system.

## RAG source map and retrieval guide

UniForge UF-RAG-01 indexes repository evidence and returns source paths/status. Treat the following documents as the curated planning corpus; query results must be checked against the cited source and its status.

| Retrieval topic | Canonical source(s) |
| --- | --- |
| Product vision, phases, state ownership, boundaries | `docs/plan/MASTER_PLAN.md`, this file |
| UniDesign Business Space visual target, dual-platform adapters and open reconstruction limits | `docs/design/UNIDESIGN_BUSINESS_SPACE_VISUAL_TARGET.md`, `docs/plan/DECISIONS.md` |
| Approved flagship workspace anatomy, user-job hypotheses and interaction thread | `docs/design/BUSINESS_SPACE_EXPERIENCE_BLUEPRINT.md`, `docs/plan/DECISIONS.md` |
| UDES contracts and product shell patterns | `docs/plan/UNIVERSAL_EXPERIENCE_STANDARD.md`, `docs/plan/ARCHITECTURE.md` |
| Component families and invariants | `docs/plan/COMPONENT_ARCHITECTURE.md`, `docs/plan/COMPONENT_ANATOMY_STATE_MATRIX.md`, `docs/design/UNIDESIGN_COMPONENT_CONTRACTS.md` |
| Phase dependencies and P2 exit | `docs/plan/ROADMAP.md`, `docs/plan/P2_EXECUTION_PLAN.md`, `docs/implementation/P2_BASELINE_AUDIT_AND_PROGRESS.md` |
| P3 schemas and scope boundary | `docs/plan/P3_EXECUTION_PLAN.md` |
| Visual identity and token decisions | `docs/plan/VISUAL_CONSTITUTION.md`, `docs/plan/VISUAL_LAB.md`, `docs/plan/VISUAL_SYSTEM_SPECIFICATION.md`, `docs/design/UNIDESIGN_TOKEN_SYSTEM.md` |
| Decisions, portability and authority | `docs/plan/DECISIONS.md`, `docs/plan/UNIVERSAL_EXPERIENCE_STANDARD.md` |
| Protocol uncertainty / renderer compatibility | `docs/plan/PROTOCOL_INTEROPERABILITY_REVIEW.md`, `docs/plan/A2UI_ANDROID_FEASIBILITY.md` |
| Research limitations and human factors | `docs/plan/PRIOR_ART_RESEARCH.md`, `docs/plan/HUMAN_FACTORS_RESEARCH.md` |
| Code structure and actual implementation | `docs/implementation/TRACEABILITY_AND_BACKLOG.md`, source under `app/src/main/java/com/unidesign/showcase/` |
| DNA v0.3.1 missing-items plan (Instagram audit + Web SDK parity) | `docs/plan/DNA_V031_EXECUTION_PLAN.md`, `PLANNING/antigravity_plan/DNA_V031_EXECUTION_PLAN.md` |
| 100-post Instagram UI/UX pattern library | `docs/design/instagram-ui-pattern-library.md` |

### Business Space evidence links

- **Shell anatomy and product adapters:** blueprint §§3, 8 ↔ UDES §§4–5 and P2.2/P2.8.
- **Ask → Plan → Run → Return and host confirmation:** blueprint §4 ↔ Architecture §4 and P3.4–P3.6.
- **L0–L3 presentation behavior and user control:** blueprint §5 ↔ Master Plan §6, P2.5 and P3.3/P3.5.
- **Responsive continuity and state ownership:** blueprint §6 ↔ Architecture §3, P2.2/P2.5 and P3.1/P3.3.
- **State, accessibility and failure coverage:** blueprint §7 ↔ UDES §8, P2.6/P2.7 and implementation traceability.
- **Ecosystem quality and staged adoption:** blueprint §8 ↔ UDES §5, ROADMAP P7 and decision UD-D026.

The blueprint adds design requirements and evidence links; it does not advance implementation statuses or P2 phase completion.

Useful retrieval questions:

1. “What must pass before P2 can exit, and which checks are still unverified?”
2. “Which adaptation responsibilities belong in P2.5 versus P3 and P4?”
3. “Who owns authorization and transaction state in UniDesign?”
4. “What are the intended showcase destinations and target logical modules?”
5. “Which token decisions are canonical, and which are still candidates?”
6. “What is the A2UI spec/Android renderer compatibility gap?”
7. “What evidence proves UDES portability across synthetic domain scenarios?”

## Conflicts and caveats to keep visible

- Token values in the conversational plan and repository specification are not yet a single frozen source of truth. Reconcile values, semantic roles, and contrast before claiming tokens are canonical.
- P2.5 is the narrow deterministic proof; P3 is the generalized contract/intelligence layer. Do not implement duplicate proposal engines in both phases.
- P2 implementation and P2 exit status are separate. Compiling source or authored-but-unrun tests do not satisfy device/accessibility/performance gates.
- A protocol document version and a renderer-supported version may differ; record it as an interoperability gap, not as a contradiction in the plan.
- The Warm Editorial palette is a direction; exact hex values require approved token registry and contrast evidence.

