# UniDesign P3 — Experience Intelligence Execution Plan

**Plan version:** 1.0.0  
**Phase:** P3 — Experience Intelligence  
**Status:** Proposed execution plan; P2 exit review is recorded CLOSED, so P3 is the next phase and may begin at P3.0.
**Baseline branch:** `feature/unidesign-showcase-v0.1`  
**Governing references:** [Master Plan](MASTER_PLAN.md), [Roadmap](ROADMAP.md), [Architecture](ARCHITECTURE.md), [Universal Experience Standard](UNIVERSAL_EXPERIENCE_STANDARD.md), [Visual System Specification](VISUAL_SYSTEM_SPECIFICATION.md), [P2 Execution Plan](P2_EXECUTION_PLAN.md).

---

## 1. Executive objective

P3 defines the **intelligence contract** between a user's task and a governed experience proposal. It turns UniDesign from a reusable visual system into an architecture that can describe:

- what the user is trying to accomplish;
- which context is relevant and permitted;
- what experience the system proposes;
- which registered components and adaptations the proposal may use;
- why the proposal is valid, invalid, or rejected;
- how the proposal can be audited, explained, and safely handed to a later runtime.

P3 generalizes the user-approved P2 Continuity Surface prototype. Its stable task reference must preserve the user's place in work without copying host-owned business state into UniDesign. “Continuity” means task-context preservation across permitted presentation changes, not synchronization.

P3 is **not** the adaptive runtime. It does not autonomously rearrange production applications, execute tools, change business data, authorize actions, or generate executable UI code. P4 owns runtime application of approved proposals.

### P3 success statement

A developer can submit a versioned, typed experience proposal for a declared intent and permitted context; UniDesign can validate it against schemas, component capabilities, policy, accessibility and platform constraints; and the system can produce a deterministic, auditable accept/reject result with actionable findings and a safe L0 fallback.

---

## 2. Entry conditions and dependencies

P3 implementation may begin after P2.9 recorded GO. The P2 exit review is now recorded CLOSED; P3.0 must still reconcile exact current P2 contracts/evidence and report any drift before P3 schemas are frozen.

**Required P2 evidence before P3 implementation:**
- Canonical token/theme contract and versioning.
- Universal Shell contract and responsive behaviour.
- Core component catalogue with typed inputs, semantic events, stable identity, state and accessibility contracts.
- UniDesign Business Space and a synthetic second-domain portability example sufficient to identify shared versus domain-specific capabilities; no consuming product integration.
- Explicit offline/L0 fallback, adaptation explanation/revert patterns and host-authority boundaries.
- Build, test, accessibility and visual evidence recorded honestly; unexecuted tests are not passes.

**P3 may not silently absorb unfinished P2 work.** Any P2 blocker discovered during P3 is logged and routed back to P2 or explicitly accepted as a scoped dependency.

---

## 3. Scope boundaries

### In scope
- Intent and goal-hierarchy schema.
- Permitted context schema with source, provenance, confidence, timestamp/expiry and sensitivity classification.
- User Experience Model (UXM) separating explicit preferences from inferred signals.
- Component adaptation capability declarations and trusted catalogue contract.
- Typed Experience Proposal contract.
- Schema validation, policy validation, accessibility/layout/platform validation interfaces.
- Machine-readable findings, audit records, deterministic rejection and L0 fallback.
- Proposal explanation and provenance contract.
- Deterministic, UniDesign-local fixtures and conformance tests across distinct synthetic domain scenarios.
- Evidence-based decision on whether a UniDesign-specific Experience IR is necessary.

### Explicitly out of scope
- Production UniAER runtime or autonomous application of proposals (P4).
- LLM/model selection, training, fine-tuning or an agent orchestration framework.
- Arbitrary executable UI, scripts, expressions, plugin code or model-supplied callbacks.
- Business data mutation, permissions, payment, sales, inventory, pharmacy or other transactions.
- Authorization decisions delegated to the proposal generator.
- Production user profiling, sensitive-trait inference or unrestricted behavioural tracking.
- Android/Web/Desktop SDK release (P5).
- UniCortex end-to-end flagship rollout (P6).

