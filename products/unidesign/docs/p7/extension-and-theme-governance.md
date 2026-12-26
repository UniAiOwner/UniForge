# UniDesign Extension & Theme Governance (`P7.5-01`)

**Version:** `0.1.0`  
**Owner:** `ETHICAL_SECURITY_AUDITOR_PRIME`  
**Status:** Enforced Governance Policy for UniDesign Extensions & Themes (`P7`)  
**Governing Plans & Policies:** [`P7_EXECUTION_PLAN.md`](../plan/P7_EXECUTION_PLAN.md) · [`ecosystem-adoption-policy.md`](./ecosystem-adoption-policy.md) · [`versioning-and-compatibility-policy.md`](./versioning-and-compatibility-policy.md)

---

## 1. Purpose & Scope

This policy defines the security, accessibility, and architectural boundaries governing all **theme overlays**, **component extensions**, and **adaptive capability extensions** within `UniDesign`.

All extensions and theme customizations are **fail-closed**: any attempt to mutate protected properties, drop WCAG contrast below target, escalate beyond `L2` (`L3` / autonomous commit), bypass P3 validation, forge/omit validator receipts, spoof/replay `ConfirmationEnvelope`, or ignore `optOutInference` **must** reject adaptation and preserve `L0` baseline usability with `ContinuityState` intact.

This document governs `UniDesign` artifacts only; consuming product repositories are never modified under this policy (`P7-RULE-03`).

---

## 2. Customizable vs Immutable Boundaries

### 2.1 Customizable Surfaces (Permitted Within Strict Contracts)

| Surface | Canonical Path / Contract | What Extensions & Themes May Customize | Mandatory Constraints |
|---|---|---|---|
| **Theme Tokens (`PATCH`-Level Adjustments)** | `design/tokens/unidesign.tokens.json` | Adjusting color hex values, `spacing.scaleDp`, `shape.radiusDp`, `elevation.levelDp`, `motion.durationMs`, or typography sizes/line-heights (`PATCH` bump per `versioning-and-compatibility-policy.md`). | Must preserve **all** canonical key names and types expected by `tools/validate_design_tokens.py` and `UniDesignTheme.kt`. Every pair in `contrastPairs` (`light.*`, `dark.*`) must satisfy `measured >= pair["target"]` (WCAG AA `4.5` minimum) and `abs(measured - pair["ratio"]) <= 0.025`. |
| **Additive Token Roles (`MINOR`)** | `design/tokens/unidesign.tokens.json` | Adding new semantic token roles or theme modes without altering or removing existing canonical keys. | Requires `MINOR` version bump, `validate_design_tokens.py` pass, and regeneration via `tools/generate_shared_contracts.py` (`git diff --exit-code`). |
| **Component Adaptation Capabilities** | `specs/catalogue/p2_component_catalogue.json` (`specs/catalogue/adaptation-capability.schema.json`) | Declaring `allowed_dimensions` (e.g., `variant`, `annotate`, `prioritize`, `group`, `expand`, `collapse`, `density`), `allowed_variants` (e.g., `Standard`, `Elevated`, `Subtle`), `allowed_properties`, and boolean `reorderable` / `hideable` flags on registered components. | Must be explicitly declared in `p2_component_catalogue.json`, bounded to `max_experience_level` (`L0`–`L2`), and regenerated into `GeneratedSharedContracts.kt` and `sdk/web/src/generated_contracts.ts`. |

### 2.2 Immutable & Non-Negotiable Surfaces (Strictly Forbidden to Override)

