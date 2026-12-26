# P7.6 External Preview Readiness Specification

**Task:** `P7.6-SPEC-01`  
**Status:** Specification work only; not an external-preview approval.  
**Scope:** UniDesign repository only. No consumer repository access or modification.

## Purpose

Define the evidence needed for a future external-preview decision. This document does not authorize a preview, publish an SDK to external developers, or represent the platform as operationally ready.

## Required evidence for a future decision

| Area | Required evidence | Gate owner |
|---|---|---|
| Human-operator study | `P7.6-UX-01` has at least five consented real operators; `P7.6-UX-02` has de-identified analysis and reviewer/founder sign-off. | UX research reviewer + founder |
| Consumer adoption | `P7.4` pilot completed for a named product with its own verified `P7.4-AUTH-<PRODUCT>` record. | Product owner + UniDesign reviewer |
| SDK contract | Supported versions, generated contract parity, compatibility window, and deprecation process are verified. | SDK owner |
| Web host boundary | A named host-rendering integration is tested by an authorized consumer; the Web SDK render-plan boundary is documented. | Web SDK owner + authorized host owner |
| Accessibility and adaptation | L0 fallback, assistive/adaptive behavior, keyboard or TalkBack coverage, contrast, and reduced-motion checks have evidence. | Accessibility reviewer |
| Security and privacy | Threat review, context minimization, authorization boundaries, vulnerability handling, and incident escalation are documented and exercised. | Security owner |
| Support readiness | Named on-call/triage owner, response targets, escalation route, rollback owner, and support capacity are accepted. | Operations owner |
| Observability | Contract drift, accessibility/security failures, crash/error signals, and rollback triggers have owners and tested responses. | Reliability owner |

## Decision states

- **NOT READY:** Any required evidence is missing or a hard gate remains open.
- **HOLD:** Evidence exists but a risk, support gap, or unresolved failure requires work.
- **GO FOR LIMITED PREVIEW:** Only after every prerequisite is verified and an explicit release decision is recorded.
- **ROLL BACK / PAUSE:** Triggered by authorization-boundary failure, material accessibility regression, security/privacy issue, loss of L0 fallback, or continuity failure.

## Hard dependencies

The final `P7.6-01` decision depends on `P7.4-01`, `P7.5-01`, `P7.6-UX-02`, and explicit support/security readiness. `P7.6-SPEC-01` cannot satisfy or waive these dependencies. Product authorization is per-product and is never inferred from this specification.

## Verification checklist

- [ ] Every evidence item has a named owner and source path.
- [ ] Every hard rollout gate is enforced as a UniGov dependency or an explicit fail-closed blocker on its owning task.
- [ ] Missing evidence resolves to NOT READY or HOLD, never GO.
- [ ] No consumer project is accessed during this specification task.
- [ ] The final decision record states the exact preview scope, audience, expiry, rollback trigger, and approving owners.