---

## 4. Non-negotiable invariants

1. **Proposal, not authority:** an experience proposal is untrusted input until all required validators accept it.
2. **No executable payloads:** proposals contain declarative data only; no code, scripts, lambdas, URLs-as-actions or dynamic class names.
3. **Registered components only:** every component type and version must exist in the trusted catalogue.
4. **Capability-bounded adaptation:** a proposal cannot request a change beyond the component's declared adaptation capabilities.
5. **Context minimization:** only task-relevant, permitted context is admitted; every signal has provenance and a purpose.
6. **Explicit beats inferred:** explicit user settings override inferred preferences; inferred signals cannot silently become durable preferences.
7. **Uncertainty is represented:** confidence, freshness and provenance are explicit where applicable; missing or stale context is not fabricated.
8. **Host owns truth:** business state, permission state and transaction state remain outside UniDesign's proposal contract.
9. **Accessibility is a hard constraint:** a proposal that violates required semantics, focus, contrast, scaling or platform constraints is rejected or safely degraded.
10. **Determinism:** identical proposal, catalogue, policy and capability inputs produce the same validation disposition and normalized output.
11. **Explainability:** accepted changes and rejected proposals have machine-readable reason codes and human-readable explanations.
12. **Fallback always exists:** rejection or validator failure returns the caller to a stable, valid L0 experience.
13. **Versioned evolution:** schemas and catalogue contracts are versioned; unknown major versions fail closed.
14. **Confirmation is proposal-bound:** host confirmation refers to a specific proposal version, target and scope; any change, expiry or revocation invalidates it.
15. **Outcome is host-confirmed:** proposal acceptance, user confirmation and request acknowledgement are not transaction success; only an authoritative host outcome may be rendered as complete.
16. **Platform capability is explicit:** adapters report unsupported contract capabilities and fall back safely instead of silently weakening accessibility, state integrity or authorization boundaries.

---

## 5. Target P3 architecture

`Intent + Permitted Context + UXM + Trusted Catalogue + Policy`
→ `Experience Proposal`
→ `Schema Validation`
→ `Catalogue / Capability Validation`
→ `Policy / Privacy Validation`
→ `Accessibility / Layout / Platform Validation`
→ `Normalized Approved Proposal OR Rejection Findings`
→ `Explanation + Audit Record + L0 Fallback Reference`

P3 defines these contracts and the deterministic validation pipeline. P4 will decide when and how an approved proposal is applied at runtime.

### 5.1 Contract ownership

| Contract | Responsibility | Must not own |
|---|---|---|
| Intent | Goal, sub-goals, task stage and success condition | Business authorization |
| Context | Permitted facts relevant to this proposal | Unbounded user history |
| UXM | Explicit preferences and bounded inferred signals | Sensitive user profile |
| Component catalogue | Trusted component identity, version and capabilities | Product business logic |
| Experience proposal | Declarative desired presentation changes | Executable code or transaction commands |
| Validators | Accept/reject/degrade with evidence | Silent mutation of source proposal |
| Audit record | Record inputs' references, validator versions, findings and disposition | Unnecessary raw personal data |
| Host handoff | Proposal reference, exact scope and host result reference | Authorization decision or transaction truth owned by UniDesign |
| Platform adapter | Native mapping, declared capability support and safe fallback | Redefinition of shared semantics without a versioned extension |

---

## 6. Work breakdown structure

### P3.0 — Requirements reconciliation and threat model

**Goal:** convert the P3 roadmap into testable requirements without duplicating P2 or prematurely implementing P4.

**Tasks**
- P3.0.1 Reconcile P3 requirements against Master Plan, Architecture, UDES, P2 catalogue and P2 exit evidence.
- P3.0.2 Define terminology: intent, goal, context signal, explicit preference, inferred signal, proposal, capability, constraint, finding, disposition and fallback.
- P3.0.3 Create a trust-boundary and abuse-case threat model.
- P3.0.4 Define data minimization, retention, redaction and audit policy.
- P3.0.5 Define requirements traceability from principle → schema → validator → test → evidence.
- P3.0.6 Record architecture decisions and unresolved assumptions.

