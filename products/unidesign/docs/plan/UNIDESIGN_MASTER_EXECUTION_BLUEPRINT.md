# UniDesign — Master Execution Blueprint

**Blueprint version:** 1.0.0  
**Scope:** UniDesign P0–P7  
**Current phase status:** `P2`–`P6` are CLOSED in their verified scopes (`P5` Adapter-SDK scope; `P6` bounded synthetic pilot). `P7` governance & readiness specs (`P7.0`–`P7.3`, `P7.5`, `P7.7-SPEC`) are complete; `P7.4` (first-party staged adoption; no host product selected yet) and `P7.6` (external preview; requires `N >= 5` human-study sign-off and operational readiness) remain **BLOCKED**. See [`PLANNING/unidesign_master_dag.json`](../../PLANNING/unidesign_master_dag.json) as the live source of truth.
**Authority:** This document organizes the existing founder-approved UniDesign vision and roadmap into one phase/sub-phase execution map. Existing detailed P2 and P3 plans remain authoritative for their task-level detail. P0/P1 sub-phases are a planning decomposition; P4–P7 sub-phases are proposed here and need their own phase plans before implementation.

## 1. Purpose and planning rules

UniDesign is an Adaptive Experience Architecture based on Intent-Centric Experience Architecture (ICEA). UDES is the shared experience contract direction; UniAER is the planned runtime. The product should bring a refined, intelligent and adaptive experience to Uni ecosystem applications while preserving each host product's domain workflow and authority.

This blueprint is a sequence of evidence-gated work, not a declaration that all phases are approved or implemented. A phase advances only when its exit evidence exists for the exact reviewed source state. Plans, authored tests, successful compilation and visual mockups do not count as runtime evidence by themselves.

### Non-negotiable boundaries

1. **Keep four kinds of state separate:** experience state (UniDesign/UniAER), application state (host), authorization state (host security/policy), and transaction state (host business services).
2. **The host owns business authority.** UniDesign can present proposals and request host decisions; it cannot grant permissions, report an unconfirmed transaction as successful, or mutate host business data.
3. **Stable L0 is always available.** Core experience remains usable without AI, network access or an approved adaptation.
4. **Adaptation is bounded and reversible.** Unknown components, unsupported operations, stale inputs and validator errors fail to a safe L0 experience.
5. **Cross-product means shared contracts and visual grammar, not identical screens.** Product navigation and task flows remain configurable; native platform conventions and accessibility take priority.
6. **UniDesign validation uses synthetic fixtures.** Do not access or modify UniRetail or another consuming project as part of UniDesign work. Product-specific integration requires a separately scoped task.
7. **Do not overbuild the target folder map.** Extract packages only after ownership and contracts are proven.

## 2. At-a-glance phase map

| Phase | Name | Sub-phases | State in this blueprint | Main exit result |
|---|---|---:|---|---|
| P0 | Research and Constitution | 7 proposed | Existing foundation; revalidate evidence | Approved product constitution, evidence-backed boundaries |
| P1 | Visual Identity Laboratory | 7 proposed | Existing visual direction; revalidate evidence | Selected, tested visual DNA and reference set |
| P2 | Core Design System | 10 existing | **CLOSED (`46/46` RMX3998)** | Deterministic, responsive, accessible, portable Android foundation |
| P3 | Experience Intelligence | 9 existing | **CLOSED (`10/10` conformance)** | Typed, auditable, safe experience proposal and validation contracts |
| P4 | UniAER Adaptive Runtime | 9 existing | **CLOSED (`60/60` JVM, `46/46` RMX3998)** | Safe execution, rendering, lifecycle, fallback and rollback of approved proposals |
| P5 | Platform SDKs | 7 existing | **CLOSED (Adapter-SDK Scope)** | Conformant Android and Web adapters over shared contracts; Desktop `NO-GO`; React host deferred |
| P6 | UniCortex Synthetic Pilot | 7 existing | **CLOSED (Bounded Synthetic Pilot)** | Synthetic end-to-end safety/fallback proof (`P6.0`–`P6.6`); live human study shifted to `P7.6` |
| P7 | Ecosystem Expansion | 8 existing | **IN PROGRESS (Governance done; P7.4/P7.6 BLOCKED)** | Governed adoption, versioned contracts, staged consumer adoption (`P7.4` host product unselected) |