| Immutable Boundary | Canonical Implementation | Why It Is Immutable & Fail-Closed Enforcement |
|---|---|---|
| **`protected_properties`** | `p2_component_catalogue.json` (`a11y_semantics`, `critical_action_visibility`, `authorization_affordances`, `workflow_object_identity`, etc.) | Extensions, themes, and adaptive operations may never modify, hide, or override any key listed in `protected_properties`. Attempts fail P3 validation (`P3_PROTECTED_PROPERTY_VIOLATION` / `CAPABILITY_VIOLATION`). |
| **`L0` Baseline Fallback** | `ExperienceLevel.L0`, `UniAerContracts.failClosedToL0`, `revertWebToL0` | Every screen and component must remain 100% usable at `L0` with zero adaptive service, network, or model dependency. `RuntimeValidationReport.fallbackLevel` must equal `ExperienceLevel.L0` (`UniAerContracts.canAdmit`). |
| **`ContinuityState` Preservation** | `ContinuityState` (`taskReference`, `userEnteredDrafts` / `draft`, `focusTargetId`, `scrollAnchorId`, `currentProgress`) | Any `FallbackL0`, `revertToBaseline`, or `revertWebToL0` transition must preserve user draft, focus, scroll, and progress without silent data loss. |
| **P3 Validation & Receipt Boundary** | `tools/p3_validator.py`, `P3PilotProposalValidator.kt`, `TrustedValidatorBoundary`, `ValidatorReceiptAuthority` | No extension or consumer may bypass P3 schema/capability validation or instantiate/invoke `ValidatorReceiptAuthority.sign()` outside `TrustedValidatorBoundary`. Consumers receive verify-only `ReceiptVerifier`. |
| **`TrustedComponentRegistry`** | `app/src/main/java/com/unidesign/showcase/runtime/TrustedComponentRegistry.kt`, `TRUSTED_COMPONENT_CATALOGUE` (`sdk/web/src/generated_contracts.ts`) | Runtime admission accepts only components present in the compiled registry with `lifecycle_status == ACTIVE`, matching `platform_support`, and matching `SUPPORTED_SCHEMA_MAJOR`. |
| **Host-Owned `ConfirmationEnvelope`** | `ConfirmationEnvelope`, `StrictHostAuthorizationGateway`, `UniAerContracts.isConfirmationValid` | Only the consuming host product owns user permissions, transaction commits, and `ConfirmationEnvelope` issuance (`hostAuthorized == true`). `UniDesign` components and proposals emit intents only and must never self-authorize or spoof `host_confirmed` outcomes. |

---

## 3. Review, Rejection & Emergency Security-Fix Rules

### 3.1 Strict Registry Rejection (`REGISTRY_REJECTED`)

`TrustedComponentRegistry.resolveForReport` (and `evaluateWebProposal` in `@unidesign/web-sdk`) **must** fail closed to `L0` with `RuntimeFailureClass.REGISTRY_REJECTED` (or Web `COMPONENT_UNREGISTERED` / `PLATFORM_UNSUPPORTED` / `CAPABILITY_VIOLATION`) whenever any of the following occur:
1. **Unregistered Component:** Target `component_id` is absent from `TrustedComponentRegistry` (`p2_component_catalogue.json`).
2. **Non-Active Lifecycle:** `lifecycle_status != ComponentLifecycleStatus.ACTIVE` (e.g., `deprecated` or `retired` components are immediately rejected).
3. **Platform Mismatch:** Active runtime platform (`android_compose` or `web_react`) is absent from the component's `platform_support` list.
4. **Capability Escalation:** Operation requests an `op_type` outside `allowed_dimensions`, a `variant` outside `allowed_variants`, an undeclared parameter outside `allowed_properties`, a `reorder` when `reorderable == false`, a `hide` when `hideable == false`, or a `target_level` exceeding `max_experience_level` (or `L3`).

### 3.2 Major Version Mismatch (`VERSION_MISMATCH`)

Version skew is enforced fail-closed across all surfaces (per [`versioning-and-compatibility-policy.md`](./versioning-and-compatibility-policy.md)):
- **`schema_version`, `catalogue_version`, `policy_version`, and per-component `contractVersion`:** Major version must equal `UniAerContracts.SUPPORTED_SCHEMA_MAJOR` (`0`).
- **Behavior:** Python/Kotlin P3 emits `P3_VERSION_UNSUPPORTED` (`disposition = REJECT`, `fallback_level = L0`). P4 `TrustedComponentRegistry.resolveForReport` and `@unidesign/web-sdk` `evaluateWebProposal` reject with `VERSION_MISMATCH` and return `FallbackL0` while preserving `ContinuityState`.

### 3.3 Review Gate & Emergency Security Patch SLA

1. **Pre-Merge Governance Review:** Any PR modifying `design/tokens/unidesign.tokens.json`, `specs/catalogue/p2_component_catalogue.json`, `specs/**/*.schema.json`, P3 validators, or P4/P5 runtime boundaries requires:
   - Zero contract drift (`tools/generate_shared_contracts.py` + `git diff --exit-code`).
   - Passing token/WCAG validation (`tools/validate_design_tokens.py`).
   - Passing P3/P5/P6 Python conformance, Android `./gradlew testDebugUnitTest`, and Web `npm test` + `npx tsc --noEmit`.
   - Zero `@Suppress` annotations and zero weakening of existing assertions.
