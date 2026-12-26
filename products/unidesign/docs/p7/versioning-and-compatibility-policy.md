# UniDesign Versioning & Compatibility Policy (`P7.3-01`)

**Version:** `0.1.0`  
**Owner:** `SOFTWARE_ARCHITECTURE_PRIME`  
**Status:** Enforced Governance Policy for UniDesign Ecosystem (`P7`)  
**Governing Plans & Policies:** [`P7_EXECUTION_PLAN.md`](../plan/P7_EXECUTION_PLAN.md) · [`ecosystem-adoption-policy.md`](./ecosystem-adoption-policy.md) · [`sdk-release-and-versioning.md`](../p5/sdk-release-and-versioning.md)

---

## 1. Purpose & Scope

This policy defines Semantic Versioning (`MAJOR.MINOR.PATCH`), cross-surface compatibility enforcement, deprecation windows, `L0` fallback guarantees, emergency security patch backports, and objectively testable CI/local compatibility gates for all UniDesign artifacts consumed by host products.

This document governs `UniDesign` artifacts only; consuming product repositories are never modified under this policy (`P7-RULE-03`).

---

## 2. SemVer Policy (`MAJOR.MINOR.PATCH`) by Surface

All versioned UniDesign surfaces follow `MAJOR.MINOR.PATCH`. While the ecosystem is in `0.x.y` pre-1.0 stabilization, **major-version equality is still enforced strictly** (`0 == 0`; any `1.x.y` or `2.x.y` mismatch fails closed).

| Surface | Canonical Path(s) | Current Version | `MAJOR` Bump (Breaking) | `MINOR` Bump (Additive / Backward-Compatible) | `PATCH` Bump (Non-Breaking Fix) |
|---|---|---|---|---|---|
| **UDES JSON Schemas** | `specs/**/*.schema.json` | `0.1.0` | Removing/renaming required properties, tightening `additionalProperties` / enum constraints, changing `L0` fallback semantics, or altering `op_type` / `disposition` contracts. | Adding optional properties, new `finding-codes.yaml` codes, or new non-breaking enum values when consumers ignore unknown optional metadata. | Documentation clarifications, regex/format tightening that only rejects previously invalid inputs, or non-functional schema metadata fixes. |
| **Design Tokens** | `design/tokens/unidesign.tokens.json` | `0.2.0` (`p2-candidate`) | Renaming or removing existing color, spacing, `radiusDp`, motion, or typography role keys expected by `validate_design_tokens.py` or `UniDesignTheme.kt`. | Adding new semantic token roles, new theme modes, or additive spacing/radius keys while preserving all existing keys. | Adjusting token values (hex colors, dp/sp values) for WCAG contrast or optical balance without changing key names or types. |
| **Generated Shared Contracts** | `app/src/main/java/com/unidesign/sdk/android/GeneratedSharedContracts.kt`, `sdk/web/src/generated_contracts.ts` | Derived (`schema_version: 0.1.0`, `catalogue_version: 0.1.0`) | Regenerated from a `MAJOR` change in `p2_component_catalogue.json`, `finding-codes.yaml`, or `unidesign.tokens.json`, or breaking signature changes in `tools/generate_shared_contracts.py`. | Regenerated from additive components, new optional capability fields, or new token roles. | Regenerated from `PATCH`-level token value adjustments or non-breaking catalogue metadata updates. **Never edited manually.** |
| **P4 `UniAerEngine` Runtime** | `app/src/main/java/com/unidesign/showcase/runtime/UniAerEngine.kt`, `TrustedComponentRegistry.kt` | `SUPPORTED_SCHEMA_MAJOR = 0` | Changing `UniAerRuntimeInput`, `UniAerDecision`, `ConfirmationEnvelope`, `RuntimeContextBinding`, or `SUPPORTED_SCHEMA_MAJOR` admission rules. | Adding new optional runtime telemetry/audit fields or supporting an additional additive `MINOR` schema/catalogue capability. | Bug fixes in admission, staleness checks, continuity preservation, or security hardening that preserve existing contracts. |
| **P5 Platform SDKs** | `UniDesignAndroidSdk` (`app/src/main/java/com/unidesign/sdk/android/UniDesignAndroidSdk.kt`), `@unidesign/web-sdk` (`sdk/web/package.json`) | `0.1.0` | Breaking public method/function signatures (`applyProposal`, `evaluateWebProposal`, `revertWebToL0`), changing `ContinuityState` structure, or dropping a supported platform target. | Adding new helper APIs, optional configuration fields, or bundling an updated `MINOR` `GeneratedSharedContracts` / `generated_contracts.ts`. | Bug fixes, dependency security updates, or bundling a `PATCH` contract regeneration with zero public API changes. |

