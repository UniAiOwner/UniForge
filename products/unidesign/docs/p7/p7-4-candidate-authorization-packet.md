# UniDesign `P7.4` Candidate Authorization Packet (`P7.4-AUTH-CANDIDATE`)

> **STATUS: DRAFT PACKET FOR FOUNDER REVIEW — NO HOST PRODUCT SELECTED / NOT AUTHORIZED (PENDING WRITTEN SIGN-OFF)**
> **Correction Note:** `UniCortex` is a shared intelligence layer, **not** a standalone UniDesign consumer host app. A real `P7.4` host product candidate has **not** been selected yet.

**Version:** `0.1.0`  
**Prepared By:** `SOFTWARE_ARCHITECTURE_PRIME`  
**Governing Policy & References:** [`product-authorization-template.md`](product-authorization-template.md) · [`consumer-domain-mapping.md`](consumer-domain-mapping.md) · [`ecosystem-adoption-policy.md`](ecosystem-adoption-policy.md) · [`adoption-kits-and-migration.md`](adoption-kits-and-migration.md) · [`versioning-and-compatibility-policy.md`](versioning-and-compatibility-policy.md) · [`gate-execution-register.md`](gate-execution-register.md)

---

## 1. Non-Authorization & Zero-Touch Notice

1. This document is a **draft candidate authorization packet** prepared strictly inside `UniDesign` for Founder (`Shoeb Ahmad`) review and explicit written sign-off. Storing this draft inside `UniDesign` does **not** grant write access, migration approval, or rollout authority for `UniCortex` or any other repository.
2. **Strict `UniRetail` & `UniMed` Exclusion:** `UniRetail` and `UniMed` remain **strictly excluded and untouched** (zero reads, zero writes, zero migrations, zero cross-repo branches) under this packet. Authorization of `UniCortex` (`P7.4-AUTH-UNICORTEX`) never transfers or implies authorization for `UniRetail`, `UniMed`, or any other consumer product.
3. **Human-Study Gate Clarification:** Per [`gate-execution-register.md`](gate-execution-register.md), `P7.6-UX-01/02` (live operator study, `N >= 5`) gates `P7.6` external preview, not an authorized `P7.4` first-party internal pilot.

---

## 2. Authorization Record Metadata (`P7.4-AUTH-UNICORTEX`)

| Field | Specification |
|---|---|
| **Authorization ID** | `P7.4-AUTH-<PRODUCT>` *(Template / Draft — host product unselected)* |
| **Record Status** | `DRAFT PACKET FOR FOUNDER REVIEW — NO HOST PRODUCT SELECTED / NOT AUTHORIZED` |
| **Candidate Product Name** | `<UNSELECTED — AWAITING FOUNDER SELECTION>` *(Note: `UniCortex` is a shared intelligence layer, not a consumer host app)* |
| **Approving Product Owner** | `<UNASSIGNED — PRODUCT OWNER OF SELECTED HOST APP>` *(Subject to Founder `Shoeb Ahmad` final gate)* |
| **Founder Final Gate** | `Shoeb Ahmad` *(Founder)* |
| **Target Platform(s)** | `Android (Kotlin/Compose via UniDesignAndroidSdk)` and `Web (TypeScript WebRenderPlan via @unidesign/web-sdk + host-owned React renderer)` *(Desktop remains `NO-GO` per `P5.4`)* |
| **Pinned Contract Versions** | `UniDesignAndroidSdk` `0.1.0` · `@unidesign/web-sdk` `0.1.0` · `schema_version` `0.1.0` · `catalogue_version` `0.1.0` · `unidesign.tokens.json` `0.2.0` (`SUPPORTED_SCHEMA_MAJOR = 0`) |
| **Prerequisite Gates Verified** | `[x] P7.0–P7.3 & P7.5 Technical/Governance Gates` · `[ ] Written Product Owner & Founder Sign-Off` |

---

## 3. Target Scope & Boundaries