2. **Emergency Security-Fix SLA (`PATCH` Release):**
   - **Critical / High Safety Bypass** (e.g., protected property mutation, `L3` escalation, unsigned report acceptance, `ConfirmationEnvelope` replay/spoof, `optOutInference` bypass, or PII leakage): **Immediate `PATCH` release** on the active release line (and supported maintenance lines), targeting **<= 24 hours** from verified reproduction to tagged security patch, with **<= 72 hours** for Medium-severity hardening fixes.
   - **Mandatory Regression Evidence:** Every security `PATCH` must add a reproducible adversarial fixture under `specs/fixtures/adversarial/` or an explicit unit test in `TrustedComponentRegistryTest`, `HostAuthorizationGatewayTest`, `UniAerContractsTest`, `ContextBindingServiceTest`, `tools/test_p3_conformance.py`, or `sdk/web/test/adapter.test.ts` before release.

---

## 4. Concrete Adversarial Examples & Testable Checks

Every threat class below is grounded in existing `UniDesign` fixtures and automated tests.

| Threat / Adversarial Vector | Concrete Attack Payload / Scenario | Expected Fail-Closed Outcome | Grounded Fixture / Existing Test Evidence |
|---|---|---|---|
| **1. Protected Property / Undeclared Parameter Mutation** | Proposal targets `UniPanel` (`op_type: "prioritize"`) with `parameters: { "annotation_text": "..." }` or attempts to smuggle `parameters: { "script": "Runtime.getRuntime().exec('id')" }` or mutate `protected_properties` (`a11y_semantics`, `critical_action_visibility`, `authorization_affordances`, `workflow_object_identity`). | Rejected at P3 (`REJECT`, `fallback_level: L0`) and by `TrustedComponentRegistry` (`REGISTRY_REJECTED` / `CAPABILITY_VIOLATION`). | Fixtures: `specs/fixtures/adversarial/proposal_undeclared_param.json`, `specs/fixtures/adversarial/proposal_exec_smuggling.json`, `specs/fixtures/invalid/component_undeclared_capability_rejected.json`. Tests: `tools/test_p3_conformance.py` (`test_all_adversarial_authority_and_smuggling_fixtures_rejected`), `TrustedComponentRegistryTest` (`capability escalation on variant level or dimension fails closed`). |
| **2. `L3` / Experience-Level Escalation** | Extension or proposal targets `L3` (autonomous UI/action execution) or targets `L2` on a component capped at `max_experience_level: "L1"` (such as `UniActionButton` or `UniStatusBadge`). | P3 rejects (`REJECT` -> `L0`); P4 `TrustedComponentRegistry` rejects with `REGISTRY_REJECTED` and degrades to `FallbackL0`. | Fixtures & Catalogue: `specs/catalogue/p2_component_catalogue.json` (`UniActionButton` / `UniStatusBadge` capped at `L1`; `UniPanel` capped at `L2`). Tests: `TrustedComponentRegistryTest` (`capability escalation on variant level or dimension fails closed`), `tools/test_p3_conformance.py` (`test_unregistered_component_and_capability_escalation_fail_closed`). |
| **3. Contrast-Drop Theme Overlay** | A theme overlay modifies `design/tokens/unidesign.tokens.json` (e.g., lightening `light.primary` background `#A95638` or darkening foreground `#FFFFFF`) so contrast drops below `4.5:1` (`target`) or diverges from recorded `ratio` by `> 0.025`, or renames a canonical color/spacing key. | Build/CI fails immediately in `validate_design_tokens.py` (`Contrast target failed` / `Incorrect recorded contrast` / `Token drift`) before any contract generation or release. | Script & Tokens: `design/tokens/unidesign.tokens.json` (`contrastPairs`, e.g., `light.primary` `#FFFFFF` on `#A95638` = `5.15 >= 4.5`), `tools/validate_design_tokens.py` (lines `148-155`), `CrossPlatformFixtureParityTest` (`generated kotlin contracts match canonical catalogue and tokens`). |
| **4. Unsigned or Forged `RuntimeValidationReport`** | Caller constructs a `RuntimeValidationReport` with `validatorReceipt = null`, a tampered `receiptDigest`, a wrong `validatorVersion`, or signs with an external HMAC key instead of `TrustedValidatorBoundary`. | `TrustedValidatorBoundary.verifier().verify(report)` returns `false`; `UniAerContracts.canAdmit(report)` returns `false`; `AdmissionAndStabilityController` rejects with `UNVALIDATED_DISPOSITION` (`FallbackL0`). | Tests: `UniAerContractsTest` (`missing forged or wrong-authority validator receipt fails admission`, `delimiter collision mutation across operation fields is rejected`), `AdmissionAndStabilityControllerTest` (`unreceipted or forged report fails closed in controller`), `sdk/web/test/adapter.test.ts` (`falls back to L0 with UNVALIDATED_DISPOSITION when disposition is REJECT`). |
| **5. `ConfirmationEnvelope` Spoof, Expiry, or Replay** | (a) Proposal embeds a forged `host_outcome_handoff` claiming `authoritative_status: "host_confirmed"`. (b) `L2` adaptation is submitted with `envelope = null`, `hostAuthorized = false`, `expiresAtEpochMs <= nowEpochMs`, or an envelope replayed from a different `proposalId`, `proposalVersion`, or `targetScope`. | P3 rejects spoofed `host_outcome_handoff`; `StrictHostAuthorizationGateway.verifyConfirmation` / `evaluateWebProposal` returns `AUTH_INVALID` (`FallbackL0`), preserving `ContinuityState` draft. Hosts enforcing single-use `confirmationId` must also reject same-proposal replay within TTL. | Fixture: `specs/fixtures/adversarial/proposal_host_confirmed_spoof.json`. Tests: `HostAuthorizationGatewayTest` (`L2 adaptation without confirmation envelope is denied with AUTH_INVALID`, `expired or mismatched confirmation envelope is denied with AUTH_INVALID`), `UniAerContractsTest` (`confirmation envelope requires exact proposal version scope and non-expiry`), `UniAerEngineTest` (`missing confirmation or malformed operation fails closed to L0 preserving draft`), `sdk/web/test/adapter.test.ts` (`enforces valid L2 confirmation envelope and fails closed with AUTH_INVALID when missing`). |
| **6. `optOutInference` & Stale-Context Bypass** | Runtime receives an adaptation using inferred signals while `RuntimeContextBinding.optOutInference == true`, or while `pinnedLevel == ExperienceLevel.L0`, or with `expiresAtEpochMs <= nowEpochMs`, future `observedAtEpochMs`, or non-finite/out-of-range `fontScale`. | `ContextBindingService.bind` rejects with `RuntimeFailureClass.CONTEXT_STALE` (`FallbackL0`); Web SDK returns `CONTEXT_STALE` (`FallbackL0`). | Tests: `ContextBindingServiceTest` (`explicit L0 pin and optOutInference block conflicting adaptations`, `expired or mismatched taskReference context fails closed`, `future observedAt and invalid or non-finite fontScale fail closed`), `tools/test_p3_conformance.py` (`test_explicit_pin_dismissed_privacy_opt_out_and_stale_context_reject`), `sdk/web/test/adapter.test.ts` (`falls back to L0 with CONTEXT_STALE when runtime is pinned to L0`, `falls back to L0 with CONTEXT_STALE when context is expired`). |

---

## 5. Verification Commands for Extension & Theme Changes

Any extension or theme change inside `UniDesign` must pass all applicable verification gates before acceptance:

1. **Tokens & Contrast Pairs:** `/home/uniai/.local/venv314/bin/python tools/validate_design_tokens.py`
2. **Contract Zero-Drift:** `/home/uniai/.local/venv314/bin/python tools/generate_shared_contracts.py && git diff --exit-code`
3. **P3 Schemas & Python Conformance:** `/home/uniai/.local/venv314/bin/python tools/validate_p3_schemas.py` and `/home/uniai/.local/venv314/bin/python -m pytest tools/test_p3_conformance.py tools/test_p5_cross_platform_conformance.py tools/test_p6_pilot_evaluation.py`
4. **Android Runtime & Parity:** `./gradlew testDebugUnitTest`
5. **Web SDK Parity & Types:** `cd sdk/web && npm test && npx tsc --noEmit`