---

## 3. Compatibility Matrix & Enforced Major-Match Rules

Cross-surface version compatibility is **fail-closed**. Any unknown, missing, unparseable, or mismatched major version must reject adaptation and preserve `L0` baseline usability.

### 3.1 Version Fields & Enforced Validators

| Version Field | Source / Carrier | Enforced By | Exact Behavior on Mismatch / Invalid Value | Existing Test Evidence |
|---|---|---|---|---|
| `schema_version` | `specs/catalogue/p2_component_catalogue.json`, proposal JSON, `RuntimeValidationReport.schemaVersion`, `WebRuntimeInput.schemaVersion` | `tools/p3_validator.py`, `P3PilotProposalValidator.kt`, `TrustedComponentRegistry.resolveForReport`, `sdk/web/src/adapter.ts` (`evaluateWebProposal`) | Python/Kotlin P3 emits `P3_VERSION_UNSUPPORTED` (`disposition = REJECT`, `fallback_level = L0`). P4/Android & Web SDK reject with `VERSION_MISMATCH` and return `FallbackL0`. | `TrustedComponentRegistryTest` (`major version mismatch fails closed with VERSION_MISMATCH`), `tools/test_p3_conformance.py` (`P3_VERSION_UNSUPPORTED`), `CrossPlatformFixtureParityTest` |
| `catalogue_version` | `specs/catalogue/p2_component_catalogue.json`, proposal JSON, `RuntimeValidationReport.catalogueVersion`, `WebRuntimeInput.catalogueVersion` | `tools/p3_validator.py`, `P3PilotProposalValidator.kt`, `TrustedComponentRegistry.resolveForReport`, `sdk/web/src/adapter.ts` (`evaluateWebProposal`) | Must match major version of loaded `TrustedComponentRegistry` / `CATALOGUE_VERSION`. Mismatch emits `P3_VERSION_UNSUPPORTED` in P3 and `VERSION_MISMATCH` (`FallbackL0`) in P4/Web SDK. | `TrustedComponentRegistryTest` (`reportFor(valid, catalogueVer = "2.0.0")` -> `RuntimeFailureClass.VERSION_MISMATCH`), `CrossPlatformFixtureParityTest` |
| `policy_version` | Proposal JSON, `RuntimeValidationReport.policyVersion` | `tools/p3_validator.py`, `P3PilotProposalValidator.kt`, `TrustedComponentRegistry.resolveForReport` | Major version must equal `0` (`UniAerContracts.SUPPORTED_SCHEMA_MAJOR`). Unsupported major version emits `P3_VERSION_UNSUPPORTED` in P3 and `VERSION_MISMATCH` (`FallbackL0`) in P4. | `TrustedComponentRegistry.kt` (`"Policy major version unsupported"`), `P3PilotProposalValidator.kt` (`"P3_VERSION_UNSUPPORTED"`), `tools/test_p3_conformance.py` |
| `contractVersion` (`contract_version`) | Each component entry in `p2_component_catalogue.json` (`RegisteredComponent.contractVersion`) | `TrustedComponentRegistry.resolveForReport` | Each targeted component's `contractVersion` major must equal `UniAerContracts.SUPPORTED_SCHEMA_MAJOR`. Incompatible component contract rejects with `RuntimeFailureClass.VERSION_MISMATCH` (`FallbackL0`). | `TrustedComponentRegistry.kt` (`"Component '${comp.componentId}' contractVersion '${comp.contractVersion}' is incompatible"`) |

### 3.2 Compatibility Matrix (Current Baseline)

| Consumer SDK / Runtime | Supported `schema_version` Major | Supported `catalogue_version` Major | Supported `policy_version` Major | Supported Component `contractVersion` Major | On Minor Skew (`0.1.x` vs `0.2.x`) |
|---|---|---|---|---|---|
| **Python P3 Validator (`tools/p3_validator.py`)** | `0.x.y` | `0.x.y` | `0.x.y` | N/A (validates capability & lifecycle) | Accepted if schema/catalogue rules pass |
| **Kotlin P3 (`P3PilotProposalValidator.kt`)** | `0.x.y` | `0.x.y` | `0.x.y` | Checked via `TrustedComponentRegistry` | Accepted if strict allowlist & rules pass |
| **P4 `UniAerEngine` + `UniDesignAndroidSdk` (`0.1.0`)** | `0.x.y` | `0.x.y` | `0.x.y` | `0.x.y` | Accepted; unknown components/variants fail closed to `L0` |
| **`@unidesign/web-sdk` (`0.1.0`)** | `0.x.y` | `0.x.y` | Enforced upstream in P3 | Checked via `TRUSTED_COMPONENT_CATALOGUE` | Accepted; unsupported platform/component falls back to `L0` |