| Scope Dimension | Specification |
|---|---|
| **Exact Target Product Slice** | `UniCortex` — Task triage & approval queue UI slice only *(single-product first-party pilot; exact target repository path & branch to be locked at sign-off)* |
| **Target Branch / Ref** | `<PENDING_SIGN_OFF: dedicated feature/pilot branch; never main/master directly>` |
| **Allowed Path Scope (Allowlist)** | Dedicated `UniCortex` UI adaptive/triage queue slice paths only (token binding, `UniversalAppShell`, `UniPanel`, `UniStatusBadge`, `UniDataRow`, `UniMetricCard`, `SafeAdaptiveComponentRenderer` / `WebRenderPlan` host adapter wiring) |
| **Excluded / Protected Paths (Denylist)** | All agent dispatch logic, cognitive memory DBs (`brain_memory.db` / HippoRAG), model execution/inference runtimes, `ConfirmationEnvelope` cryptographic signing internals, user permissions/RBAC, persistence commits, and **all non-`UniCortex` repositories (strictly excluding `UniRetail` and `UniMed`)** |
| **Strict Cross-Product Exclusion** | `UniRetail` (POS/ACC-001 paise ledger/GST/thermal print) and `UniMed` (GS1/Rule 96(5)/Schedule H1/NDPS) are **100% out of scope and zero-touch** |

---

## 4. Purpose, Allowed Actions & Forbidden Actions

### 4.1 Explicit Purpose
- **Stated Purpose:** Validate incremental `UniDesign` adoption (`ICEA/UDES`) in a bounded first-party `UniCortex` task triage & approval queue slice across Android Compose (`UniDesignAndroidSdk`) and/or Web (`@unidesign/web-sdk` `WebRenderPlan`), proving zero-drift contract consumption, host-owned `ConfirmationEnvelope` gating, and lossless `L0` fallback.
- **Adaptive Eligibility Ceiling:** Bounded strictly to `L0`–`L2`. Any `L3` proposal, stale/invalid context, or version mismatch **must fail closed to `L0`**.

### 4.2 Allowed Actions (Only After Written Sign-Off)
1. Wire `UniDesignAndroidSdk` (`0.1.0`) and/or `@unidesign/web-sdk` (`0.1.0`) at pinned contract `schema_version = 0.1.0` / `catalogue_version = 0.1.0` strictly inside the approved `UniCortex` triage & approval queue slice paths.
2. Bind Warm Editorial tokens (`unidesign.tokens.json` `0.2.0`), `UniversalAppShell`, `UniPanel`, `UniStatusBadge`, and `SafeAdaptiveComponentRenderer` (or host-owned React renderer consuming `WebRenderPlan`).
3. Configure host-owned `HostAuthorizationGateway` / `ConfirmationEnvelope` / `WebConfirmationEnvelope` issuance and host-enforced `RuntimeContextBinding` PII stripping & TTL/retention filtering (`P7-GAP-01`, `P7-GAP-02`).
4. Execute read-only conformance, contract parity, accessibility (`48dp` touch target, contrast, reduced-motion), and `L0` / `revertToBaseline` rollback verification suites inside the target slice.

### 4.3 Forbidden Actions (Non-Negotiable)
1. **No Cross-Repo Blanket Writes (`P7-RULE-03`):** Strictly forbidden to read, access, or modify `UniRetail`, `UniMed`, or any repository outside the single approved `UniCortex` target slice.
2. **No Out-of-Scope Path Edits:** Strictly forbidden to modify files outside the approved triage & approval queue allowlist.
3. **No Host Business-Rule, Permission, or Transaction Takeover (`P7-RULE-02`):** UniDesign must never own, alter, or bypass `UniCortex` agent dispatch, business rules, user permissions, `ConfirmationEnvelope` signing/authorization, or persistence/transaction commits.
4. **No `L0` Degradation or `L3` Bypass:** Strictly forbidden to remove `L0` baseline usability, disable `optOutInference`, weaken fail-closed checks, or enable `L3` adaptation.
5. **No Unapproved External Rollout:** Strictly forbidden to ship to external users or claim `P7.6` external-preview readiness before `P7.4-01`, `P7.6-UX-02` (`N >= 5` study), and support/security gates pass.

---

## 5. Pre-Flight Technical & Governance Checks (Verified Inside `UniDesign`)

