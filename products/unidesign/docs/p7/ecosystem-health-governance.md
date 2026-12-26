# P7.7-SPEC-01 — UniDesign Ecosystem Health-Governance Specification

**Task ID:** `P7.7-SPEC-01`  
**Version:** `0.1.0`  
**Primary Owner:** `SOFTWARE_ARCHITECTURE_PRIME`  
**Status:** Active Specification — **Live Adopter Metric Collection INACTIVE Until Real Adopters Exist (`P7.4` / `P7.6`)**  
**Governing References:** [`ecosystem-adoption-policy.md`](ecosystem-adoption-policy.md) · [`versioning-and-compatibility-policy.md`](versioning-and-compatibility-policy.md) · [`P7_EXECUTION_PLAN.md`](../plan/P7_EXECUTION_PLAN.md)

---

## 1. Purpose & Live Telemetry Activation Rule

This specification defines the long-term health governance model for `UniDesign` across contract integrity, accessibility, security/privacy, deprecation lifecycle, `L0` continuity, and post-adoption product outcomes.

> **Mandatory Telemetry Activation Rule:**  
> **Live adopter metric collection activates ONLY after real adopters exist (`P7.4` staged first-party pilot or `P7.6` external preview).**  
> Prior to authorized consumer adoption, no simulated, synthetic, or fabricated adopter telemetry may be reported as live ecosystem health. Pre-adoption governance operates strictly on deterministic repository checks, internal conformance gates, and deprecation audits.

---

## 2. Named Governance Owners

| Health Domain | Primary Named Owner | Escalation / Sign-Off Owner | Scope |
|---|---|---|---|
| **Contract & Schema Parity** | `SOFTWARE_ARCHITECTURE_PRIME` | `UNICORTEX_EXECUTIVE_PRIME` | Tokens, JSON schemas, `GeneratedSharedContracts.kt`, `generated_contracts.ts`, SemVer parity |
| **WCAG 2.2 Accessibility & Ergonomics** | `UX_RESEARCH_PRIME` | `FOUNDER_SHOEB_AHMAD` | Contrast ratios, `>= 48dp` touch targets, `fontScale >= 1.5`, `reducedMotion`, TalkBack semantics |
| **Security, Privacy & PII Boundaries** | `ETHICAL_SECURITY_AUDITOR_PRIME` | `FOUNDER_SHOEB_AHMAD` | `ConfirmationEnvelope`, `L3` fail-closed isolation, `RuntimeContextBinding` PII/TTL enforcement, zero `@Suppress` |
| **Deprecation & SDK Compatibility** | `KOTLIN_SYSTEMS_ARCHITECT` | `SOFTWARE_ARCHITECTURE_PRIME` | `MAJOR`/`MINOR`/`PATCH` windows, `UniDesignAndroidSdk`, `@unidesign/web-sdk`, migration notes |
| **`L0` Continuity & Rollback Integrity** | `SOFTWARE_ARCHITECTURE_PRIME` | `UX_RESEARCH_PRIME` | `Arrangement.Workbench` baseline, `optOutInference`, 1-step `revertToBaseline`, `ContinuityState` preservation |
| **Post-Adoption Outcome Metrics (`P7.4`+)** | `UNICORTEX_EXECUTIVE_PRIME` | `FOUNDER_SHOEB_AHMAD` | Live `L0` fallback rates, `optOutInference` rates, and consumer incident SLA tracking (**INACTIVE until `P7.4`/`P7.6`**) |

---

## 3. Review Cadence