P0/P1 are described as established in existing project material, but their completion should be evidenced against this breakdown before claiming a fully audited baseline. P4–P7 entries below are proposed task structures, not already approved implementation commitments.

## 3. P0 — Research and Constitution

**Purpose:** establish the product problem, intended users, architecture principles and boundaries before design or runtime assumptions harden.

| Sub-phase | Work | Deliverable | Exit check |
|---|---|---|---|
| P0.0 Scope and user problem | Identify user groups, core jobs, environments, constraints and non-goals; distinguish UniDesign platform needs from consumer-product needs. | Problem statement and user/job map | Each objective names a user, context and observable problem; excluded scope is explicit. |
| P0.1 Prior art and evidence | Review design systems, adaptive interfaces, agentic UI, multimodal interaction, accessibility and human-control research; mark source quality and uncertainty. | Prior-art and evidence matrix | Claims have traceable support; novelty claims are qualified; research gaps are listed. |
| P0.2 ICEA definition | Define intent-centric experience architecture, intent/context/proposal concepts and intended value over a static component library. | ICEA concept and terminology document | Terms are distinct, useful and testable; no runtime capability is claimed prematurely. |
| P0.3 Constitution and UDES direction | Define visual/interaction principles, stable behavior, user control, accessibility, platform-native behavior and shared contract direction. | Product Constitution v1 and UDES principles | Principles have concrete examples and at least one verification route each. |
| P0.4 Authority, privacy and trust boundaries | Define host versus UniDesign ownership, data minimization, provenance, consent, retention, authorization handoff and prohibited actions. | State-ownership model and initial threat/privacy model | No ambiguous permission or transaction authority; sensitive context use is bounded. |
| P0.5 Architecture and feasibility decisions | Record architecture alternatives, platform assumptions, runtime boundaries, dependencies, risks and unresolved decisions. | Architecture Decision Record set and feasibility register | Each major choice has rationale, alternatives and revisit conditions. |
| P0.6 Constitution review and freeze | Independent review of evidence, scope, risk, and alignment between vision and implementation boundaries. | P0 review and decision | GO/CONDITIONAL GO/NO-GO recorded; unresolved conditions are owned and dated. |

**Dependencies:** none.  
**Phase exit:** the constitution is approved, evidence-backed risks and non-goals are visible, and downstream work has testable principles.

## 4. P1 — Visual Identity Laboratory

**Purpose:** select and document the visual language through comparative exploration rather than intuition alone.

| Sub-phase | Work | Deliverable | Exit check |
|---|---|---|---|
| P1.0 Reference and asset audit | Inventory user-supplied images, provenance, intended use, missing originals and screen/device contexts. Separate authoritative references from inspiration. | Reference index and asset/provenance register | Every reference is classified; absent originals are not represented as available assets. |
| P1.1 Visual territories | Explore distinct territories (including Warm Editorial and viable alternatives) with different hierarchy, color, density, surface and type choices. | Territory boards and design hypotheses | Options are meaningfully different, not palette-only variations. |
| P1.2 Representative screen studies | Apply each territory to consistent representative screens and component states, including a dense work surface and a mobile flow. | Comparable screen studies | Every territory is evaluated against the same tasks and viewport conditions. |
| P1.3 Interaction and state studies | Explore selected, disabled, loading, empty, stale, warning, error, focus, pressed, expanded and reduced-motion states. | State and interaction studies | Visual choices remain understandable across important state transitions. |
| P1.4 Responsive and accessibility exploration | Check contrast, text scaling, RTL, touch/keyboard reachability, focus order and density across compact/medium/expanded windows. | Responsive/accessibility findings | At least one candidate remains viable across the required modes; risks are documented. |
| P1.5 Comparative evaluation | Evaluate distinctiveness, clarity, task fit, accessibility potential, platform flexibility and long-term product fit using stated criteria. | Scored comparison and selection rationale | Chosen direction is supported by evidence; scores do not substitute for usability or accessibility checks. |
| P1.6 Visual DNA proposal and review | Convert the selected direction into candidate semantic tokens, typography, shapes, surfaces, motion and usage principles. | Visual DNA and P1 exit review | Selection and open questions are explicit; token values remain candidates until P2 qualification. |

