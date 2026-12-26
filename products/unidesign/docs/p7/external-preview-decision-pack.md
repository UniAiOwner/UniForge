# `P7.6-01` External Preview Readiness Decision Pack

**Document ID:** `P7.6-DECISION-PACK-01`  
**Task:** `P7.6-01` (External Preview Decision Gate)  
**Date:** `2026-12-24`  
**Governing Spec:** [`external-preview-readiness-spec.md`](external-preview-readiness-spec.md) (`P7.6-SPEC-01`)  
**Scope:** `UniDesign` repository only. No external developer distribution or unverified consumer claims.

---

## 1. Executive Decision

> **DECISION: `HOLD — NOT READY FOR EXTERNAL PREVIEW (Blocked on P7.6-UX-01/02 N >= 5 Human Study)`**

`UniDesign` has completed all technical, contract-parity, security-boundary, first-party Android pilot (`P7.4` on `UniCalculator V2`), extension/theme governance (`P7.5-01`), and health-governance (`P7.7-SPEC-01`) prerequisites across `P2`–`P7.5`.

However, per [`external-preview-readiness-spec.md`](external-preview-readiness-spec.md) and [`gate-execution-register.md`](gate-execution-register.md), **external preview CANNOT be approved** until `P7.6-UX-01/02` (`N >= 5` real consented human-operator sessions and signed analysis) is completed. Live adopter telemetry remains **INACTIVE** per [`ecosystem-health-governance.md`](ecosystem-health-governance.md).

---

## 2. Verified Evidence Ready (`P2`–`P7.5`)

| Area | Verification Evidence | Result | Source / Reference |
|---|---|---|---|
| **Physical Android Runtime (`RMX3998`)** | `:app:connectedDebugAndroidTest` (`UniAerRuntimeRenderTest`) on physical device `RMX3998` (Android 16) | **`46/46` PASS** | [`p6-exit-report.md`](../p6/p6-exit-report.md) |
| **Android JVM & Robolectric Suite** | `./gradlew testDebugUnitTest --no-daemon` (`CrossPlatformFixtureParityTest`, `TrustedComponentRegistryTest`, `UniAerEngineTest`, `UniDesignAndroidSdkTest`) | **`60/60` PASS** (`BUILD SUCCESSFUL`) | [`first-party-adoption-record.md`](first-party-adoption-record.md) · [`ecosystem-health-governance.md`](ecosystem-health-governance.md) |
| **Python P3/P5/P6 Conformance Suite** | `pytest` (`test_p3_conformance.py`, `test_p5_cross_platform_conformance.py`, `test_p6_pilot_evaluation.py`) | **`14/14` PASS** | [`first-party-adoption-record.md`](first-party-adoption-record.md) · [`ecosystem-health-governance.md`](ecosystem-health-governance.md) |
| **Web SDK (`@unidesign/web-sdk` `0.1.0`)** | `cd sdk/web && npm test` (`adapter.test.ts`) + `npx tsc --noEmit` | **`8/8` PASS** + `tsc --noEmit` exit `0` | [`first-party-adoption-record.md`](first-party-adoption-record.md) · [`ecosystem-health-governance.md`](ecosystem-health-governance.md) |
| **Design Tokens & Gate Model** | `tools/validate_design_tokens.py` + `tools/validate_p7_gate_model.py` + `tools/generate_shared_contracts.py` (`git diff --exit-code`) | **`PASS`** (`P7_GATE_MODEL_OK`, zero drift) | [`first-party-adoption-record.md`](first-party-adoption-record.md) · [`ecosystem-health-governance.md`](ecosystem-health-governance.md) |
| **First-Party Android Pilot (`P7.4`)** | Bounded `UniCalculator V2` isolated worktree pilot (`feat/p7-4-unidesign-pilot`, commit `6a926d44de9226672423ec45824a8b1cae41619b`, `./gradlew :feature:calculator:testDebugUnitTest` `BUILD SUCCESSFUL`, `0` `@Suppress`, SHA-256 `main` dirty-file parity) + real `worktree remove` & `revertToL0` rollback drill | **`PASS`** (Authorization [`P7.4-AUTH-UNICALCULATOR-V2.md`](P7.4-AUTH-UNICALCULATOR-V2.md)) | [`first-party-adoption-record.md`](first-party-adoption-record.md) |
| **Extension & Theme Governance (`P7.5-01`)** | Fail-closed `L3` / unregistered component rejection, `VERSION_MISMATCH` -> `L0` fallback, and theme token governance policy | **`COMPLETED`** | [`gate-execution-register.md`](gate-execution-register.md) · [`extension-and-theme-governance.md`](extension-and-theme-governance.md) |
| **Health Governance Spec (`P7.7-SPEC-01`)** | 7-Gate PR checks, monthly/quarterly review cadence, action thresholds, and live telemetry activation preconditions | **`COMPLETED`** (Telemetry **INACTIVE**) | [`ecosystem-health-governance.md`](ecosystem-health-governance.md) |

---

## 3. Support & Security Incident Response SLAs and Named Owners

Per [`external-preview-readiness-spec.md`](external-preview-readiness-spec.md) and [`ecosystem-health-governance.md`](ecosystem-health-governance.md), the following operational owners and response SLAs govern incident handling, rollback execution, and security triage:

