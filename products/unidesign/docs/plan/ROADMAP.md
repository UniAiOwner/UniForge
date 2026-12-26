# UniDesign — Strategic Roadmap and Phase Gates

**Version:** 1.0.0  
**Status:** Governing strategic sequence; no calendar dates or unmeasured performance targets are assumed  
**Last reconciled:** 2026-12-22  
**Authority:** [Master Plan](MASTER_PLAN.md)

This roadmap describes the strategic phases. The detailed P2 work breakdown and operational status live exclusively in [P2_EXECUTION_PLAN.md](P2_EXECUTION_PLAN.md). Older P2.1/P2.2/P2.3 subsection labels in previous roadmap revisions are historical and are not a second execution sequence.

## Phase overview

| Phase | Focus | Key deliverables | Exit gate |
|---|---|---|---|
| P0 | Research and Constitution | Prior-art evidence, ICEA problem definition, terminology, threat/privacy model, governance and feasibility | Claims reviewed; risks/non-goals explicit; constitution and scope decisions recorded |
| P1 | Visual Identity Laboratory | Independent visual territories, moodboards, component studies, reference screens, adaptive-state concepts and comparative evaluation | Selected visual DNA recorded with rationale and accessibility/technical review |
| P2 | Core Design System | Canonical tokens, UDES shell, component contracts/catalogue, Android Compose showcase, UniRetail workflows, L0/L1/L2 demo, accessibility and conformance evidence, UniMed portability | P2.0–P2.9 mandatory gates pass; independent review and formal GO decision |
| P3 | Experience Intelligence | Intent/context/UX model contracts, trusted catalogue capabilities, proposal contract, validation and audit | Typed proposals are deterministic, rejectable and non-executable; cross-domain and adversarial evidence passes |
| P4 | Adaptive Runtime | UniAER lifecycle, stability controller, authorization boundaries, explanation, revert and observability | Adaptation is bounded and measurable; L0 fallback works; no authority leakage |
| P5 | Platform SDKs | Android adapter first; Web and Desktop adapters after stable contracts; conformance tooling | Native semantics and accessibility preserved across supported adapters |
| P6 | UniCortex flagship pilot | One complete workflow, controlled L0–L3 experiments, baseline/outcome measurement and independent review | Demonstrable user benefit without unacceptable loss of control, predictability, privacy or accessibility |
| P7 | Ecosystem expansion | UniRetail, UniMed, UniGuard, UniForge and AiForge adoption; later external preview | Stable governance, compatibility, support and product ownership boundaries |

**Detailed phase/sub-phase map:** [UNIDESIGN_MASTER_EXECUTION_BLUEPRINT.md](UNIDESIGN_MASTER_EXECUTION_BLUEPRINT.md) unifies P0–P7, records P2 as open, and labels proposed future breakdowns separately from existing P2/P3 plans. It does not claim that planned work has passed its gates.

## P0 — Research and Constitution

**Mission:** establish what UniDesign is, what is novel, what should be reused and what must never be delegated.

Workstreams:
- Prior-art and competitive review across design systems, adaptive interfaces, agentic UI, multimodal interaction and accessibility.
- ICEA problem statement, terminology and intended users.
- Human factors and cognitive stability research.
- Threat model, privacy boundaries, consent and authorization model.
- Protocol interoperability review; prefer reuse when safe and sufficient.
- Independent review of novelty and feasibility claims.

**Exit evidence:** research sources, decision rationale, unresolved questions, risk register and approved constitutional direction.

## P1 — Visual Identity Laboratory

**Mission:** select a distinctive visual language based on comparison rather than intuition alone.

Workstreams:
- Compare independent visual territories.
- Explore desktop, mobile and task-focused reference workflows.
- Study component anatomy, data density and adaptive states.
- Assess legibility, contrast, localization, platform feasibility and task hierarchy.
- Record selected visual DNA and reference provenance.

**Accepted direction:** Hybrid / Intelligent / Adaptive density with Warm Editorial visual language. The [Visual Constitution](VISUAL_CONSTITUTION.md) governs principles; exact token values remain subject to token validation.

## P2 — Core Design System

**Mission:** turn UDES into a deterministic, reusable and qualified native foundation.

Operational sequence:
1. P2.0 baseline audit and execution controls.
2. P2.1 canonical Warm Editorial tokens.
3. P2.2 Universal Application Shell.
4. P2.3 core component contracts and catalogue.
5. P2.4 UniRetail dashboard, inventory and mobile POS reference slices.
6. P2.5 bounded L0/L1/L2 adaptation demonstration.
7. P2.6 accessibility, localization and resilience qualification.
8. P2.7 quality, performance and visual conformance.
9. P2.8 UniMed second-domain portability proof.
10. P2.9 documentation, independent review and formal phase exit.

### P2 execution detail

P2's only operational breakdown is [P2_EXECUTION_PLAN.md](P2_EXECUTION_PLAN.md), which defines P2.0–P2.9. Older P2.1–P2.3 summaries have been retired from this roadmap to avoid competing task sequences. This roadmap owns phase-level intent and exit gates; the execution plan owns P2 work items and evidence requirements.

**Current status:** P2 is recorded CLOSED in [P2_EXIT_REVIEW.md](../implementation/P2_EXIT_REVIEW.md); the latest retained RMX3998 instrumentation XML reports 45/45 passing. Use that exit review as the evidence source; do not reuse the earlier 32/45 result.

## P3 — Experience Intelligence

**Mission:** establish trustworthy, model-independent contracts for reasoning proposals before building an adaptive runtime.

