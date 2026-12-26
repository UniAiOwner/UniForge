# UniDesign P7 — Ecosystem Expansion Execution Plan

**Plan version:** 1.0.0  
**Phase:** P7 — Ecosystem Expansion  
**Status:** P7 execution in progress. P6 is CLOSED for its approved bounded synthetic-pilot scope; live operator research is a P7.6 external-preview gate.  
**Governing references:** [Master Execution Blueprint](UNIDESIGN_MASTER_EXECUTION_BLUEPRINT.md), [Master DAG](../../PLANNING/unidesign_master_dag.json), [P6 Exit Report](../p6/p6-exit-report.md), [P5 Exit Report](../p5/p5-exit-report.md), [P4 Exit Report](../p4/p4-exit-report.md).

---

## 1. Executive Objective & Goals

P7 (**Ecosystem Expansion**) makes UDES, UniDesign's P2 visual tokens/components, P3 validation contracts, P4 UniAER runtime, and P5 Platform SDKs **safely adoptable across independently owned Uni ecosystem products** without erasing any product's domain identity, business rules, or host authority.

### Goals
1. **Governed Adoption Readiness (`P7.0`):** Establish objective consumer eligibility, privacy/context minimization, conformance, support, and decision-right criteria where any candidate product can be accepted, deferred, or declined on evidence.
2. **Domain-Respectful Fit Mapping (`P7.1`):** Map candidate product workflows against shared UDES/UniDesign contracts, separating shared primitives from domain-owned components and recording explicit gap owners.
3. **Incremental Adoption & Compatibility (`P7.2`, `P7.3`):** Provide self-contained adoption kits, migration playbooks, and testable schema/runtime compatibility and deprecation policies with safe `L0` rollback.
4. **Staged First-Party Integration (`P7.4`):** Validate one candidate consumer at a time under separate product-specific scope while keeping all business logic, permissions, and transactions owned by the host product.
5. **Bounded Extensions & External Governance (`P7.5`–`P7.7`):** Define non-bypassable extension/theme safety boundaries, hold external preview until support/human-study gates close, and establish periodic ecosystem health reviews.

### Explicit Non-Goals
- **No blanket cross-repo migration:** P7 planning in `UniDesign` does not authorize editing `UniRetail`, `UniMed`, or any other consumer repository.
- **No product authority takeover:** UniDesign never owns host business rules, pricing/ledger math, inventory state, user permissions, or transaction commits.
- **No premature external preview:** External developer release (`P7.6`) is blocked until the P7.6 live human-operator UX study (`N >= 5`) and operational support readiness are closed.
- **No speculative Desktop expansion:** Desktop (`Compose Desktop` / `Rust WGPU`) remains deferred (`NO-GO` per `docs/p5/desktop-feasibility-decision.md`) unless re-justified with concrete product demand.

---

## 2. Global P7 Rules (Non-Negotiable Invariants)

1. **Shared Tokens & Contracts Only (`P7-RULE-01`):** UniDesign distributes versioned design tokens (`design/tokens/unidesign.tokens.json`), generated shared contracts, P3 schemas, and UniAER runtime adapters. Consumers consume contracts; they do not fork canonical contract definitions.
2. **Product Ownership of Business Rules, Permissions & Transactions (`P7-RULE-02`):** Every consuming product retains exclusive authority over its domain workflows, authorization/confirmation gates (`ConfirmationEnvelope`), financial/inventory transactions, and persistence.
3. **Zero Unauthorized Repo Access (`P7-RULE-03`):** Work inside `UniDesign` must never read, modify, or couple to `UniRetail` or any other consumer repository without explicit product-owner authorization and a separate scoped handoff.
4. **SDK Built != Ecosystem Adopted (`P7-RULE-04`):** Passing SDK unit/conformance tests inside `UniDesign` proves SDK readiness only; it never counts as ecosystem adoption or production qualification in a consumer app.
5. **Human Study Gate Before External Preview (`P7-RULE-05`):** The live human-operator UX timing and comprehension study (`N >= 5`, comparing `L0` vs `L2`) is a P7.6 external-preview gate. It does not reopen P6 or block an authorized P7.4 first-party pilot.
6. **Planning != Implementation (`P7-RULE-06`):** Creating P7 plans, charters, templates, or governance specs is planning/readiness work only. Consumer code integration requires explicit stage gates and separate product-scoped authorization.