| Severity / Trigger | Response & Triage SLA | Primary Named Owner | Escalation / Sign-Off Owner | Mandatory Containment & Fallback Action |
|---|---|---|---|---|
| **Critical / High (`P0` / `P1`)** — `P3_FORBIDDEN_AUTHORITY_MUTATION` bypass, unregistered `L3` execution, raw PII/credential in `RuntimeContextBinding`, `L0` continuity loss, or `@Suppress` regression | **`<= 24 hours`** (triage, containment, and rollback initiation) | `ETHICAL_SECURITY_AUDITOR_PRIME` (Security/Privacy) · `SOFTWARE_ARCHITECTURE_PRIME` (Contract/`L0` Continuity) | `FOUNDER_SHOEB_AHMAD` | **Immediate `P0` Freeze & `L0` Emergency Fallback:** Disable adaptive proposal rendering on affected flow, force-fallback consumers to deterministic `L0` (`Arrangement.Workbench`) with `ContinuityState` preserved, and block downstream SDK sync. |
| **Medium (`P2`)** — Non-critical `VERSION_MISMATCH` warning, deprecation window `< 30 days` alert, or non-blocking WCAG/token drift | **`<= 72 hours`** (triage, root-cause plan, and remediation ticket) | `KOTLIN_SYSTEMS_ARCHITECT` (SDK/Deprecations) · `UX_RESEARCH_PRIME` (Accessibility/Ergonomics) | `SOFTWARE_ARCHITECTURE_PRIME` | **PR/Release Gate Hold:** Block affected release artifact until Gate 1–7 zero-drift parity is restored or deprecation window is extended. |
| **Emergency `L0` Fallback & Rollback Execution** — Any consumer surface loss of usability, `optOutInference` non-compliance, or `draft`/`scrollPosition` corruption | **Immediate (1-step deterministic runtime `revertToBaseline` / `revertToL0`)** | `SOFTWARE_ARCHITECTURE_PRIME` (Runtime Rollback Owner) | `UNICORTEX_EXECUTIVE_PRIME` / `FOUNDER_SHOEB_AHMAD` | Execute 1-step `revertToBaseline` (`L0` static baseline) preserving `draft` and `scrollPosition`, and pause adaptive rollout on affected surface. |

---

## 4. Explicit Web `@unidesign/web-sdk` React Browser-Host Qualification Boundary

Per [`adoption-kits-and-migration.md`](adoption-kits-and-migration.md) and [`consumer-domain-mapping.md`](consumer-domain-mapping.md):

- **Pure TypeScript Core (`Verified in UniDesign`):** `@unidesign/web-sdk` (`0.1.0`) is a framework-free TypeScript runtime evaluator (`evaluateWebProposal`, `revertWebToL0`) that validates post-P3 proposals and emits declarative `WebRenderPlan` objects. Its unit suite (`8/8` tests) and strict typecheck (`npx tsc --noEmit`) pass inside `UniDesign`.
- **Host-Owned React Browser Qualification (`Deferred to Consuming React Host`):** `@unidesign/web-sdk` intentionally does **not** bundle React, manage a virtual DOM, or render browser DOM nodes. **React DOM rendering, event handling, browser routing, accessibility DOM semantics, and `WebConfirmationEnvelope` issuance are strictly host-owned** and deferred to each authorized consuming React host application under its own `P7.4-AUTH-<PRODUCT>` qualification record.
- **Desktop Adapter Status:** Native Desktop adapter remains **`NO-GO`** per `P5.4` ([`consumer-domain-mapping.md`](consumer-domain-mapping.md)).

---

## 5. Exact Remaining Exit Condition to Flip `HOLD -> GO`

To transition `P7.6-01` from **`HOLD — NOT READY FOR EXTERNAL PREVIEW`** to **`GO FOR LIMITED PREVIEW`**, **all** of the following exact exit criteria must be satisfied without exception:

1. **Execute `P7.6-UX-01` (`N >= 5` Real Consented Human Operators):**
   - Conduct and record sessions for at least `5` consented real human operators (`OP-01` through `OP-05+`) using synthetic queues (`Alpha` / `Beta`) under [`human-operator-study-protocol.md`](../p6/human-operator-study-protocol.md) and [`p7-6-operator-study-recruitment-checklist.md`](p7-6-operator-study-recruitment-checklist.md).
2. **Complete & Sign `P7.6-UX-02` (`docs/p6/human-operator-study-report.md`):**
   - Populate de-identified session records, `L0` vs `L2` timing/error/control action tables, 5-field explanation comprehension scores, 1-step `revertToBaseline` continuity checks (`draft` and `scrollPosition` preserved), and qualitative friction synthesis in [`human-operator-study-report.md`](../p6/human-operator-study-report.md).
   - Obtain formal sign-off in [`human-operator-study-report.md`](../p6/human-operator-study-report.md) from both:
     - **UX Research Reviewer:** `UX_RESEARCH_PRIME`
     - **Founder / Gate Owner:** `FOUNDER_SHOEB_AHMAD`
3. **Final `P7.6-01` Release Decision Record:**
   - Re-verify Gate 1–7 zero-drift parity and record explicit limited-preview scope, target audience, expiry date, rollback triggers, and approving signatures before enabling live adopter telemetry under [`ecosystem-health-governance.md`](ecosystem-health-governance.md).