**Deliverables**
- P3 requirements and traceability matrix.
- Threat model and privacy/data-flow review.
- P3 decision register and risk register.

**Exit gate**
- Every P3 invariant has at least one enforceable control and a test strategy.
- No P3 requirement duplicates P4 runtime execution or host authorization.

### P3.1 — Intent and Goal Model v0.1

**Goal:** describe the user's task independently of any particular screen or product.

**Tasks**
- P3.1.1 Define a typed intent envelope: intent ID, domain, task, desired outcome, priority, lifecycle status and schema version.
- P3.1.2 Define goal hierarchy with parent/child relations, ordering, dependencies and completion criteria.
- P3.1.3 Separate user-stated intent from system-classified or inferred intent.
- P3.1.4 Add confidence and provenance for inferred classifications; preserve the original user statement/reference.
- P3.1.5 Define ambiguity, conflict, unsupported-intent and clarification-required states.
- P3.1.6 Define stable identifiers and correlation IDs without embedding personal data.
- P3.1.7 Define a host-issued opaque task reference that can correlate presentation state across layout changes without carrying business payloads or changing host task state.
- P3.1.8 Create synthetic representative intent fixtures for at least two domain shapes. Keep all fixtures in UniDesign; do not access product repositories or services.

**Deliverables**
- Intent Schema v0.1.
- Goal Model specification.
- Valid/invalid/ambiguous fixture set.

**Exit gate**
- Intent and goal structures are product-neutral and screen-independent.
- Inferred intent is distinguishable from user-stated intent.
- Ambiguous or unsupported intent is represented explicitly rather than guessed.

### P3.2 — Permitted Context Schema and User Experience Model

**Goal:** represent only the context needed to shape an experience, with provenance and user control.

**Tasks**
- P3.2.1 Define context classes: task, workflow, viewport/window, device capability, input modality, session continuity, role/capability supplied by host, locale/accessibility settings and explicit preferences.
- P3.2.2 Define a context signal envelope: type, value shape, source, purpose, observed-at, expiry, confidence, sensitivity class and permission basis.
- P3.2.3 Prohibit sensitive-trait inference and indiscriminate behavioural collection.
- P3.2.4 Define UXM sections for explicit preferences, temporary session choices and inferred signals.
- P3.2.5 Define precedence: accessibility/platform constraints → explicit user preferences → host-provided constraints → eligible inferred signals → defaults.
- P3.2.6 Define expiry, correction, deletion and opt-out semantics for inferred signals.
- P3.2.7 Define conflict handling, stale context and missing-context behaviour.
- P3.2.8 Add privacy-preserving fixtures; do not use real customer or patient data.

**Deliverables**
- Context Schema v0.1.
- UXM v0.1 specification.
- Signal provenance and precedence policy.
- Privacy and retention matrix.

**Exit gate**
- Every context signal has a documented purpose, source, freshness and permitted use.
- Explicit preferences remain separate from inferences.
- Stale, missing, conflicting or disallowed context cannot silently influence a proposal.

### P3.3 — Trusted Component Catalogue and Adaptation Capabilities

**Goal:** make component adaptation machine-checkable rather than relying on prose or model compliance.

**Tasks**
- P3.3.1 Define catalogue identity: component type, semantic version, contract version, platform support and lifecycle status.
- P3.3.2 Define capability declarations: allowed properties, allowed variants, allowed state transitions and permitted adaptation dimensions.
- P3.3.3 Define protected properties: primary navigation identity, critical action visibility, user-entered values, workflow/object identity, authorization affordances and accessibility semantics.
- P3.3.4 Treat the Continuity Surface task reference, user-entered draft and current progress as protected presentation state; unsupported preservation must fail safely and expose a recovery path.
- P3.3.5 Define constraints for reorderability, hideability, grouping, density, emphasis and contextual expansion.
- P3.3.6 Define data-slot contracts and provenance requirements for generated/suggested content.
- P3.3.7 Define deprecation, compatibility and unknown-component behaviour.
- P3.3.8 Map the P2 component catalogue to declarations; identify missing contracts as blockers, not implicit permissions.

