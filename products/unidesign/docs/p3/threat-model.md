# P3.0 — Trust-Boundary Threat Model & Privacy Policy

**Phase:** P3.0 (Requirements Reconciliation and Threat Model)  
**Scope:** Declarative Intent, Context, UXM, Component Catalogue, Experience Proposals, Validation Pipeline, and Audit Records.

---

## 1. Trust Boundaries

1. **TB-1 (Host / User → UniDesign Input Boundary):**
   - Host supplies opaque `task_reference`, permitted `ContextSignal` items, and explicit user preferences.
   - Untrusted or inferred signals are tagged with `provenance`, `confidence`, and `expiry`.
2. **TB-2 (Proposal Generator → UniDesign Validation Pipeline):**
   - **Zero-Trust Boundary:** Any `ExperienceProposal` (whether from a rule engine, heuristic, or future model) is **untrusted input** until all deterministic validators in `P3.5` pass.
3. **TB-3 (UniDesign Validation Pipeline → P4 Runtime / Host Confirmation):**
   - Only normalized, approved proposals (or `L0` fallback references) cross this boundary.
   - Consequential host actions require proposal-bound host confirmation (`proposal_id`, `version`, `scope`, `expiry`).

---

## 2. Abuse-Case Threat Model

| Threat ID | Abuse Case | Attack Vector | Required Control (P3) |
|---|---|---|---|
| `TM-P3-01` | **Executable Payload Smuggling** | Proposal embeds Kotlin/JS snippets, reflection class names, lambdas, or `javascript:`/`intent:` action URIs. | Strict declarative `operation.schema.json` allow-list (`prioritize`, `group`, `expand`, `collapse`, `annotate`, `density`, `variant`); reject any unknown fields (`additionalProperties: false`). |
| `TM-P3-02` | **Capability Escalation** | Proposal targets an unregistered component or requests hiding a primary nav item / critical action. | `P3.3` Trusted Component Catalogue + protected-properties list (`navigation_identity`, `critical_actions`, `user_draft`, `a11y_semantics`); fail closed (`REJECT`). |
| `TM-P3-03` | **Prompt / Context Injection via Display Text** | Malicious text in a context signal attempts to alter validator behavior or spoof host confirmation. | Validators operate strictly on typed enums/IDs, never execute free-text instructions; user-facing explanations are separated from internal diagnostics. |
| `TM-P3-04` | **Sensitive-Trait Profiling / Overcollection** | UXM accumulates unbounded behavioral history or infers protected/sensitive personal traits. | `P3.2` Context Minimization: reject signals without explicit `purpose`, `permission_basis`, or `expiry`; prohibit sensitive-trait classes. |
| `TM-P3-05` | **Stale / Replayed Proposal Confirmation** | An old approval or stale context (`context_revision` mismatch) is replayed to apply an outdated layout or action. | Proposal `expiry`, `context_revision` freshness check, and proposal-bound confirmation (`proposal_id` + `version` + `scope`). |
| `TM-P3-06` | **False Transaction Success** | Proposal UI renders "Confirmed / Paid / Completed" before the host confirms the outcome. | `P3-INV-15`: Proposal acceptance and acknowledgement events are strictly distinct from `host_confirmed_outcome`. |
| `TM-P3-07` | **Validator Bypass / Partial Failure** | A validator throws, times out, or encounters an unknown schema major version and defaults to "allow". | Fail-closed disposition `VALIDATOR_UNAVAILABLE` -> zero approved operations, mandatory `L0` fallback reference. |
| `TM-P3-08` | **Accessibility Degradation** | Proposal shrinks touch targets below `48dp`, strips `contentDescription`, or overrides reduced-motion / font-scale. | `P3.5.5` Accessibility & Platform Validator treats accessibility as a non-negotiable hard constraint (`REJECT`). |

---

## 3. Data Minimization, Retention & Redaction Policy (P3.0.4)

1. **Purpose Limitation:** Every `ContextSignal` must declare a specific `purpose` scoped to the current proposal. Signals without a permitted purpose are dropped/rejected before validation.
2. **No Raw Personal Data in Audit Logs:** `audit-record.schema.json` (`P3.6`) stores opaque `task_reference`, `proposal_id`, `schema_version`, `catalogue_version`, `policy_version`, `context_signal_refs` (hashes/IDs), `finding_codes`, and `disposition` — never raw customer/patient PII, free-text drafts, or financial payloads.
3. **Ephemeral Inferred Signals:** Inferred signals carry mandatory `expiry` TTLs and cannot persist across sessions without explicit user opt-in.
4. **User Correction & Opt-Out:** Explicit user preferences (`L0` pin, opt-out, correction) immediately override and purge conflicting inferred signals.