### 3.1 Per-PR Automated 7-Gate Checks (Continuous, Active Now)
Every pull request or commit touching schemas, design tokens, contracts, P3/P4 runtime, or P5 SDKs is blocked unless all **7 compatibility gates** defined in [`versioning-and-compatibility-policy.md`](versioning-and-compatibility-policy.md#L81) pass with zero drift and zero suppressed warnings:

1. **Gate 1 — Shared Contract Regeneration & Zero-Drift:** `tools/generate_shared_contracts.py` + `git diff --exit-code` (`test_generated_web_and_kotlin_contracts_have_zero_drift`).
2. **Gate 2 — P3 JSON Schema & Fixture Gate:** `tools/validate_p3_schemas.py` (Draft 2020-12 schemas, valid & invalid fixtures).
3. **Gate 3 — Design Token Parity Gate:** `tools/validate_design_tokens.py` (`unidesign.tokens.json` vs `UniDesignTheme.kt`).
4. **Gate 4 — Python P3/P5/P6 Conformance Suite:** `pytest` across `test_p3_conformance.py`, `test_p5_cross_platform_conformance.py`, and `test_p6_pilot_evaluation.py`.
5. **Gate 5 — Android/Kotlin Parity & Unit Gate:** `./gradlew testDebugUnitTest` (`CrossPlatformFixtureParityTest`, `TrustedComponentRegistryTest`, `UniAerEngineTest`, `UniDesignAndroidSdkTest`).
6. **Gate 6 — Web SDK Unit Test Gate:** `cd sdk/web && npm test` (`adapter.test.ts`).
7. **Gate 7 — Web SDK TypeScript Typecheck Gate:** `cd sdk/web && npx tsc --noEmit`.

### 3.2 Monthly Ecosystem Health Review (Active Now for Repo Health; Adopter Metrics Pending `P7.4`+)
- **Owner:** `SOFTWARE_ARCHITECTURE_PRIME` + `ETHICAL_SECURITY_AUDITOR_PRIME` + `UX_RESEARCH_PRIME`.
- **Agenda:**
  - Review any Gate 1–7 failures, `VERSION_MISMATCH` incidents, or `@Suppress` / lint regressions.
  - Review open security/privacy findings and adversarial fixture coverage (`specs/fixtures/adversarial/`).
  - Review P7.6-UX-01/02 status and consumer readiness gates.
  - *(Post-`P7.4`/`P7.6` only)*: Review live adopter `L0` fallback frequency, `optOutInference` rate, and `revertToBaseline` incident reports.

### 3.3 Quarterly Deprecation & Compatibility Audit (Active Now)
- **Owner:** `KOTLIN_SYSTEMS_ARCHITECT` + `SOFTWARE_ARCHITECTURE_PRIME`.
- **Agenda:**
  - Audit all deprecated tokens, `p2_component_catalogue.json` entries, and schema fields.
  - Verify consumer migration notes and `MAJOR`/`MINOR` deprecation window compliance per [`versioning-and-compatibility-policy.md`](versioning-and-compatibility-policy.md).
  - Confirm obsolete artifacts are cleanly retired without breaking `L0` baseline compatibility.

---

## 4. Action Thresholds & Pause / Rollback Triggers

| Risk Domain | Threshold / Trigger Condition | Mandatory Automated / Governance Action |
|---|---|---|
| **Contract Drift** | Any non-zero `git diff` after `generate_shared_contracts.py`, or any `VERSION_MISMATCH` / `P3_VERSION_UNSUPPORTED` regression in Gate 1–7 | **Immediate PR/Release Block.** Freeze downstream consumer SDK sync until zero-drift parity is restored. |
| **WCAG 2.2 Accessibility** | Any contrast failure, touch target `< 48dp`, `fontScale >= 1.5` layout break (`P3_A11Y_CONSTRAINT_VIOLATION` bypass), or `reducedMotion` violation | **Immediate PR Block.** Post-adoption (`P7.4`+): pause adaptive slot rollout on affected surface and revert to static `L0`. |
| **Security & PII** | Any `P3_FORBIDDEN_AUTHORITY_MUTATION` bypass, unregistered `L3` component execution, raw PII/credential in `RuntimeContextBinding`, or `@Suppress` introduction | **Immediate `P0` Security Freeze.** Halt release/adoption, patch with reproducible adversarial fixture, and force-fallback affected consumers to `L0`. |
| **Deprecations** | Sunset window `< 30 days` remaining without confirmed consumer migration, or unannounced breaking change in `MINOR`/`PATCH` | **Block Removal / Release.** Extend deprecation window or bump `MAJOR` with full migration guide; escalate to `FOUNDER_SHOEB_AHMAD`. |
| **`L0` / Continuity Failure** | Any failure of `L0` (`Arrangement.Workbench`) usability, `optOutInference` non-compliance, or `draft`/`scrollPosition` loss during `revertToBaseline` | **Immediate Pause & Rollback Trigger.** Disable adaptive proposal rendering on affected flow and enforce deterministic `L0` baseline. |

---

## 5. Preconditions for Activating Live Adopter Metrics (`P7.4` / `P7.6`)

Live adopter metric collection may be enabled **only** when all four conditions are satisfied:
1. `P7.6-UX-01/02` (`N >= 5` live human-operator study) is completed and signed off in [`human-operator-study-report.md`](../p6/human-operator-study-report.md). This is a P7.6 preview gate; P6 remains closed.
2. At least one consumer product holds an active, signed `P7.4-AUTH-<PRODUCT>` authorization record with explicit repo/path scope and expiry.
3. Host-side privacy minimization and retention filters are verified so telemetry contains **zero** raw PII, prompts, or business/financial amounts.
4. Telemetry schema and opt-out controls (`optOutInference`) pass all 7 compatibility gates.
