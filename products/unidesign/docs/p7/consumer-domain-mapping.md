# UniDesign Consumer-Domain Fit Mapping (`P7.1-01`)

**Version:** `0.1.0`  
**Owner:** `SOFTWARE_ARCHITECTURE_PRIME` / `PRODUCT_STRATEGY_PRIME`  
**Scope Boundary:** Authored strictly inside `UniDesign` from architecture contracts and P0–P6 specifications. **Zero** external consumer repositories (`UniRetail`, `UniMed`, `UniForge`, etc.) were accessed or modified.  
**Governing Policy:** [`ecosystem-adoption-policy.md`](ecosystem-adoption-policy.md) · [`P7_EXECUTION_PLAN.md`](../plan/P7_EXECUTION_PLAN.md)

---

## 1. Shared vs Domain-Specific Ownership Boundary

| Layer / Responsibility | UniDesign Shared Contract (`ICEA/UDES`) | Consumer Product Owned |
|---|---|---|
| **Visual Tokens & Shell** | `design/tokens/unidesign.tokens.json`, Warm Editorial palette, spacing/typography/radii, `UniversalAppShell` | Product navigation hierarchy, brand/storefront copy, workflow density defaults |
| **Components & Semantics** | Registered P2/P3 components (`UniPanel`, `UniStatusBadge`, `UniDataRow`, `UniMetricCard`, etc.) | Domain-specific screens, specialized hardware UIs (thermal printers, BLE/USB peripherals) |
| **Experience Intelligence** | P3 Intent/Context/Proposal schemas, `P3PilotProposalValidator`, `L0`–`L2` (`L3` fail-closed) | Intent generation triggers, domain priority rules, per-signal privacy/retention filtering |
| **Runtime Safety & Rollback** | P4 `UniAerEngine`, `SafeAdaptiveComponentRenderer`, `revertToBaseline` (presentation state) | `ConfirmationEnvelope` authorization, user permission checks, business transaction commits/rollbacks |
| **Platform SDKs** | P5 `UniDesignAndroidSdk` (Kotlin/Compose) & `@unidesign/web-sdk` (`WebRenderPlan` TS adapter) | Host app integration, React DOM/browser rendering layer (external to `@unidesign/web-sdk`) |

---

## 2. Candidate Consumer Fit Matrix

| Candidate Consumer | Target Platform(s) | Shared UDES Fit | Domain-Owned (Excluded from UniDesign) | Contract Gaps & Unknowns | Readiness Status & Owner |
|---|---|---|---|---|---|
| **UniCalculator V2** *(Selected `P7.4` First-Party Pilot)* | Android (`Kotlin + Jetpack Compose`) | Warm Editorial tokens, `UniPanel`/`UniStatusBadge`/adaptive shell wiring in `core/designsystem` & `feature/calculator` (`L0`–`L2`, `L3` fail-closed) | Calculator evaluation engine, history persistence, `ConfirmationEnvelope` / host controls, keystore & signing config | Needs signed `P7.4-AUTH-UNICALCULATOR-V2.md`, Android SDK version pin check, and preservation of existing dirty working-tree files | **SELECTED CANDIDATE FOR `P7.4`** *(Awaiting Founder written sign-off on `docs/p7/P7.4-AUTH-UNICALCULATOR-V2.md`)* — Owner: Founder (`Shoeb Ahmad`) |
| **UniCortex** *(Shared intelligence layer — NOT a standalone consumer app)* | Shared AI / Cognitive Layer | Provides synthetic pilot context (`app/src/main/java/com/unidesign/pilot/unicortex/`) | Agent dispatch, cognitive memory DB, model execution | Not a standalone Android/Web consumer host app; cannot be used as the `P7.4` host product | **NOT A HOST PRODUCT** (Shared intelligence layer) — Owner: `UNICORTEX_EXECUTIVE_PRIME` |
| **UniRetail** *(Candidate retail POS)* | Android (Compose) + Web portal | Warm Editorial tokens, responsive compact/expanded shell, `L0` safe baseline for billing/stock views | Integer paise ledger math (`ACC-001`), GST tax/e-Invoice, ESC/POS thermal print, Cash/UPI `ConfirmationEnvelope`, Room/offline sync | Must verify zero conflict with high-frequency barcode/POS latency budgets; needs separate product-owner approval | **DEFERRED TO `P7.4` GATE** (strictly untouched; requires product authorization + Founder POS sign-off) — Owner: Founder (`Shoeb Ahmad`) |
| **UniMed** *(Candidate pharmacy OS)* | Android (Compose) | Shared tokens, accessible 48dp touch targets, large-font safety gates, `L0` baseline guarantee | GS1 DataMatrix / Rule 96(5) compliance, Schedule H1/NDPS regulatory gates, clinical/pharmacy workflows | Regulatory/clinical audit retention rules (`P6.1` host retention) unmapped; requires separate authorization | **DEFERRED / RESEARCH ONLY** (blocked on regulatory retention mapping + separate product authorization) — Owner: `PHARMA_REGULATORY_PRIME` |
| **UniForge / AiForge** *(Engineering console)* | Web (`TypeScript`) / CLI / Desktop | P3 structured intent/validation contracts, audit trail format, Warm Editorial web tokens | CLI (`uniforge`, `unigov`), Bubblewrap sandbox, SQLite governance DAG, AST/Z3 verifiers | Desktop native adapter is `NO-GO` (`P5.4`); Web console requires consuming React host | **PARTIAL FIT (Web Contracts Only; Desktop Declined)** — Owner: `SOFTWARE_ARCHITECTURE_PRIME` |

---

## 3. Identified Contract Gaps & Open Unknowns

1. **External Host `ConfirmationEnvelope` Protocol (`P7-GAP-01`):** P6 pilot used in-process `hostAuthorized = true`. External consumers need a documented cryptographic/host-session signing contract before `P7.4`.
2. **Host-Side Signal Retention & Purpose Tagging (`P7-GAP-02`):** `RuntimeContextBinding` enforces task match, expiry, and `optOutInference`; consumers need a host-side checklist for PII stripping and retention TTLs (`P7.2`).
3. **Web Host React Binding (`P7-GAP-03`):** `@unidesign/web-sdk` outputs `WebRenderPlan`; Web consumers need a reference React host mapping guide in `P7.2` (without forcing React into core adapter tests).
4. **Live Operator Study (`P7.6-UX-01/02`):** Human-subject timing & comprehension (`N >= 5`) remains open and blocks P7.6 external-preview GO; it does not reopen P6 or block P7.4.

---

## 4. Decline / Defer Enforcement Confirmation

- No consumer product is forced into a uniform dashboard or `UniversalAppShell` if its workflow requires specialized dense/hardware layouts.
- Desktop-only consumers remain **declined (`NO-GO`)** under `P5.4` unless re-justified.
- `UniRetail` and `UniMed` remain **zero-touch** until `P7.2`–`P7.3` complete and separate per-product authorization is granted.