---

## 3. Dependency DAG (`P7.0`–`P7.7`)

Critical path and parallel branch structure:

```text
P7.0 -> P7.1 -> (P7.2 || P7.3)
P7.3 -> P7.5 -> P7.6
P7.3 -> P7.7 (Spec only; live metrics after real adopters)
(P7.2 + P7.3 + P7.4-AUTH-CANDIDATE) -> P7.4 -> P7.6
(P6-FU-01-01 protocol + P7.6-UX-01 sessions + P7.6-UX-02 signed analysis) -> P7.6
```

```mermaid
flowchart TD
  P70["P7.0 Readiness"] --> P71["P7.1 Domain Map"]
  P71 --> P72["P7.2 Adoption Kits"]
  P71 --> P73["P7.3 Versioning"]
  P73 --> P75["P7.5 Extensions"]
  P73 --> P77["P7.7 Health Spec"]
  P72 --> P74["P7.4 First-Party"]
  P73 --> P74
  AUTH["P7.4-AUTH Product Auth"] --> P74
  P74 --> P76["P7.6 Ext Preview"]
  P75 --> P76
  STUDY["P7.6-UX-01/02 Human Study"] --> P76
```

- **Governance Ready After `P7.3`:** `P7.5` (Extension & Theme Governance), `P7.7` (Health-Governance Spec), and `P6-FU-01-01` (Study Protocol) can be authored inside `UniDesign` without touching consumer repos.
- **Hard Rollout Gates:** `P7.4` remains blocked on explicit per-product authorization and technical prerequisites. `P7.6` additionally requires signed-off `N >= 5` operator-study evidence (`P7.6-UX-02`) and support/security readiness.

### Current P7 Control Status

The P6 phase is **CLOSED** for P6.0–P6.6; no P6 follow-up remains open. Its study protocol is retained as a reusable artifact. The human study is now tracked by `P7.6-UX-01/02` and gates external preview only. `P7.4-AUTH-CANDIDATE` remains blocked until a selected candidate has its own verified, signed authorization record. P7 is **not closed**.

`docs/p7/external-preview-readiness-spec.md` records a safe documentation-only readiness outline. It does not create a UniGov task, authorize consumer access, satisfy the final preview decision, or permit a GO. Any execution task for that outline must be registered and verified in UniGov before work is claimed.

---

## 4. Sub-Phase Breakdown (`P7.0`–`P7.7`)

- **P7.0 — Ecosystem Readiness & Adoption Criteria:** Define consumer eligibility, privacy/context minimization, host authority boundaries, conformance bar, and decline/defer rules (`docs/p7/ecosystem-adoption-policy.md`).
- **P7.1 — Consumer-Domain Mapping:** Evaluate candidate product domains against shared contracts inside `UniDesign` research/mapping docs; classify shared vs domain-owned components and assign gap owners (`docs/p7/consumer-domain-mapping.md`).
- **P7.2 — Adoption Kits & Migration Paths:** Publish incremental SDK setup, token adoption, `L0` fallback testing, and safe rollback playbooks for Android (`UniDesignAndroidSdk`) and Web (`@unidesign/web-sdk`) (`docs/p7/adoption-kits-and-migration.md`).
- **P7.3 — Versioning & Compatibility Governance:** Define SemVer schema/runtime compatibility windows, deprecation notices, security patch SLAs, and automated compatibility matrix checks (`docs/p7/versioning-and-compatibility-policy.md`).
- **P7.4 — First-Party Staged Adoption:** Under separate product-specific authorization and technical prerequisites, integrate one candidate consumer at a time while preserving host business logic (`docs/p7/first-party-adoption-record.md`).
- **P7.5 — Extension & Theme Governance:** Define trusted extension/theme boundaries, WCAG accessibility obligations, and fail-closed review rules (`docs/p7/extension-and-theme-governance.md`).
- **P7.6 — External Preview Readiness:** Assess SDK maturity, documentation, incident response, `P7.6-UX-02` human-study sign-off, and support readiness before external developers (`docs/p7/external-preview-decision-pack.md`).
- **P7.7 — Long-Term Governance & Health:** Establish periodic ecosystem drift, deprecation, security, accessibility, and user-outcome review cadence (`docs/p7/ecosystem-health-governance.md`).