**Deliverables**
- Trusted Component Catalogue Contract v0.1.
- Adaptation Capability Declaration schema.
- Capability matrix for the P2 shared components.

**Exit gate**
- Every adaptable component has an explicit allow-list and protected-property list.
- Unknown components and undeclared capabilities fail closed.
- Product-specific components cannot claim shared status without conformance evidence.

### P3.4 — Experience Proposal Contract / IR Decision

**Goal:** define a minimal declarative format for proposed experience changes and decide whether a bespoke IR is justified.

**Tasks**
- P3.4.1 Define proposal envelope: proposal ID, schema version, intent reference, context references, catalogue version, policy version, created-at, expiry and rationale references.
- P3.4.2 Define operations as typed data, e.g. prioritize, group, expand, collapse, annotate, select approved density or request a registered component variant.
- P3.4.3 Define operation targets by stable component/record identity; never by arbitrary selector, code path or executable expression.
- P3.4.4 Define before/after constraints, impact class, reversibility and user-approval requirement.
- P3.4.5 Define explicit forbidden operations: change navigation identity, remove critical information, change permissions, invoke tools, submit forms, execute transactions or mutate application state.
- P3.4.6 Compare existing candidate protocols and typed formats against requirements. Reuse an existing protocol if it covers the use case safely.
- P3.4.7 Create a bespoke Experience IR only if a written gap analysis demonstrates a necessary missing semantic or governance capability.
- P3.4.8 If justified, define the smallest viable IR v0.x; do not create a general-purpose programming language.
- P3.4.9 Define an exact-proposal confirmation envelope for consequential host actions: proposal/version, target, scope, expiry/freshness, host validation result and invalidation reason.
- P3.4.10 Define the host outcome handoff: authoritative outcome ID/status, duplicate and idempotency responsibility, and timeout/uncertain-result recovery semantics.

**Deliverables**
- Experience Proposal Schema v0.1.
- Operation and impact taxonomy.
- Protocol/IR decision record with evidence.
- If justified only: Experience IR v0.x and migration/version policy.

**Exit gate**
- Proposal format is declarative, bounded, versioned and deterministic.
- A bespoke IR is not introduced without documented evidence of a gap.
- Forbidden operations are structurally excluded where possible and rejected by validation otherwise.

### P3.5 — Deterministic Validation and Policy Pipeline

**Goal:** establish the trust boundary that decides whether a proposal may be handed to a runtime.

**Tasks**
- P3.5.1 Implement schema/version validation.
- P3.5.2 Validate component identity, contract version and capability allow-lists.
- P3.5.3 Validate target identity, data contracts and context references.
- P3.5.4 Validate privacy purpose, signal permissions, freshness and minimization.
- P3.5.5 Validate accessibility requirements: semantic preservation, focus order, contrast token use, text scaling, motion preferences and non-color cues.
- P3.5.6 Validate layout/platform constraints: available window class, minimum sizes, overflow and platform capability.
- P3.5.7 Validate action boundaries and ensure no proposal can imply host authorization or transaction success.
- P3.5.8 Define normalized dispositions: ACCEPT, ACCEPT_WITH_RESTRICTIONS, REJECT, NEEDS_CLARIFICATION and VALIDATOR_UNAVAILABLE.
- P3.5.9 Define stable machine-readable finding codes, severity, affected target, evidence pointer and remediation hint.
- P3.5.10 Ensure validator failure, timeout or unknown policy version returns no approved proposal and references L0 fallback.
- P3.5.11 Add deterministic property, mutation, fuzz and negative tests.

**Deliverables**
- Validator interfaces and deterministic reference implementation.
- Policy rule catalogue and finding-code registry.
- Validation report schema.
- Negative/adversarial fixture corpus.

**Exit gate**
- Same inputs and validator versions yield the same normalized result.
- Invalid, unknown, stale or unsafe proposals cannot be marked accepted.
- Validator failure produces safe fallback, not partial approval.
- Tests demonstrate no business, permission or transaction mutation path exists.

### P3.6 — Explanation, Audit and Observability Contract

**Goal:** make every meaningful proposal and validation outcome understandable and inspectable.