**Dependencies:** P0.0–P0.5.  
**Phase exit:** one visual direction is selected with a defensible comparison, responsive/accessibility findings and a documented token proposal.

## 5. P2 — Core Design System

**Purpose:** turn the selected identity and UDES direction into a deterministic, reusable and testable Android-first design foundation. P2 is a showcase and design-system phase, not production ERP integration or the full adaptive runtime.

The full work breakdown and P2 definition of done remain in [P2_EXECUTION_PLAN.md](P2_EXECUTION_PLAN.md). This table is the phase index:

| Sub-phase | Work and deliverable | Exit evidence |
|---|---|---|
| P2.0 Baseline and controls | Exact source/test/toolchain baseline, gap map, traceability and execution controls. | Reproducible baseline, test inventory and scoped backlog. |
| P2.1 Canonical tokens | Light/dark semantic colors, type, dimensions, shapes, elevation and motion with Compose parity. | Token validation plus contrast evidence for declared pairs and rendered surfaces. |
| P2.2 Universal Shell | Configurable navigation, responsive content slots, contextual pane and safe window behavior. | Compact/medium/expanded phone/window evidence, navigation and state checks. |
| P2.3 Component contracts | Typed APIs, variants, semantics, states and documentation for the initial component catalogue. | Catalogue-to-code traceability and component-state test evidence. |
| P2.4 Business Space showcase | Synthetic UniDesign workspace that demonstrates the design language and architecture. | Reference-linked captures, truthful synthetic data labeling and visual review. |
| P2.5 Adaptation demo | Deterministic L0/L1/L2 proposal flow, validation, user choice, explanation, continuity and revert. | Reducer/unit plus device interaction evidence for accept/reject/dismiss/stale/revert. |
| P2.6 Accessibility/localization/resilience | Screen-reader semantics, targets, type scale, RTL, reduced motion and loading/empty/offline/stale/error states. | Automated plus explicitly recorded manual checks; no unrun check claimed as pass. |
| P2.7 Quality/conformance | Tests, builds, visual comparison, performance and regression process. | Full test report, visual evidence and performance results under stated conditions. |
| P2.8 Synthetic portability | Same shared shell/components hosting a second, structurally different synthetic domain. | Cross-domain test/capture evidence; no consuming project integration. |
| P2.9 Documentation and exit review | Reconcile requirements, evidence, risks and independent review. | Formal GO/CONDITIONAL GO/NO-GO; P2 closes only on mandatory gates. |

**Current status:** CLOSED per [P2_EXIT_REVIEW.md](../implementation/P2_EXIT_REVIEW.md). The latest retained RMX3998 Android 16 XML reports 45 tests, 0 failures, 0 errors and 0 skipped; the exit review records token, unit/build, portability, adaptation, live touch-bound and compact-render evidence. This is the current P2 record; older 32/45 output is superseded. P3 is unblocked subject to its own entry checks. Do not interpret P2 closure as production UniRetail integration.

## 6. P3 — Experience Intelligence

**Purpose:** define the versioned contracts that turn user intent and permitted context into safe, explainable experience proposals. P3 does not apply proposals in a production runtime.

The detailed P3 plan remains in [P3_EXECUTION_PLAN.md](P3_EXECUTION_PLAN.md). Its nine sub-phases are:

