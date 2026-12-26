# UniDesign Ecosystem Adoption Policy (`P7.0-01`)

**Version:** `0.1.0`  
**Owner:** `SOFTWARE_ARCHITECTURE_PRIME` / `UNICORTEX_EXECUTIVE_PRIME`  
**Status:** Enforced Governance Policy for UniDesign Ecosystem Expansion (`P7`)  
**Governing Rules:** [`P7_EXECUTION_PLAN.md`](../plan/P7_EXECUTION_PLAN.md) · [`P7_0_EXECUTION_HANDOFF.md`](../../PLANNING/antigravity_plan/P7_0_EXECUTION_HANDOFF.md)

---

## 1. Purpose & Core Principle

UniDesign exists to deliver consistent, adaptive, and user-controlled experiences through **ICEA/UDES** (`User intent -> permitted context -> typed proposal -> validation -> host authorization -> native rendering -> explanation/outcome`) without becoming a centralized monolith or overriding host product ownership.

- **UniDesign Owns:** Design tokens (`design/tokens/unidesign.tokens.json`), generated shared contracts (`GeneratedSharedContracts.kt`, `generated_contracts.ts`), P3 validation schemas/rules, P4 UniAER safety runtime (`L0`–`L2`, fail-closed `L3` fallback), and P5 SDK adapters.
- **Consuming Products Own:** Domain workflows, business rules, pricing/ledger arithmetic, user permissions, `ConfirmationEnvelope` issuance, data persistence, and transaction commits.

---

## 2. Hard Non-Negotiable Boundaries

1. **Zero Host Authority Creep (`P7-RULE-02`):** UniDesign adapters and proposals emit intents only. No UniDesign component or runtime may authorize transactions, bypass host permissions, or mutate persisted business records.
2. **Zero Cross-Repo Unauthorized Access (`P7-RULE-03`):** P7 planning, conformance, and readiness work inside `UniDesign` must never read, modify, or migrate consuming product repositories (`UniRetail`, `UniMed`, etc.) without explicit product-owner approval and a separate scoped handoff.
3. **`L0` Continuity & Rollback Mandate:** Every adopting product must preserve `L0` baseline usability (usable with zero model, network, or adaptive service) and support `revertToBaseline` presentation rollback without losing user draft, selection, or scroll continuity.
4. **External Preview UX Gate (`P7.6-UX-01/02`):** P7.6 external preview is **blocked** until the `N >= 5` live human-operator UX & comprehension study comparing `L0` vs `L2` is completed and signed off. It does not reopen P6 or block an authorized P7.4 first-party pilot.
5. **No Unqualified `L3` or Desktop Claims:**
   - Adaptive eligibility is bounded to `L0`–`L2`; `L3` proposals must fail closed to `L0`.
   - Desktop adapters remain `NO-GO` (`P5.4`) unless re-justified with concrete demand and a dedicated platform qualification.

---

## 3. Consumer Eligibility & Decline / Defer Criteria

A candidate consumer product is evaluated before any `P7.4` staged adoption:

| Criterion | Eligible (`GO` for Mapping) | Defer / Decline (`NO-GO`) |
|---|---|---|
| **Platform Support** | Android (`Kotlin + Jetpack Compose`, `UniDesignAndroidSdk`) or Web (`TypeScript` host consuming `WebRenderPlan`) | Desktop-only (`NO-GO` per `P5.4`) or unsupported native UI stack |
| **Workflow & Ownership** | Host retains domain logic, `ConfirmationEnvelope` signing, and transaction commits | Consumer expects UniDesign to own business rules, permissions, or persistence |
| **`L0` Fallback & Accessibility** | Product supports deterministic `L0` baseline, WCAG contrast/touch targets, and `optOutInference` | Product forces AI/adaptive UI or cannot degrade cleanly to `L0` |
| **Privacy & Context** | Host enforces per-signal purpose, sensitivity, and retention before constructing `RuntimeContextBinding` | Raw PII or unminimized cross-tenant context sent into UDES proposals |
| **Human Study & Auth** | External preview accepts P7.6-UX-01/02 study gate; each first-party pilot has its own written authorization | Attempts blanket rollout or first-party pilot without product-owner sign-off |

---

## 4. Privacy & Permitted Context Minimization Rules

- **Task-Scoped Context Only:** `RuntimeContextBinding` carries `taskReference`, `contextRevision`, timestamps (`observedAtEpochMs`, `expiresAtEpochMs`), `windowClass`, and `optOutInference`—never raw PII, secrets, or financial credentials.
- **Host-Enforced Retention:** Consuming hosts must filter, minimize, and enforce TTL/retention policies on user signals before passing context into P3/P4 boundaries.
- **Fail-Closed Stale/Invalid Context:** Expired signals, future `observedAtEpochMs`, non-finite/out-of-range `fontScale`, or mismatched `taskReference` values must reject adaptation and fall back to `L0`.

---

## 5. Conformance Bar (Required Before Any `P7.4` Pilot)

1. **Zero Contract Drift:** `tools/generate_shared_contracts.py` parity between tokens, Kotlin, and TypeScript passes.
2. **Fixture & Validator Parity:** Cross-platform valid, adversarial, and malformed-level fixtures pass (`CrossPlatformFixtureParityTest`, `pytest`, `npm test`, `tsc --noEmit`).
3. **Host-Specific Verification:** Consuming product runs its own domain + accessibility + rollback suite with P7.6-UX-02 signed off prior to external preview (`P7.6`).