Workstreams:
- Intent and goal schema.
- Context signals with purpose, provenance, confidence, freshness and expiry.
- User Experience Model separating explicit preferences from inferred signals.
- Trusted component catalogue and capability declarations.
- Declarative experience proposal contract.
- Protocol gap analysis before deciding whether a bespoke Experience IR is necessary.
- Deterministic schema/policy/accessibility/platform validation.
- Explanation, audit, privacy and cross-domain conformance.

**Gate:** P2 exit is a hard dependency for implementation. The [P3 Execution Plan](P3_EXECUTION_PLAN.md) is a future plan, not authorization to start P3 implementation.

## P4 — Adaptive Runtime (UniAER)

**Mission:** safely apply approved experience changes.

Workstreams:
- Observe → Interpret → Propose → Evaluate → Authorize → Apply → Explain → Evaluate Outcome lifecycle.
- Stability controller and adaptation frequency limits.
- Preview, consent, dismissal and revert controls.
- Deterministic L0 fallback.
- Separation of presentation, host application, authorization and transaction state.
- Outcome measurement and auditability.

**Gate:** validated P3 contracts and explicit runtime threat/safety review.

## P5 — Platform SDKs

**Outputs**
- Android adapter: Kotlin + Jetpack Compose.
- Web adapter: TypeScript 7.x + React.
- Both targets use shared platform-neutral business/experience contracts; platform delivery order remains to be decided after contract and compatibility review.
- Desktop adapter after feasibility review.
- Developer documentation and conformance suite.

Order:
1. Android / Jetpack Compose reference adapter.
2. Web / TypeScript / React after contract stability and a separate feasibility gate.
3. Desktop adapter after target-platform and native-accessibility evaluation.
4. Additional platforms only when supported by demonstrated demand and conformance capacity.

Do not equate cross-platform consistency with pixel-identical screens.

## P6 — UniCortex flagship pilot

**Mission:** validate the complete experience lifecycle in a complex intelligence-rich workspace.

Measure against a stable baseline:
- task completion and time;
- navigation/search effort;
- error and recovery rates;
- adaptation acceptance, rejection and reversal;
- user comprehension and predictability;
- accessibility and performance;
- privacy and authorization incidents.

No numeric success threshold is invented here. Baselines and thresholds must be set before experiments.

## P7 — Ecosystem expansion

**Current control status:** P6.0–P6.6 are CLOSED for the approved synthetic-pilot scope. The later human study is now a P7.6-UX-01/02 external-preview gate, not open P6 work. P7.5 and the P7.7 governance specification are complete. P7 remains open: P7.4 requires a verified product-specific authorization and technical checks; P7.6 additionally requires signed study evidence and support/security readiness. The readiness outline does not grant a preview GO.

**Outputs**
- Evaluate UniRetail, UniMed, UniGuard, UniForge and AiForge as consumers.
- Stage UniDesign's shared quality bar across every Uni app/project through SDK adoption, migration guides and per-product conformance reviews. Preserve each product's domain workflow and authority; do not require identical dashboards.
- External developer preview only after SDK, governance and support maturity.
- Versioning, compatibility and deprecation policy.

Adoption order should follow product readiness and domain proof, not parallel integration pressure. External developer preview requires stable SDKs, versioning, compatibility, documentation, support and independent governance.

## Cross-phase invariants

- Deterministic experience first.
- Assistive adaptation before autonomous adaptation.
- Adaptive composition before constrained generative composition.
- No premature multi-agent or autonomous UI implementation.
- Do not block research on creating a standalone repository; do not create implementation coupling before contracts stabilize.
- Each phase requires evidence, an owner, risks, acceptance criteria and an explicit gate decision.


### Accepted P2 requirement — Universal Experience Standard (UDES)

The user-selected Warm Editorial direction is the default shared shell and visual language for future Uni ecosystem products. See [Universal Experience Standard](UNIVERSAL_EXPERIENCE_STANDARD.md) and the [user reference index](../design/reference-assets/README.md).

P2 must now explicitly deliver:
- One canonical token source reconciled with the existing Compose theme and visual specification.
- A reusable Universal Shell with desktop/large-tablet and compact/mobile compositions.
- Product-configurable navigation and workspace modules without product-specific forks of the shell.
- Shared component contracts, including loading/empty/offline/error and accessibility states.
- A synthetic second-domain validation before declaring the shell reusable across the ecosystem.
- Visual and behavioural conformance gates for every future product.

**Acceptance rule:** same design language and shell grammar; domain-specific information architecture remains configurable. Pixel-identical screens across products or devices are not required and must not be forced where they harm task usability or native platform conventions.

### Continuity Surface prototype direction

P2.5 will test the user-approved Continuity Surface hypothesis using synthetic showcase fixtures inside UniDesign. In this plan, continuity means preserving the user's current task, selection, draft input, scroll position and progress while presentation reflows. It does not mean network synchronization or business-data continuity. Consuming product projects remain outside this UniDesign work and are not accessed or modified for validation.


## P2 execution baseline — detailed plan

The detailed, gated P2 execution plan is now maintained in [P2_EXECUTION_PLAN.md](P2_EXECUTION_PLAN.md). It supersedes the earlier high-level P2 sub-stage list as the operational execution baseline. The plan breaks P2 into P2.0–P2.9: baseline audit, canonical tokens, Universal Shell, component catalogue, UniDesign Business Space showcase, bounded adaptation, accessibility/resilience qualification, quality/performance, synthetic cross-domain portability proof, and independent release/exit review.

**Phase status remains IN PROGRESS / NOT COMPLETE.** Documentation of a plan is not evidence that implementation, tests, accessibility review or phase exit have passed. Track authored and executed tests separately, and do not unpark the hosted emulator/CI work until the user authorizes laptop verification.