| Sub-phase | Work | Deliverable and exit condition |
|---|---|---|
| P3.0 Requirements and threat model | Reconcile P2/UDES requirements, terms, threat cases, privacy, data flows and traceability. | Requirements matrix and threat model; every invariant has an enforceable control/test path. |
| P3.1 Intent and goal model | Typed, versioned intent; goal hierarchy; stated/inferred separation; ambiguity and opaque task references. | Intent schema and valid/invalid/ambiguous fixtures; inferred intent is never silently treated as user-stated. |
| P3.2 Permitted context and UX model | Context signals with purpose, provenance, freshness, sensitivity and permission basis; explicit preferences separate from inference. | Context/UXM schemas and policy; stale/missing/conflicting context cannot silently affect a proposal. |
| P3.3 Trusted catalogue and capabilities | Component identity/version, capabilities, protected properties, adaptation dimensions and unknown-component handling. | Catalogue and capability schema; undeclared components fail closed. |
| P3.4 Proposal contract / IR decision | Typed declarative operations, stable targets, impact, reversibility and host handoff; compare existing protocols before custom IR. | Proposal schema and evidence-backed protocol decision; no bespoke language without a demonstrated gap. |
| P3.5 Deterministic validation | Schema, capability, target, privacy, accessibility, layout, authority, freshness and fallback validation. | Deterministic validator and findings; unsafe/unknown proposals never receive acceptance. |
| P3.6 Explanation, audit and observability | User-facing rationale plus privacy-minimized audit records and normalized lifecycle events. | Explanation/audit contracts; records support reproducibility without excess personal data. |
| P3.7 Cross-domain harness | Golden fixtures for two distinct synthetic domains; adversarial and platform/accessibility fixtures; independent review. | Reproducible conformance report; unsafe fixtures fail closed. |
| P3.8 Review and P4 handoff | Compatibility review, limitations, risks and precise runtime interface. | Independent phase decision and P4 handoff; P2 dependencies must be evidenced. |

**Dependencies:** P2.9 GO.  
**Phase exit:** typed, auditable, rejectable and non-executable proposal contracts; no path to application, permission or transaction mutation.

## 7. P4 — UniAER Adaptive Runtime

**Status:** proposed sub-phase breakdown. Create a P4 execution plan and approve its interface/architecture before runtime implementation.

**Purpose:** consume P3-approved proposals and render bounded, observable, reversible experiences while keeping host state and authorization authoritative.

| Sub-phase | Work | Deliverable | Exit gate |
|---|---|---|---|
| P4.0 Runtime contract and threat review | Freeze runtime inputs/outputs, trust boundaries, concurrency model, failure classes and state ownership. | Runtime contract and threat model | Every input is versioned and validated; no runtime operation claims host authorization. |
| P4.1 Registry and version resolution | Load trusted components, catalogue versions, capabilities and platform adapters; define unknown/deprecated behavior. | Registry resolver and compatibility policy | Unknown or incompatible entries fail to stable L0 with actionable diagnostics. |
| P4.2 Intent/context binding | Bind proposal references to allowed, fresh context and a stable user task; revalidate expiry and source versions. | Context binding service and freshness checks | Stale, missing or mismatched context cannot be silently reused. |
| P4.3 Plan admission and stability controller | Accept only P3 validator dispositions allowed by runtime policy; suppress oscillation and conflicting adaptations. | Admission controller and deterministic state machine | Same inputs/policy produce stable decisions; repeated/reordered signals do not cause layout thrash. |
| P4.4 Authorization gateway integration | Request host authorization for consequential host actions and preserve the exact proposal/version/scope. | Host handoff interface and confirmation surface | Host remains final authority; altered/expired proposals invalidate confirmation. |
| P4.5 Safe renderer and composition | Map approved operations to registered native components and layouts without arbitrary generated code. | UniAER renderer and platform adapter contract | Only allow-listed operations render; render failures preserve L0 and user data. |
| P4.6 Experience state and rollback | Manage lifecycle, task continuity, user edits, adaptation history, pause/resume, revert and recovery. | State manager, history and rollback implementation | Protected presentation state survives supported transitions; rollback never rewinds host transactions. |
| P4.7 Explanation, telemetry and outcome events | Explain actual changes and capture minimal, privacy-bounded runtime outcomes and failures. | Runtime event and explanation implementation | Events distinguish proposed, approved, rendered, failed, reverted and host-confirmed outcomes. |
| P4.8 Runtime assurance and phase review | Exercise unit/integration/property/fuzz, failure injection, accessibility, performance and security. | P4 evidence dossier and P5 handoff | Independent review verifies safe fallback, bounded authority and reproducible runtime behavior. |