---

## 5. Atomic UniGov Tasks (`P7.0`–`P7.7`)

> Status is maintained against UniGov evidence. `P7.5-01` and `P7.7-SPEC-01` are verified complete. P6 is closed; P7.6 human-study execution/sign-off, product authorization, first-party adoption, and external-preview approval remain tracked in P7. Documentation readiness never closes a rollout gate.

| Task ID | Sub-Phase | Title | Dependencies | Owner | Evidence Path | Blocker Condition |
|---|---|---|---|---|---|---|
| `P7.0-01` | P7.0 | Publish Ecosystem Adoption Policy & Eligibility Matrix | None | `SOFTWARE_ARCHITECTURE_PRIME` | `docs/p7/ecosystem-adoption-policy.md` | Blocked if policy grants UniDesign authority over host business logic or skips `L0` fallback |
| `P7.0-02` | P7.0 | Reconcile P7.0 Adoption Charter & Master DAG Readiness | None | `UNICORTEX_EXECUTIVE_PRIME` | `PLANNING/antigravity_plan/P7_0_EXECUTION_HANDOFF.md` | Blocked if P2–P6 verified counts or P6 closure and P6-FU-02 evidence are misrepresented |
| `P7.1-01` | P7.1 | Author Consumer-Domain Fit & Gap Mapping Specification | `P7.0-01`, `P7.0-02` | `SOFTWARE_ARCHITECTURE_PRIME` | `docs/p7/consumer-domain-mapping.md` | Blocked if any consumer repo is accessed/edited without explicit authorization |
| `P7.2-01` | P7.2 | Create Android & Web Incremental Adoption Kits and Rollback Playbooks | `P7.1-01` | `KOTLIN_SYSTEMS_ARCHITECT` | `docs/p7/adoption-kits-and-migration.md` | Blocked if kits bypass P3 validation or omit `L0` continuity-preserving rollback |
| `P7.3-01` | P7.3 | Define Schema/SDK Versioning, Deprecation & Compatibility Matrix Policy | `P7.1-01` | `SOFTWARE_ARCHITECTURE_PRIME` | `docs/p7/versioning-and-compatibility-policy.md` | Blocked if breaking-change windows or contract-drift checks are untestable |
| `P6-FU-01-01` | P6-FU-01 | Finalize Human-Operator Study Protocol, Consent & Synthetic Queue | None | `UX_RESEARCH_PRIME` | `docs/p6/human-operator-study-protocol.md` | Blocked if protocol assumes `L2` superiority or uses real PII |
| `P7.4-AUTH-CANDIDATE` | P7.4 | Verify Per-Product Written Authorization Record (`P7.4-AUTH-<PRODUCT>`) | `P7.1-01` | `FOUNDER_SHOEB_AHMAD` | `docs/p7/product-authorization-template.md` | **HARD BLOCKER:** Template only; requires explicit product owner, repo/path scope, expiry & written approval |
| `P7.4-01` | P7.4 | Execute Staged First-Party Consumer Pilot Qualification & Adoption Record | `P7.2-01`, `P7.3-01`, `P7.4-AUTH-CANDIDATE` | `FOUNDER_SHOEB_AHMAD` | `docs/p7/first-party-adoption-record.md` | **HARD BLOCKER:** verified `P7.4-AUTH-<PRODUCT>` approval and technical gates required; human study is not a P7.4 prerequisite |
| `P7.5-01` | P7.5 | Publish Extension & Theme Governance Policy with Safety/A11y Gates | `P7.3-01` | `ETHICAL_SECURITY_AUDITOR_PRIME` | `docs/p7/extension-and-theme-governance.md` | Blocked if extensions can bypass P3 validation, WCAG contrast, or host authority |
| `P7.7-SPEC-01` | P7.7 | Establish Ecosystem Health-Governance Specification (Inactive Until Adopters) | `P7.3-01` | `SOFTWARE_ARCHITECTURE_PRIME` | `docs/p7/ecosystem-health-governance.md` | Blocked if drift/security/outcome metrics lack named owners or claim live adopter telemetry |
| `P7.6-01` | P7.6 | Compile External Preview Readiness & Support Decision Pack (includes P7.6-UX-01/02 evidence stages) | `P7.4-01`, `P7.5-01` | `UNICORTEX_EXECUTIVE_PRIME` | `docs/p7/external-preview-decision-pack.md` | **HARD BLOCKER:** first-party pilot, signed human-study evidence, or support/security response SLAs incomplete |