**Tasks**
- P3.6.1 Define concise user-facing explanation: proposed change, reason, scope, expected effect and reversal path.
- P3.6.2 Define developer/auditor record: proposal reference, schema/catalogue/policy/validator versions, context provenance references, findings and disposition.
- P3.6.3 Separate user explanation from internal diagnostic evidence; do not expose sensitive context unnecessarily.
- P3.6.4 Define audit redaction, retention and correlation policy.
- P3.6.5 Define events for proposed, validated, restricted, rejected, expired, dismissed and reversed; actual application/outcome events belong to P4.
- P3.6.6 Define measurable P3 quality indicators: schema validity, rejection correctness, validator determinism, false acceptance, false rejection and fallback correctness.

**Deliverables**
- Explanation contract.
- Audit record schema and redaction rules.
- P3 validation metrics specification.

**Exit gate**
- Every disposition has a reason code and inspectable evidence.
- Audit records are sufficient for reproducibility without retaining unnecessary raw personal data.
- No event implies a proposal was applied unless a later runtime confirms it.

### P3.7 — Cross-domain Conformance and Reference Harness

**Goal:** prove the intelligence contracts are reusable and not tailored only to one showcase.

**Tasks**
- P3.7.1 Build deterministic test harness with fixture inputs and golden normalized outputs.
- P3.7.2 Cover a retail-shaped synthetic scenario: dashboard prioritization and attention grouping. It is a fixture, not a UniRetail implementation.
- P3.7.3 Cover a second, non-retail synthetic scenario with different data shape and domain-specific attention. It is a fixture, not a UniMed implementation.
- P3.7.4 Cover compact/medium/expanded constraints and accessibility settings.
- P3.7.5 Test unknown component, stale context, conflicting preferences, missing provenance, unsupported operation, invalid version and validator unavailable.
- P3.7.6 Conduct independent security/privacy and architecture review.
- P3.7.7 Publish conformance examples and implementation guide.

**Deliverables**
- Cross-domain golden fixture suite.
- Conformance harness and test report.
- Independent review report.
- P3 adoption and integration guide.

**Exit gate**
- Same contracts validate distinct synthetic domains without embedding domain-specific business rules in the core.
- All adversarial fixtures fail safely.
- Independent reviewers can reproduce the validation disposition from recorded evidence.

### P3.8 — Phase review and P4 handoff

**Goal:** freeze a defensible intelligence contract before building the adaptive runtime.

**Tasks**
- P3.8.1 Reconcile all P3 requirements, code, schemas, tests and evidence.
- P3.8.2 Run compatibility and schema migration review.
- P3.8.3 Publish known limitations, unresolved risks and deferred capabilities.
- P3.8.4 Define P4 runtime input/output contract without implementing runtime application in P3.
- P3.8.5 Conduct independent exit review and record GO / CONDITIONAL GO / NO-GO.

**Deliverables**
- P3 completion report.
- Versioned schema/catalogue/validator release candidate.
- P4 interface handoff specification.
- Independent phase-gate decision.

**Exit gate**
- Proposals are typed, auditable, rejectable and non-executable.
- No arbitrary code or business-state mutation path exists.
- P2 dependencies are evidenced.
- Cross-domain and adversarial tests pass on the exact reviewed commit.
- P4 can consume approved proposals without reinterpreting their authority.

---

## 7. Proposed schema package layout

The layout is a proposal; implementation language and packaging should be chosen after the P2 module/API boundary is verified.

```text
specs/
  intent/
    intent.schema.json
    goal.schema.json
  context/
    context-signal.schema.json
    ux-model.schema.json
  catalogue/
    component.schema.json
    adaptation-capability.schema.json
  proposal/
    experience-proposal.schema.json
    operation.schema.json
  validation/
    validation-report.schema.json
    finding-codes.yaml
  audit/
    audit-record.schema.json
  fixtures/
    valid/
    invalid/
    adversarial/
docs/
  p3/
    threat-model.md
    privacy-and-provenance.md
    protocol-ir-decision.md
    validation-pipeline.md
    conformance-guide.md
    p3-exit-report.md
```