**Dependencies:** P3.8 GO.  
**Non-goals:** no generated executable UI code, no unilateral authorization, no business transaction execution and no microservices requirement.

## 8. P5 — Platform SDKs

**Status:** proposed sub-phase breakdown. The current platform direction is Android (Kotlin/Compose) and Web (TypeScript/React); toolchain versions must be verified at execution time. Desktop is conditional on feasibility evidence.

**Purpose:** deliver native platform adapters with shared experience semantics, contracts and conformance evidence.

| Sub-phase | Work | Deliverable | Exit gate |
|---|---|---|---|
| P5.0 Platform matrix and contract freeze | Map UDES/runtime concepts to platform capabilities, accessibility APIs, windows and input modes. | Platform capability matrix and adapter contract | Unsupported capabilities have explicit fallback; no pixel-identical requirement overrides usability. |
| P5.1 Shared contract distribution | Version schemas, tokens and fixtures; define generation/consumption strategy, compatibility and validation. | Versioned contract packages and migration rules | Web/Android consume the same semantic contract without manually divergent copies. |
| P5.2 Android adapter | Implement native navigation, layout, semantics, motion and runtime integration with Compose conventions. | Android SDK adapter and sample host | Android conformance, accessibility and lifecycle tests pass on supported configurations. |
| P5.3 Web adapter | Implement React/TypeScript mapping for keyboard, pointer, responsive layout, browser accessibility and runtime integration. | Web SDK adapter and sample host | Type checks, browser accessibility, interaction and visual conformance pass. |
| P5.4 Desktop feasibility and adapter decision | Evaluate desktop framework, window behavior, input, distribution, accessibility and maintenance cost. | Desktop ADR; adapter only if justified | Explicit GO/NO-GO with evidence; no desktop scope by assumption. |
| P5.5 Cross-platform conformance | Compare semantic behavior, capability support, state lifecycle, failure paths and accessible outcomes. | Cross-platform conformance suite/report | Same contract semantics across adapters; platform-native presentation allowed and documented. |
| P5.6 Developer docs and SDK release | Publish setup, extension, compatibility, debugging, upgrade and support guidance. | SDK release candidate and developer documentation | Clean sample builds from documented steps; support/version policy is usable. |

**Dependencies:** P4.8 GO; P3 schemas and P2 foundations versioned.  
**Phase exit:** supported adapters preserve semantics and user control, with documented native differences and passing conformance evidence.

## 9. P6 — UniCortex Flagship Pilot

