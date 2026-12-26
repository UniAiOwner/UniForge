# P3.0 — Requirements, Traceability & Canonical Terminology

**Phase:** P3.0 (Requirements Reconciliation and Threat Model)  
**Status:** Verified against P2 Exit Review (`docs/implementation/P2_EXIT_REVIEW.md`, CLOSED 2026-12-23)  
**Governing Spec:** `docs/plan/P3_EXECUTION_PLAN.md`

---

## 1. Canonical P3 Terminology

| Term | Definition | Ownership Boundary |
|---|---|---|
| **Intent** | A typed, product-neutral declaration of what the user is trying to accomplish (domain shape, task, desired outcome, priority, lifecycle). | UniDesign Intent Schema (`P3.1`); never carries host authorization. |
| **Goal** | A structured node in a goal hierarchy with parent/child relations, ordering, dependencies, and completion criteria. | UniDesign Goal Model (`P3.1`). |
| **Context Signal** | A single permitted fact relevant to shaping a proposal, carrying explicit `source`, `purpose`, `observed_at`, `expiry`, `confidence`, `sensitivity_class`, and `permission_basis`. | Host / Platform supplied (`P3.2`); unbounded history prohibited. |
| **Explicit Preference** | A user-declared setting (e.g., pinned layout, font scale, reduced motion, theme) that overrides inferred signals. | User-owned (`P3.2`); cannot be silently overwritten by inference. |
| **Inferred Signal** | A system-derived suggestion or classification with explicit confidence and expiry; never promoted silently to a durable preference. | UXM (`P3.2`); lowest precedence before defaults. |
| **Proposal** | An untrusted, purely declarative request (`ExperienceProposal`) specifying bounded presentation operations over registered components. | Proposal generator (`P3.4`); untrusted until validated. |
| **Capability** | A machine-readable declaration of which properties, variants, states, and adaptation dimensions a registered component permits. | Trusted Component Catalogue (`P3.3`). |
| **Constraint** | A hard invariant (accessibility, platform, layout, policy, or privacy rule) that cannot be weakened by a proposal. | Validators (`P3.5`). |
| **Finding** | A deterministic, machine-readable diagnostic (`code`, `severity`, `target`, `evidence_pointer`, `remediation_hint`) emitted by validation. | Validation Report (`P3.5`). |
| **Disposition** | The final deterministic validation outcome: `ACCEPT`, `ACCEPT_WITH_RESTRICTIONS`, `REJECT`, `NEEDS_CLARIFICATION`, or `VALIDATOR_UNAVAILABLE`. | Validation Pipeline (`P3.5`). |
| **Fallback** | A safe, deterministic reference to the stable `L0` experience whenever a proposal is rejected, stale, or validator execution fails. | `L0` Baseline (`P2` -> `P3.5`). |

---

## 2. Boundary Matrix (P2 vs P3 vs P4 vs Host)

| Concern | P2 (Closed) | P3 (Current) | P4 (Future) | Host App |
|---|---|---|---|---|
| Tokens, Shell, `L0` Components | Owns | References (`P3.3`) | Renders | Consumes |
| Intent, Context, UXM, Proposal Schemas | Prototype (`AdaptationState`) | **Owns** (`P3.1`–`P3.4`) | Consumes | Supplies permitted facts |
| Deterministic Proposal Validation | Reducer prototype | **Owns** (`P3.5`) | Enforces before apply | — |
| Runtime Layout Application & Transitions | — | Out of scope | **Owns** | Authorizes consequential actions |
| Business Data, Auth, Payments, Inventory | Out of scope | Out of scope | Out of scope | **Owns (Authoritative Truth)** |

---

## 3. Requirements Traceability Matrix (P3.0.5)

Every non-negotiable P3 invariant maps to an enforceable control, target schema, validator, and test strategy:

| ID | P3 Invariant | Schema / Contract | Validator Stage | Test Strategy |
|---|---|---|---|---|
| `P3-INV-01` | Proposal, not authority | `experience-proposal.schema.json` | Schema + Policy (`P3.5`) | Untrusted/malformed proposal rejection tests |
| `P3-INV-02` | No executable payloads | `operation.schema.json` | Schema allow-list (`P3.5.1`) | Fuzzing + script/lambda/URL-action negative corpus |
| `P3-INV-03` | Registered components only | `component.schema.json` | Catalogue validator (`P3.5.2`) | Unknown component & version mismatch fail-closed tests |
| `P3-INV-04` | Capability-bounded adaptation | `adaptation-capability.schema.json` | Capability validator (`P3.5.2`) | Capability escalation & protected-property mutation tests |
| `P3-INV-05` | Context minimization & provenance | `context-signal.schema.json` | Privacy validator (`P3.5.4`) | Missing provenance, expired signal, disallowed sensitivity tests |
| `P3-INV-06` | Explicit beats inferred | `ux-model.schema.json` | Precedence policy (`P3.2.5`, `P3.5.4`) | Conflicting preference vs inference tests |
| `P3-INV-07` | Uncertainty & freshness explicit | `intent.schema.json`, `context-signal.schema.json` | Schema + Freshness (`P3.5.3`) | Ambiguous intent -> `NEEDS_CLARIFICATION`; stale -> `REJECT` |
| `P3-INV-08` | Host owns truth | `experience-proposal.schema.json` | Action-boundary validator (`P3.5.7`) | Forbidden transaction/permission/business-mutation tests |
| `P3-INV-09` | Accessibility is a hard constraint | `validation-report.schema.json` | A11y/Platform validator (`P3.5.5`–`6`) | Focus, contrast, font-scale, reduced-motion rejection tests |
| `P3-INV-10` | Determinism | All P3 schemas | Full pipeline (`P3.5`) | Golden input/output equality across repeated runs |
| `P3-INV-11` | Explainability | `finding-codes.yaml`, `audit-record.schema.json` | Explanation builder (`P3.6.1`) | Every disposition asserts non-empty reason code + explanation |
| `P3-INV-12` | Fallback always exists | `validation-report.schema.json` | Pipeline fail-safe (`P3.5.10`) | Validator exception/timeout/unknown-policy -> `L0` fallback |
| `P3-INV-13` | Versioned evolution (fail-closed) | All P3 schemas (`schema_version`) | Version validator (`P3.5.1`) | Unknown major version -> `REJECT` / `VALIDATOR_UNAVAILABLE` |
| `P3-INV-14` | Confirmation is proposal-bound | Confirmation envelope (`P3.4.9`) | Scope/expiry validator (`P3.5.7`) | Mutated scope or expired proposal invalidates confirmation |
| `P3-INV-15` | Outcome is host-confirmed | Host outcome handoff (`P3.4.10`) | Event/Audit contract (`P3.6.5`) | Assert no proposal event claims transaction completion |
| `P3-INV-16` | Platform capability is explicit | Platform capability map (`P3.3`, `P3.5.6`) | Platform validator (`P3.5.6`) | Unsupported capability degrades safely to `L0` |