---

## 4. Deprecation & Security-Patch Policy

### 4.1 Deprecation Notice Windows
- **Pre-1.0 (`0.x.y`):** Minimum **1 minor release** deprecation notice (or **14 calendar days**, whichever is longer) in release notes and consumer migration notes before removing a schema field, token key, or SDK API.
- **Post-1.0 (`>= 1.0.0`):** Minimum **1 full minor release cycle and 30 calendar days** deprecation notice before any `MAJOR` removal.
- **Component Catalogue Lifecycle (`lifecycle_status: "deprecated"`):**
  - Per `TrustedComponentRegistry.resolveForReport` (`comp.lifecycleStatus != ComponentLifecycleStatus.ACTIVE`), any component marked `deprecated` is **immediately rejected** in strict runtime admission with `RuntimeFailureClass.REGISTRY_REJECTED` (verified by `TrustedComponentRegistryTest`: `deprecated component is rejected`).
  - Therefore, before marking an active component `deprecated` in `p2_component_catalogue.json`, maintainers must either provide a non-deprecated replacement component in the preceding `MINOR` release or ensure consumers gracefully accept `L0` fallback for proposals targeting that component.

### 4.2 `L0` Fallback Guarantees During Breaking Transitions
During any `MAJOR` schema, catalogue, token, or SDK transition:
1. **Zero Broken Baseline:** Every consuming screen must remain 100% functional at `L0` (`ExperienceLevel.L0`) with zero adaptive proposals applied.
2. **Fail-Closed Version Skew:** If a producer emits a `MAJOR` version ahead of or behind the consumer's `UniAerEngine` / SDK, runtime admission **must** return `FallbackL0` (`VERSION_MISMATCH`) rather than throwing an unhandled exception or rendering partial state.
3. **Continuity Preservation:** Every version-triggered `FallbackL0` or `revertToBaseline` / `revertWebToL0` transition **must** preserve `ContinuityState` (`taskReference`, `userEnteredDrafts` / `draft`, `focusTargetId`, `scrollAnchorId`, `currentProgress`).

### 4.3 Emergency Security Patch Backport Rules
When a security vulnerability or safety bypass is discovered (e.g., capability escalation, PII leakage in context/audit, stale-context bypass, or `ConfirmationEnvelope` replay/tampering):
1. **Severity & SLA:** Critical/High safety bypasses trigger an immediate `PATCH` release on the current active release line and any supported previous `MAJOR` line within its maintenance window.
2. **Zero-Breaking-Change Constraint:** Security backports must not introduce `MAJOR` API or schema changes; if a stricter validation rule rejects previously accepted unsafe inputs, it is permitted as a `PATCH` security fix and must be documented in the release's migration notes.
3. **Mandatory Adversarial Regression Gate:** Every security patch must add at least one reproducible adversarial fixture under `specs/fixtures/adversarial/` (or unit test in `TrustedComponentRegistryTest` / `adapter.test.ts`) and pass all compatibility gates in Section 5 before tagging.

---

## 5. Objectively Testable Compatibility Gates

A release or PR touching schemas, tokens, contracts, P3/P4 runtime, or P5 SDKs is **blocked** unless all applicable gates below pass with zero drift and zero suppressed warnings:

| Gate | Command | What It Verifies | Failure Condition |
|---|---|---|---|
| **1. Shared Contract Regeneration & Zero-Drift** | `/home/uniai/.local/venv314/bin/python tools/generate_shared_contracts.py` followed by `git diff --exit-code` (and `test_generated_web_and_kotlin_contracts_have_zero_drift` in `tools/test_p5_cross_platform_conformance.py`) | Byte-for-byte parity between `p2_component_catalogue.json`, `finding-codes.yaml`, `unidesign.tokens.json`, `GeneratedSharedContracts.kt`, and `sdk/web/src/generated_contracts.ts`. | Any uncommitted or manual drift in generated Kotlin or TypeScript contracts. |
| **2. P3 JSON Schema & Fixture Gate** | `/home/uniai/.local/venv314/bin/python tools/validate_p3_schemas.py` | All `specs/**/*.schema.json` (Draft 2020-12), `p2_component_catalogue.json`, `specs/fixtures/valid/*.json` accepted, and `specs/fixtures/invalid/*.json` rejected. | Any valid fixture rejected or invalid fixture accepted. |
| **3. Design Token Parity Gate** | `/home/uniai/.local/venv314/bin/python tools/validate_design_tokens.py` | `design/tokens/unidesign.tokens.json` light/dark colors, spacing, radii, motion, and typography roles match Android `UniDesignTheme.kt`. | Missing, renamed, or mismatched token role/value. |
| **4. Python P3/P5/P6 Conformance Suite** | `/home/uniai/.local/venv314/bin/python -m pytest tools/test_p3_conformance.py tools/test_p5_cross_platform_conformance.py tools/test_p6_pilot_evaluation.py` | `P3_VERSION_UNSUPPORTED` enforcement, zero contract drift, Python-to-Web-SDK handoff parity on all valid & adversarial fixtures, and `L0` continuity preservation. | Any failed assertion, unhandled exception, or adversarial fixture accepted. |
| **5. Android/Kotlin Parity & Unit Gate** | `./gradlew testDebugUnitTest` (includes `CrossPlatformFixtureParityTest`, `TrustedComponentRegistryTest`, `UniAerEngineTest`, `UniDesignAndroidSdkTest`) | `GeneratedSharedContracts` parity with canonical JSON, `VERSION_MISMATCH` on `schema_version`/`catalogue_version`/`policy_version`/`contractVersion`, deprecated rejection, and valid/adversarial fixture parity. | Any unit test failure or `@Suppress` introduction. |
| **6. Web SDK Unit Test Gate** | `cd sdk/web && npm test` | `evaluateWebProposal` version mismatch (`VERSION_MISMATCH`), `revertWebToL0`, continuity preservation, and capability enforcement in `sdk/web/test/adapter.test.ts`. | Any failing Node test case. |
| **7. Web SDK TypeScript Typecheck Gate** | `cd sdk/web && npx tsc --noEmit` | Strict TypeScript compilation across `sdk/web/src/generated_contracts.ts`, `sdk/web/src/adapter.ts`, and `sdk/web/test/adapter.test.ts`. | Any type error or contract signature mismatch. |

---

## 6. Consumer Changelog & Migration-Note Template

Every `UniDesign` release affecting consumers must include a changelog and migration note using the following template:

```markdown
## Release `vX.Y.Z` (YYYY-MM-DD)

### Surface Versions
- **UDES Schemas (`specs/**/*.schema.json`):** `X.Y.Z`
- **Design Tokens (`design/tokens/unidesign.tokens.json`):** `X.Y.Z`
- **Catalogue (`p2_component_catalogue.json`):** `X.Y.Z`
- **`UniDesignAndroidSdk` / `UniAerEngine`:** `X.Y.Z`
- **`@unidesign/web-sdk`:** `X.Y.Z`

### Summary of Changes
- **Breaking (`MAJOR`):** [List breaking schema, token, or SDK changes, or `None`.]
- **Added (`MINOR`):** [List new optional fields, components, tokens, or APIs.]
- **Fixed / Security (`PATCH`):** [List bug fixes or security backports and CVE/advisory IDs if applicable.]

### Deprecation Notices
- [Item deprecated, replacement path, and target removal version/date, or `None`.]

### `L0` Fallback & Compatibility Impact
- [Confirm whether `L0` baseline and `ContinuityState` remain unaffected, and note expected `VERSION_MISMATCH` / `P3_VERSION_UNSUPPORTED` behavior during mixed-version rollout.]

### Consumer Migration Steps
1. [Step-by-step upgrade instructions for Android (`UniDesignAndroidSdk`) and Web (`@unidesign/web-sdk`) consumers.]
2. [Required host-side `ConfirmationEnvelope` or `RuntimeContextBinding` adjustments, if any.]

### Verification Evidence
- `tools/generate_shared_contracts.py` (zero drift): PASS / FAIL
- `tools/validate_p3_schemas.py`: PASS / FAIL
- `tools/validate_design_tokens.py`: PASS / FAIL
- `pytest` (`test_p3_conformance.py`, `test_p5_cross_platform_conformance.py`, `test_p6_pilot_evaluation.py`): PASS / FAIL
- `./gradlew testDebugUnitTest` (`CrossPlatformFixtureParityTest`, `TrustedComponentRegistryTest`): PASS / FAIL
- `sdk/web`: `npm test` & `tsc --noEmit`: PASS / FAIL
```
