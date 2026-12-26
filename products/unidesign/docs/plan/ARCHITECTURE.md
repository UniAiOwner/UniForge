# UniDesign — Target Architecture and Trust Boundaries

**Version:** 1.0.0  
**Status:** Target architecture hypothesis; staged implementation and independent threat review required  
**Last reconciled:** 2026-12-22  
**Authority:** [Master Plan](MASTER_PLAN.md)

## 1. Architecture intent

UniDesign is an experience architecture, not a model-driven UI generator. It connects user intent, permitted context, declarative proposals, trusted validation, deterministic runtime composition and native platform rendering.

The target architecture is intentionally described ahead of implementation. The current P2 Android showcase implements only a small part of the target. Do not infer that all subsystems exist because they appear here.

## 2. Ten conceptual subsystems

| # | Subsystem | Responsibility | Authority boundary |
|---|---|---|---|
| 1 | Experience Constitution & Governance | Invariants, policy, versioning and change control | Defines allowed behaviour; cannot grant host permissions |
| 2 | Intent Intelligence Engine | Intent, goal hierarchy and task interpretation | Produces interpretation, not business commands |
| 3 | Context Engine | Collect permitted task, viewport, device and workflow context | Read-minimized; no unrestricted host data access |
| 4 | User Experience Model (UXM) | Explicit preferences and bounded inferred signals | Explicit and inferred data remain distinct, attributable and controllable |
| 5 | Experience Reasoning Engine | Proposes prioritization, grouping, detail and composition | Proposal-only; no direct renderer or tool authority |
| 6 | Experience Compiler / Validator | Checks schema, catalogue, policy, accessibility and platform constraints | Trusted decision boundary; fail closed |
| 7 | Design Runtime | Tokens, themes, components, layout, motion and density | Renders approved presentation; no business authority |
| 8 | Interaction Runtime | Touch, pointer, keyboard, voice and assistive interaction | Emits typed UI intents; does not execute host transactions |
| 9 | Platform Rendering Adapters | Native Android, Web and Desktop rendering | Preserve semantics and native accessibility |
| 10 | Experience Observability & Learning | Measures outcomes, reversals, reliability and adaptation quality | Minimize/redact telemetry; cannot silently rewrite policy |

Security, privacy, accessibility, provenance, performance and policy enforcement are cross-cutting.

## 3. Governed proposal-to-render pipeline

`Intent + Permitted Context → Reasoning Proposal → Typed Declarative Contract → Validation → Approved Render Plan → Native Adapter`

The validation pipeline must cover:
1. Schema and version compatibility.
2. Registered component identity and contract version.
3. Data-contract validity, provenance and minimization.
4. Capability allow-lists and protected properties.
5. Host authorization separation and forbidden operations.
6. Accessibility semantics, focus, contrast, text scale and motion.
7. Available viewport, layout bounds and platform capabilities.
8. Performance and resilience constraints.
9. Explanation, reversibility and deterministic fallback.

Unknown, invalid, stale, unsupported or ambiguous proposals are rejected or restricted. Validator failure must not produce partial approval; the host retains L0.

## 4. Trust and state ownership

Four state domains must remain separate:

- **Experience state:** layout, emphasis, grouping, selected presentation mode.
- **Application state:** authoritative domain objects and workflow state.
- **Authorization state:** permissions and policy decisions.
- **Transaction state:** pending, committed, failed or otherwise host-confirmed operation outcomes.

Ownership:
- UniDesign components own local visual mechanics and emit semantic UI intents.
- Screen/state holders own presentation state and local showcase fixtures.
- Host products own domain data, workflow validation and business state.
- Host authorization services decide permissions.
- Host transaction services execute and confirm consequential operations.
- Reasoning systems may only submit experience proposals.

A button click, optimistic animation, proposal acceptance or rendered success badge is not proof of transaction completion.

## 5. UniAER — future adaptive runtime

UniAER is the proposed runtime that coordinates validated experience adaptation. It is a P4 target, not part of the current P2 implementation.

Proposed lifecycle:

`Observe → Interpret → Propose → Evaluate → Authorize → Apply → Explain → Evaluate Outcome`

### Adaptation policy bands

| Change class | Default policy |
|---|---|
| Highlight relevant information | May be applied automatically only under an explicit, host-supplied presentation policy; always dismissible |
| Expand contextual details | May be applied automatically only under an explicit presentation policy; dismissible and reversible |
| Change noncritical density | May be applied under an explicit user preference or host-supplied policy; reversible, and must not interrupt critical input |
| Reorganize a workspace | User preference or policy |
| Replace primary navigation | Explicit user approval |
| Change permissions | Explicit authorization flow |
| Execute financial/business action | Separate transaction authorization |

“Automatic” here means a bounded change to presentation after the host has supplied the applicable policy. It never means that UniDesign grants permission, changes the user's authorization, or performs a business action. The host remains responsible for policy/permission decisions; transaction services remain authoritative for commit results. Where policy, consent or context is missing, stale or uncertain, keep the stable layout and ask the user before changing it.

The P2 **Continuity Surface** is a prototype of this contract, not a runtime authorization mechanism. It uses synthetic data in the UniDesign showcase only; the original UniRetail project is not a test target.

## 6. Stability Controller

A future Stability Controller should reduce or suspend adaptation when:
- context confidence is low, stale or conflicting;
- adaptations occur too frequently or disrupt the task;
- users repeatedly dismiss, reject or reverse changes;
- task outcomes worsen against the stable baseline;
- accessibility, focus, viewport or performance constraints fail;
- the validator, policy service or required context source is unavailable.

L0 remains a stable fallback. Failure must not trap the user in an adaptive state.

## 7. Experience levels and execution staging

- **L0:** deterministic, complete baseline with no model/network dependency.
- **L1:** visible suggestions, annotations and explanations; no silent structural disruption.
- **L2:** bounded layout, grouping and density changes; preserve identity, focus, navigation and state.
- **L3:** future typed catalogue composition only after trusted registry, schemas, validation, host authorization and accessibility conformance. No arbitrary executable code.

P2 demonstrates deterministic fixtures for L0/L1/L2 only. P3 specifies proposal and validation contracts. P4 implements runtime application and stability controls.

## 8. Platform strategy

- **Android:** Kotlin + Jetpack Compose; current P2 validation platform.
- **Web:** TypeScript + React; P5 after semantic contracts stabilize.
- **Desktop:** choose native or cross-platform adapter after feasibility and accessibility review.
- **Spatial/XR:** research only; not a dependency of current phases.

Platform adapters must preserve semantic behaviour, intent and accessibility, not force pixel-identical rendering.

## 9. Implementation discipline

- Keep current P2 implementation in the existing app/module structure until package/API boundaries and dependency graph are proven.
- Extract Gradle modules only when there is a compiling, tested and independently useful boundary.
- Do not introduce a bespoke Experience IR until P3 protocol-gap analysis proves a concrete need.
- A2UI, AG-UI and MCP remain interoperability candidates, not mandatory runtime dependencies.
- Do not add model-provider or agent-framework coupling to core contracts.
- Keep product-specific business logic outside UniDesign.
- Treat all external/model-supplied proposal content as untrusted data.

## 10. Current versus target

**Implemented evidence in P2 branch:** Warm Editorial token/theme foundation, responsive shell implementation, six component families, component catalogue and local showcase fixtures.

**Not yet implemented as production architecture:** intent engine, context engine, UXM, reasoning engine, typed proposal validator, UniAER runtime, stability controller, production observability/learning and Web/Desktop adapters.

**Current gate:** finish and qualify P2. Do not begin P3 implementation or P4 runtime work early.