Do not create a new runtime module or force Gradle module extraction solely to host schemas. Keep contracts independently testable and language-neutral; add implementation modules only when dependency boundaries are proven.

---

## 8. Test and evidence strategy

P3 evidence must include:

- Schema positive/negative validation and version compatibility.
- Deterministic golden tests.
- Property-based and mutation tests for forbidden operations.
- Fuzzing of malformed, deeply nested, oversized and unknown payloads.
- Capability escalation tests (requesting undeclared component properties or operations).
- Provenance, expiry, conflict and privacy-purpose tests.
- Accessibility and platform constraint rejection tests.
- Validator failure and L0 fallback tests.
- Audit reproducibility and redaction tests.
- Synthetic cross-domain fixture suite.
- Independent review against the threat model.

**Reporting rule:** authored tests, executed tests and passing tests are separate counts. A schema that validates one happy-path example is not qualified.

---

## 9. Risk register

| Risk | Failure mode | Mitigation |
|---|---|---|
| P2 foundations incomplete | P3 contracts encode unstable components | Gate implementation on P2 exit; maintain explicit dependency list |
| Bespoke IR overengineering | New format duplicates an existing protocol | Mandatory gap analysis and decision record |
| Model trust leakage | Proposal content treated as instruction or authority | Treat all proposals as untrusted data; strict typed parser and validators |
| Context overcollection | UXM becomes a user-surveillance profile | Purpose limitation, minimization, expiry, explicit/inferred separation |
| Capability escalation | Proposal changes protected UI or invokes hidden actions | Allow-list declarations, protected properties and adversarial tests |
| Accessibility regression | Adaptation hides critical semantics or focus | Hard validation constraints and native platform checks |
| False success semantics | Proposal appears to have executed a business action | Separate proposal, authorization, execution and confirmed outcome states |
| Cross-domain leakage | Retail/pharmacy assumptions enter shared contracts | synthetic cross-domain fixtures and independent review |
| Audit privacy exposure | Logs retain raw sensitive values | Reference-based audit, redaction and retention policy |
| Runtime scope creep | P3 begins applying proposals automatically | P4 boundary and explicit phase review |

---

## 10. Definition of Done

P3 is complete only when all are true:

1. Intent, context and UXM schemas are versioned and documented.
2. Explicit and inferred signals are distinct, attributable and governed.
3. Trusted catalogue and adaptation capabilities are machine-readable.
4. Experience proposal format is typed, declarative and versioned.
5. Bespoke IR decision is evidence-backed; no unnecessary IR is created.
6. Validation pipeline covers schema, catalogue, policy, privacy, accessibility and platform constraints.
7. Findings and dispositions are deterministic and machine-readable.
8. Rejection, uncertainty and validator failure safely retain L0.
9. Explanation and audit contracts support inspection and reproduction with data minimization.
10. Distinct synthetic domain fixtures pass the same core conformance harness.
11. Adversarial tests prove no arbitrary code, tool execution, permission grant or transaction mutation path.
12. Independent security/privacy/architecture review is complete.
13. P4 handoff contract is documented without pulling P4 runtime work into P3.

**P3 exit status is not awarded for documentation alone.** The schemas, validators, test evidence and independent review must exist on the exact reviewed commit.

---

## 11. Execution order and release discipline

Recommended sequence: **P3.0 → P3.1/P3.2 → P3.3 → P3.4 → P3.5 → P3.6 → P3.7 → P3.8**.

P3.1 and P3.2 may be designed in parallel after P3.0. P3.3 should use the final P2 component contracts. P3.4 must not freeze a bespoke IR before the protocol gap analysis. P3.5 depends on stable schemas and catalogue capabilities. P3.6 depends on normalized findings/dispositions. P3.7 exercises the complete pipeline. P3.8 freezes the handoff.

- Keep implementation on the approved feature branch.
- Do not merge, release or modify `main` without explicit authorization.
- Do not unpark deferred laptop CI/emulator work unless the user authorizes it.
- Keep P3 contracts independent of any single model provider or agent framework.
- Prefer the smallest implementable contract over a speculative universal abstraction.