### Ingestible Task Checklist (for `unigov ingest`)

- [x] **P7.0-01** — Publish Ecosystem Adoption Policy & Eligibility Matrix (`Owner: SOFTWARE_ARCHITECTURE_PRIME`, `Dependencies: None`, `Evidence: docs/p7/ecosystem-adoption-policy.md`, `Blocker: Must preserve host product authority and L0 fallback`).
- [x] **P7.0-02** — Reconcile P7.0 Adoption Charter & Master DAG Readiness (`Owner: UNICORTEX_EXECUTIVE_PRIME`, `Dependencies: None`, `Evidence: PLANNING/antigravity_plan/P7_0_EXECUTION_HANDOFF.md`, `Blocker: Must match verified P2-P6 baseline counts and P6 closure evidence`).
- [x] **P7.1-01** — Author Consumer-Domain Fit & Gap Mapping Specification (`Owner: SOFTWARE_ARCHITECTURE_PRIME`, `Dependencies: P7.0-01, P7.0-02`, `Evidence: docs/p7/consumer-domain-mapping.md`, `Blocker: Zero unauthorized access to UniRetail or other consumer repos`).
- [x] **P7.2-01** — Create Android & Web Incremental Adoption Kits and Rollback Playbooks (`Owner: KOTLIN_SYSTEMS_ARCHITECT`, `Dependencies: P7.1-01`, `Evidence: docs/p7/adoption-kits-and-migration.md`, `Blocker: Must enforce P3 validation and L0 continuity rollback`).
- [x] **P7.3-01** — Define Schema/SDK Versioning, Deprecation & Compatibility Matrix Policy (`Owner: SOFTWARE_ARCHITECTURE_PRIME`, `Dependencies: P7.1-01`, `Evidence: docs/p7/versioning-and-compatibility-policy.md`, `Blocker: Must include testable SemVer and zero-drift contract rules`).
- [x] **P6-FU-01-01** — Finalize Human-Operator Study Protocol (`Owner: UX_RESEARCH_PRIME`, `Dependencies: None`, `Evidence: docs/p6/human-operator-study-protocol.md`). Historical P6 artifact; P6 remains closed.
- [ ] **P7.4-AUTH-CANDIDATE** — Verify Per-Product Written Authorization Record (`Owner: FOUNDER_SHOEB_AHMAD`, `Dependencies: P7.1-01`, `Evidence: docs/p7/product-authorization-template.md`, `Blocker: Template only; requires written product-owner approval, repo scope, and expiry`).
- [ ] **P7.4-01** — Execute Staged First-Party Consumer Pilot Qualification & Adoption Record (`Owner: FOUNDER_SHOEB_AHMAD`, `Dependencies: P7.2-01, P7.3-01, P7.4-AUTH-CANDIDATE`, `Evidence: docs/p7/first-party-adoption-record.md`, `Blocker: verified product-specific authorization and technical prerequisites required; human study is not a P7.4 prerequisite`).
- [x] **P7.5-01** — Publish Extension & Theme Governance Policy with Safety/A11y Gates (`Owner: ETHICAL_SECURITY_AUDITOR_PRIME`, `Dependencies: P7.3-01`, `Evidence: docs/p7/extension-and-theme-governance.md`).
- [x] **P7.7-SPEC-01** — Establish Ecosystem Health-Governance Specification (`Owner: SOFTWARE_ARCHITECTURE_PRIME`, `Dependencies: P7.3-01`, `Evidence: docs/p7/ecosystem-health-governance.md`). Live telemetry remains inactive until real adopters exist.
- [ ] **P7.6-01** — Compile External Preview Readiness & Support Decision Pack (`Owner: UNICORTEX_EXECUTIVE_PRIME`, `Dependencies: P7.4-01, P7.5-01`, `Evidence: docs/p7/external-preview-decision-pack.md`, `Blocker: P7.4-01, P7.6-UX-02, or operational support unstaffed`).
