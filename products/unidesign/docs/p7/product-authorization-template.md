# UniDesign `P7.4` Product Authorization Template (`P7.4-AUTH-<PRODUCT>`)

> **STATUS: TEMPLATE ONLY — NOT AN AUTHORIZATION / DOES NOT APPROVE ANY PRODUCT**

**Version:** `0.1.0`  
**Owner:** `SOFTWARE_ARCHITECTURE_PRIME` / `UNICORTEX_EXECUTIVE_PRIME`  
**Governing Policy:** [`ecosystem-adoption-policy.md`](ecosystem-adoption-policy.md) · [`consumer-domain-mapping.md`](consumer-domain-mapping.md) · [`adoption-kits-and-migration.md`](adoption-kits-and-migration.md) · [`versioning-and-compatibility-policy.md`](versioning-and-compatibility-policy.md)

---

## 1. Non-Authorization & Zero-Touch Notice

1. This document is a **blank governance template only**. Filling or storing this template inside `UniDesign` does **not** grant write access, migration approval, or rollout authority for any external product.
2. **Strict `UniRetail` & `UniMed` Protection:** `UniRetail` and `UniMed` remain **strictly untouched** (zero reads, zero writes, zero migrations, zero cross-repo branches) unless and until a **separate, fully filled, explicitly scoped, and signed authorization record** (`P7.4-AUTH-UNIRETAIL` or `P7.4-AUTH-UNIMED`) exists and the applicable P7.0–P7.3 technical prerequisites are verified. Human-study sign-off gates P7.6 external preview, not P7.4.
3. No blanket or multi-product authorizations are permitted. Each candidate product requires its own independent `P7.4-AUTH-<PRODUCT>` record.

---

## 2. Authorization Record Metadata (`P7.4-AUTH-<PRODUCT>`)

| Field | Value *(Replace `<...>` in a separate signed record)* |
|---|---|
| **Authorization ID** | `P7.4-AUTH-<PRODUCT>` |
| **Record Status** | `TEMPLATE ONLY — NOT AN AUTHORIZATION / DOES NOT APPROVE ANY PRODUCT` |
| **Candidate Product Name** | `<PRODUCT_NAME>` *(e.g. `UniCortex`, `UniRetail`, `UniMed`)* |
| **Approving Product Owner** | `<PRODUCT_OWNER_NAME_AND_ROLE>` |
| **Target Platform(s)** | `<Android (Kotlin/Compose) | Web (TypeScript WebRenderPlan)>` *(Desktop `NO-GO` per `P5.4`)* |
| **Prerequisite Gates Verified** | `[ ] P7.2/P7.3 Parity & Version Pin Verified` · `[ ] Exact product scope and owner approved` |

---

## 3. Target Repository & Path Scope

| Scope Dimension | Specification |
|---|---|
| **Exact Target Repository** | `<ABSOLUTE_OR_CANONICAL_REPO_URL_OR_PATH>` *(single repository only)* |
| **Target Branch / Ref** | `<EXPLICIT_BRANCH_NAME>` *(never `main`/`master` directly without separate release approval)* |
| **Allowed Path Scope (Allowlist)** | `<EXPLICIT_GLOB_OR_DIRECTORY_LIST>` *(e.g., `ui/adaptive/**`, `design/tokens/**`)* |
| **Excluded / Protected Paths (Denylist)** | `<DOMAIN_LEDGER_TAX_AUTH_PERSISTENCE_PATHS>` *(e.g., billing/paise math, GST/e-Invoice, auth, DB migrations, hardware drivers)* |

---

## 4. Purpose, Allowed Actions & Forbidden Actions

### 4.1 Explicit Purpose
- **Stated Purpose:** `<CONCRETE_BOUNDED_GOAL_FOR_THIS_PILOT_OR_INTEGRATION>`
- **Adaptive Eligibility Ceiling:** Bounded strictly to `L0`–`L2` (`L3` must fail closed to `L0`).

### 4.2 Allowed Actions
- `<LIST_EXACT_PERMITTED_ACTIONS>` (e.g., wire `UniDesignAndroidSdk` or `@unidesign/web-sdk` at pinned contract version `<X.Y.Z>` inside the allowed path scope).
- Configure host-owned `ConfirmationEnvelope` / `WebConfirmationEnvelope` issuance and `RuntimeContextBinding` PII/retention filtering.
- Run read-only conformance, parity, and `L0` fallback verification suites inside the target repository.

### 4.3 Forbidden Actions (Non-Negotiable)
- **No Cross-Repo Blanket Writes:** Strictly forbidden to access, read, or modify any repository other than the single **Exact Target Repository** named in Section 3.
- **No Out-of-Scope Path Edits:** Strictly forbidden to modify files outside the **Allowed Path Scope** allowlist.
- **No Host Business-Rule Takeover (`P7-RULE-02`):** UniDesign must never own, alter, or bypass host domain logic, pricing/paise ledger math (`ACC-001`), GST/regulatory rules, user permissions, `ConfirmationEnvelope` signing, or persistence commits.
- **No `L0` Degradation or `L3` Bypass:** Strictly forbidden to remove `L0` baseline usability, disable `optOutInference`, or enable `L3` adaptation.
- **No Unapproved Rollout:** Strictly forbidden to ship to production or external users before the applicable P7.6 external-preview study and support gates pass.

---

## 5. Timebox, Expiry & Revocation / Rollback Conditions

| Control | Specification |
|---|---|
| **Effective From (UTC)** | `<YYYY-MM-DDTHH:MM:SSZ>` |
| **Expiry Timestamp (UTC)** | `<YYYY-MM-DDTHH:MM:SSZ>` *(Authorization automatically becomes void after this timestamp; no silent renewal)* |
| **Revocation Triggers** | Immediate revocation upon: (1) any scope/path violation, (2) any host business-rule or `ConfirmationEnvelope` boundary breach, (3) `L0` fallback or `revertToBaseline` regression, (4) contract drift/parity failure, or (5) verbal/written withdrawal by the Approving Product Owner or Founder. |
| **Rollback Condition & Procedure** | Host reverts integration branch/commit and invokes `revertToBaseline` / `L0` fallback with zero loss of user draft, selection, scroll continuity, or persisted business data. |

---

## 6. Written Approval & Sign-Off Block

> **Do not sign this template file directly.** Copy to a product-specific authorization record (`P7.4-AUTH-<PRODUCT>.md`) and complete all fields before execution.

- **Approving Product Owner:** `<NAME / ROLE>`
  - **Signature / Explicit Written Confirmation:** `<PENDING — NOT SIGNED>`
  - **Date (UTC):** `<YYYY-MM-DDTHH:MM:SSZ>`
- **UniDesign Architecture Reviewer:** `<NAME / ROLE>`
  - **Signature / Explicit Written Confirmation:** `<PENDING — NOT SIGNED>`
  - **Date (UTC):** `<YYYY-MM-DDTHH:MM:SSZ>`
- **Founder Final Gate (Required for `UniRetail` / `UniMed` / Production Pilots):** `Shoeb Ahmad`
  - **Signature / Explicit Written Confirmation:** `<PENDING — NOT SIGNED>`
  - **Date (UTC):** `<YYYY-MM-DDTHH:MM:SSZ>`