**Status:** **CLOSED (Bounded Synthetic Pilot per `docs/p6/p6-exit-report.md`).** UniCortex is a shared intelligence layer (not UniDesign's owner and not a standalone consumer host app). A pilot must be isolated and explicitly scoped; UniRetail remains out of this plan. Real human-operator evidence (`N >= 5`) is tracked under `P7.6` (`P7.6-UX-01/02`), not as an open P6 blocker.

**Purpose:** test whether governed adaptation improves a real workflow while preserving comprehension, accessibility, predictability and control.

| Sub-phase | Work | Deliverable | Exit gate |
|---|---|---|---|
| P6.0 Pilot charter and workflow selection | Select one bounded workflow, user group, platform, baseline and measurable success criteria. | Pilot charter and baseline protocol | A specific user problem and counterfactual baseline are defined; no broad product rewrite. |
| P6.1 Data/context and permissions | Map required context, data minimization, identity/permission inputs, retention and synthetic fallback. | Pilot data and authorization map | Each signal has purpose/provenance; no unauthorized context is accessed. |
| P6.2 End-to-end integration | Connect one host workflow to UDES proposal, P3 validation, P4 runtime and platform adapter. | Pilot vertical slice | Traceable intent → proposal → validation → host decision → render → outcome, without bypasses. |
| P6.3 L0–L3 experience trials | Compare stable, assistive, bounded adaptive and any eligible composed state; test accept/reject/revert and interruption. | Scenario suite and UX evidence | User can understand and control changes; ineligible states fall back safely. |
| P6.4 Outcome and human-factors evaluation | Measure task completion, search effort, errors, time, comprehension, rejection, reversal and accessibility. | Pilot result report with methods and limitations | Benefit is measured against baseline; no invented thresholds or success claims. |
| P6.5 Safety, privacy and operational review | Review abuse cases, audit evidence, failures, performance, support and rollback readiness. | Independent safety/architecture review | Critical findings closed or pilot stopped; operational rollback is demonstrated. |
| P6.6 Pilot decision and P7 handoff | Decide iterate, expand narrowly, or stop; publish learning and updated risks. | GO/CONDITIONAL GO/NO-GO report | Decision follows evidence, with owner and conditions for every follow-up. |

**Dependencies:** P5.6 GO.  
**Phase exit:** demonstrable user benefit with no unacceptable loss of control, predictability, accessibility, privacy or host authority.

## 10. P7 — Ecosystem Expansion

**Status:** proposed sub-phase breakdown. Ecosystem adoption is staged; it is not permission to edit or migrate consumer projects as part of the UniDesign plan.

**Purpose:** make UDES and UniDesign adoptable across independently owned products without erasing their domain identity.

| Sub-phase | Work | Deliverable | Exit gate |
|---|---|---|---|
| P7.0 Ecosystem readiness and adoption criteria | Define consumer eligibility, support, privacy, ownership, conformance, risk and product-specific decision rights. | Ecosystem adoption policy | A consumer can be declined/deferred; UniDesign does not assume product authority. |
| P7.1 Consumer-domain mapping | Evaluate candidate product needs against shared contracts; classify shared vs domain-specific components and gaps. | Per-consumer fit/conformance reports | No product is forced into an unsuitable shell or workflow; gaps have owners. |
| P7.2 Adoption kits and migration paths | Publish SDK setup, token adoption, component migration, testing and fallback guidance. | Adoption kits and migration playbooks | A sample consumer can adopt incrementally and rollback safely. |
| P7.3 Versioning and compatibility governance | Define schema/component/runtime compatibility, deprecation, security fixes and release support. | Public compatibility and deprecation policy | Breaking change handling and supported-version windows are testable. |
| P7.4 First-party staged adoption | With separate product-specific scope, integrate one candidate consumer at a time and keep business logic owned by that product. | Individually reviewed adoption record | Consumer conformance, product tests and owner acceptance pass; no cross-project blanket migration. |
| P7.5 Extension and theme governance | Define trusted extensions, theme boundaries, accessibility obligations and review process. | Extension/theme policy and reference examples | Extensions cannot bypass safety, accessibility or host authority contracts. |
| P7.6 External preview readiness | Assess SDK maturity, docs, support, security response and compatibility before external developers. | External preview decision pack | Preview is held unless support and governance are operationally ready. |
| P7.7 Long-term governance and health | Track adoption quality, ecosystem drift, deprecations, security, accessibility and user outcomes. | Annual/periodic governance review model | Changes are evidence-driven; contracts remain owned and maintainable. |

**Dependencies:** P6.6 GO for broad expansion. Readiness research can happen earlier, but consumer implementation cannot bypass P5/P6 gates.  
**Phase exit:** stable, governed contracts and demonstrable cross-domain adoption with product ownership and domain workflows preserved.

## 11. Dependency DAG and critical path

```mermaid
flowchart TD
  P00[P0.0 Scope] --> P01[P0.1 Evidence]
  P01 --> P02[P0.2 ICEA]
  P02 --> P03[P0.3 Constitution]
  P03 --> P04[P0.4 Trust boundaries]
  P04 --> P05[P0.5 Architecture]
  P05 --> P06[P0.6 P0 review]
  P06 --> P10[P1.0 References]
  P10 --> P11[P1.1 Territories]
  P11 --> P12[P1.2 Screen studies]
  P12 --> P13[P1.3 Interaction states]
  P13 --> P14[P1.4 Responsive/A11y]
  P14 --> P15[P1.5 Evaluation]
  P15 --> P16[P1.6 Visual DNA]
  P16 --> P20[P2.0 Baseline]
  P20 --> P21[P2.1 Tokens]
  P21 --> P22[P2.2 Shell]
  P22 --> P23[P2.3 Components]
  P23 --> P24[P2.4 Showcase]
  P24 --> P25[P2.5 Adaptation]
  P25 --> P26[P2.6 Accessibility]
  P25 --> P27[P2.7 Quality]
  P26 --> P28[P2.8 Portability]
  P27 --> P28
  P28 --> P29[P2.9 Exit review]
  P29 --> P30[P3.0 Reconcile/threat model]
  P30 --> P31[P3.1 Intent]
  P31 --> P32[P3.2 Context]
  P32 --> P33[P3.3 Catalogue capabilities]
  P33 --> P34[P3.4 Proposal contract]
  P34 --> P35[P3.5 Validator]
  P35 --> P36[P3.6 Audit/explanation]
  P36 --> P37[P3.7 Conformance]
  P37 --> P38[P3.8 P3 review]
  P38 --> P40[P4.0 Runtime contract]
  P40 --> P41[P4.1 Registry]
  P41 --> P42[P4.2 Context binding]
  P42 --> P43[P4.3 Admission/stability]
  P43 --> P44[P4.4 Host authorization handoff]
  P44 --> P45[P4.5 Safe renderer]
  P45 --> P46[P4.6 State/rollback]
  P46 --> P47[P4.7 Outcomes]
  P47 --> P48[P4.8 Runtime review]
  P48 --> P50[P5.0 Platform matrix]
  P50 --> P51[P5.1 Shared contracts]
  P51 --> P52[P5.2 Android SDK]
  P51 --> P53[P5.3 Web SDK]
  P51 --> P54[P5.4 Desktop decision]
  P52 --> P55[P5.5 Conformance]
  P53 --> P55
  P54 --> P55
  P55 --> P56[P5.6 SDK release]
  P56 --> P60[P6.0 Pilot charter]
  P60 --> P61[P6.1 Data/permissions]
  P61 --> P62[P6.2 Vertical slice]
  P62 --> P63[P6.3 L0-L3 trials]
  P63 --> P64[P6.4 Outcome study]
  P64 --> P65[P6.5 Safety review]
  P65 --> P66[P6.6 Pilot decision]
  P66 --> P70[P7.0 Adoption criteria]
  P70 --> P71[P7.1 Domain mapping]
  P71 --> P72[P7.2 Adoption kits]
  P72 --> P73[P7.3 Governance/versioning]
  P73 --> P74[P7.4 Staged adoption]
  P74 --> P75[P7.5 Extensions]
  P75 --> P76[P7.6 External preview gate]
  P76 --> P77[P7.7 Long-term governance]
```

**Parallelizable work:** after P5.1 contract freeze, Android/Web adapter implementation may proceed in parallel if integration ownership and shared contract change control are explicit. P2.6/P2.7 can run in parallel after P2.5 where independent. Other dependencies are serial unless an ADR explicitly changes the DAG.

## 12. Cross-phase quality gates

Every sub-phase record should include: requirement IDs, owner, dependencies, intended changes, test cases, evidence paths, reviewer, unresolved risks and status (`NOT_STARTED`, `IN_PROGRESS`, `BLOCKED`, `PASS`, `WAIVED_WITH_RATIONALE`).

| Gate | Minimum evidence |
|---|---|
| Product/architecture | Traceability, boundary checks, dependency direction, and an ADR for material changes. |
| Functional | Unit, integration, contract and device/browser tests appropriate to the changed behavior. Authored tests and executed results are tracked separately. |
| Visual | Named reference, exact viewport/device metadata, screenshot, region review and documented mismatch. Similarity numbers require a repeatable measurement procedure. |
| Accessibility | Semantics, focus, contrast, targets, text scaling, RTL, reduced motion and manual assistive-technology checks where required. |
| Safety/authority | Negative tests for unauthorized operations, stale/unknown inputs and fallback behavior. Host authorization remains authoritative. |
| Performance/reliability | Defined hardware/data/network conditions, measured results, failure recovery and resource limits. |
| Release | Exact source revision, reproducible build, compatibility notes, open risks, independent review and recorded GO decision. |

Critical privacy, authorization, transaction-boundary or data-loss failures are hard blockers; high visual scores cannot compensate for them. Numeric performance or similarity targets must be set with baseline evidence rather than invented in advance.

## 13. Current execution order and next work

1. Begin P3.0 requirements reconciliation and threat/privacy review against the now-closed P2 evidence.
2. Validate the P3.1/P3.2 intent and context models before committing to a proposal format.
3. Keep P3.4 protocol/IR selection evidence-led; do not build a bespoke IR unless the written gap analysis requires it.
4. Implement P3.5 deterministic validation only after schema, catalogue and policy contracts stabilize.
5. Keep P4–P7 breakdowns proposed until each phase receives its own detailed plan and gate review.
6. Reconcile UniGov statuses and evidence links with the current XML and P2 exit review; avoid inferring completion from matching file paths.

## 14. RAG source map

| Query topic | Canonical source |
|---|---|
| Overall phase map and sub-phase sequencing | This document, `docs/plan/ROADMAP.md`, `docs/plan/MASTER_PLAN_DAG_RAG.md` |
| P0/P1 existing principles and selected visual direction | `docs/plan/MASTER_PLAN.md`, `docs/plan/VISUAL_CONSTITUTION.md`, `docs/plan/VISUAL_LAB.md`, `docs/plan/PRIOR_ART_RESEARCH.md` |
| Current P2 task detail and exact exit gates | `docs/plan/P2_EXECUTION_PLAN.md`, `docs/implementation/P2_EXIT_REVIEW.md` |
| P3 schemas, contracts and validation | `docs/plan/P3_EXECUTION_PLAN.md` |
| UDES and product/platform boundaries | `docs/plan/UNIVERSAL_EXPERIENCE_STANDARD.md`, `docs/plan/ARCHITECTURE.md`, `docs/plan/DECISIONS.md` |
| Components and UI states | `docs/plan/COMPONENT_ARCHITECTURE.md`, `docs/plan/COMPONENT_ANATOMY_STATE_MATRIX.md`, `docs/design/UNIDESIGN_COMPONENT_CONTRACTS.md` |
| Visual target and interaction thread | `docs/design/UNIDESIGN_BUSINESS_SPACE_VISUAL_TARGET.md`, `docs/design/BUSINESS_SPACE_EXPERIENCE_BLUEPRINT.md` |
| Actual code/test state | `docs/implementation/TRACEABILITY_AND_BACKLOG.md`, `app/src/main/`, `app/src/test/`, `app/src/androidTest/` |
| Machine-readable DAG | `PLANNING/unidesign_master_dag.json` |

**Retrieval rule:** retrieve the canonical source, inspect its status/date and cite the evidence file. A target DAG describes intended work, not current completion. Where source documents disagree, use the approved master plan for product intent, the phase execution plan for task detail, and the latest exact-tree evidence for implementation status; record material conflicts instead of silently choosing a status.