| Check / Gate | Status | Verified Evidence Source (Inside `UniDesign`) |
|---|---|---|
| **`P7.0` Ecosystem Adoption Policy** | `PASS` | [`ecosystem-adoption-policy.md`](ecosystem-adoption-policy.md) (`P7.0-01`) |
| **`P7.1` Consumer-Domain Fit Mapping** | `PASS` | [`consumer-domain-mapping.md`](consumer-domain-mapping.md) (`P7.1-01`; `UniCortex` marked `READY FOR P7.4 PLANNING`; `UniRetail`/`UniMed` deferred/untouched) |
| **`P7.2` Adoption Kits & Migration Playbook** | `PASS` | [`adoption-kits-and-migration.md`](adoption-kits-and-migration.md) (`P7.2-01`) |
| **`P7.3` Versioning & Compatibility Policy** | `PASS` | [`versioning-and-compatibility-policy.md`](versioning-and-compatibility-policy.md) (`P7.3-01`; strict `SUPPORTED_SCHEMA_MAJOR = 0` fail-closed) |
| **`P7.5` Extension & Theme Governance** | `PASS` | [`extension-and-theme-governance.md`](extension-and-theme-governance.md) (`P7.5-01`) |
| **Physical Device Android Suite (`RMX3998`)** | `46/46 PASS` | `app/build/outputs/androidTest-results/connected/debug/TEST-RMX3998 - 16-_app-.xml` (`RMX3998`, Android 16 / API 36; `0` failures, `0` errors, `0` skipped per `docs/p4/p4-exit-report.md` & `docs/p6/p6-exit-report.md`) |
| **JVM / Robolectric Suite** | `60/60 PASS` | `docs/p4/p4-exit-report.md` & `docs/p5/p5-exit-report.md` (`60/60` JVM/Robolectric tests, cross-platform parity & registry/runtime gates) |
| **Python Conformance Suite** | `14/14 PASS` | `docs/p5/p5-exit-report.md` & `PLANNING/unidesign_master_dag.json` (`14/14` `pytest` conformance tests) |
| **Web TypeScript SDK Suite** | `8/8 PASS` | `docs/p5/p5-exit-report.md` & `PLANNING/unidesign_master_dag.json` (`8/8` Web TS tests + `tsc --noEmit` pass) |

---

## 6. Timebox, Expiry & Revocation / `L0` Rollback Plan

| Control | Specification |
|---|---|
| **Effective From (UTC)** | `<PENDING — SET AT SIGN-OFF (YYYY-MM-DDTHH:MM:SSZ)>` |
| **Expiry Timestamp (UTC)** | `<PENDING — SET AT SIGN-OFF (Max 14-day bounded pilot window; automatically void after expiry, no silent renewal)>` |
| **Revocation Triggers** | Immediate automatic revocation upon: (1) any scope/path violation or unauthorized access to `UniRetail`/`UniMed`/other repos, (2) any host business-rule, permission, or `ConfirmationEnvelope` boundary breach, (3) any `L0` fallback or `revertToBaseline` regression, (4) any contract drift or major-version parity failure, or (5) verbal/written withdrawal by `UNICORTEX_EXECUTIVE_PRIME` or Founder `Shoeb Ahmad`. |
| **`L0` Rollback Plan** | 1. Invoke `revertToL0` / `revertWebToL0` (`revertToBaseline`) at runtime to immediately drop adaptive `RenderPlan` overlays while preserving `ContinuityState` (`taskReference`, `selectedRecordId`, `draftText`, `scrollOffset`, `progressFraction`) with zero data loss.<br>2. If integration-level rollback is required, revert the dedicated `UniCortex` pilot branch/commit so the host returns cleanly to its pre-pilot `L0` baseline with zero impact on persisted cognitive memory, dispatch queues, or permissions. |

---

## 7. Founder & Owner Sign-Off Block

> **Execution of `P7.4-AUTH-UNICORTEX` is strictly blocked until all three sign-offs below are explicitly completed.**

- **Approving Product Owner (`UniCortex`):** `UNICORTEX_EXECUTIVE_PRIME`
  - **Signature / Explicit Written Confirmation:** `<PENDING — NOT SIGNED>`
  - **Date (UTC):** `<YYYY-MM-DDTHH:MM:SSZ>`
- **UniDesign Architecture Reviewer:** `SOFTWARE_ARCHITECTURE_PRIME`
  - **Signature / Explicit Written Confirmation:** `<PENDING — NOT SIGNED>`
  - **Date (UTC):** `<YYYY-MM-DDTHH:MM:SSZ>`
- **Founder Final Gate:** `Shoeb Ahmad`
  - **Signature / Explicit Written Confirmation:** `<PENDING — NOT SIGNED>`
  - **Date (UTC):** `<YYYY-MM-DDTHH:MM:SSZ>`
