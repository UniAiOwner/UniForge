# P4.0 — UniAER Runtime Contract & Threat Model

**Phase:** P4.0 (Runtime Contract and Threat Review)  
**Governing Spec:** `docs/plan/P4_EXECUTION_PLAN.md`, `docs/p3/p3-exit-report.md`  
**Kotlin Contract Package:** `com.unidesign.showcase.runtime`

---

## 1. Runtime Input / Output Contract

1. **Runtime Input (`UniAerRuntimeInput`):**
   - `report: RuntimeValidationReport` (from P3 `validate_experience_proposal`, carrying `schemaVersion`, `proposalId`, `disposition`, `fallbackLevel`, `normalizedOperations`, `catalogueVersion`, `policyVersion`)
   - `context: RuntimeContextBinding` (`taskReference`, `contextRevision`, `observedAtEpochMs`, `expiresAtEpochMs`, `windowClass`, `reducedMotion`, `fontScale`, `optOutInference`)
   - `confirmation: ConfirmationEnvelope?` (optional host-issued confirmation bound to `(proposalId, proposalVersion, targetScope, expiresAtEpochMs)`)
2. **Runtime Decision (`UniAerDecision`):**
   - `Applied(state, admittedOperations, events)` — only when `report.disposition in {ACCEPT, ACCEPT_WITH_RESTRICTIONS}` AND registry, context freshness, stability, and confirmation gates all pass.
   - `FallbackL0(state, failureClass, reason, events)` — deterministic fail-closed fallback retaining `ExperienceLevel.L0` and preserving `ContinuityState` (`taskReference`, `draft`, `scrollPosition`, `progress`).

---

## 2. Concurrency & State Ownership Model

- **Single-Writer Immutable State Reducer:** `UniAerRuntimeState` is immutable; state transitions are pure functions `(UniAerRuntimeState, UniAerRuntimeInput) -> UniAerDecision` executed on the UI/state-holder single writer.
- **No Background UI Mutation:** No coroutine or background worker may mutate Compose layout state directly outside the admitted reducer.
- **Strict Ownership Separation:**
  - UniAER owns: active `ExperienceLevel`, admitted `normalizedOperations`, stability cooldown state, `ContinuityState` presentation fields, and `UniAerEvent` log.
  - Host owns: business entities, user permissions, authorization decisions (`HOST_CONFIRMED`), and financial/domain transactions.

---

## 3. Threat Model (`TB-R1`, `TB-R2`)

| Threat ID | Abuse / Failure Mode | P4 Mitigation |
|---|---|---|
| `TM-P4-01` | **Unvalidated Proposal Injection** | `UniAerContracts.canAdmit` rejects any `disposition` other than `ACCEPT` or `ACCEPT_WITH_RESTRICTIONS`, failing closed to `FallbackL0(UNVALIDATED_DISPOSITION)`. |
| `TM-P4-02` | **Layout Thrash / Oscillation** | `P4.3` Stability Controller enforces deterministic cooldown + tie-breaking so rapid/reordered signals do not flip layouts. |
| `TM-P4-03` | **Stale or Mutated Confirmation Replay** | `P4.4` Authorization Gateway invalidates `ConfirmationEnvelope` if `proposalId`, `proposalVersion`, `targetScope`, or `expiresAtEpochMs` mismatches. |
| `TM-P4-04` | **Render Exception Corrupting User Draft** | `P4.5` Safe Renderer isolates composition failures and falls back to `L0` while preserving `ContinuityState.draft` and `taskReference`. |
| `TM-P4-05` | **Rollback Rewinding Host Transaction** | `P4.6` Rollback operates exclusively on `UniAerRuntimeState` presentation fields; host transactions are never touched. |
| `TM-P4-06` | **Registry Version Drift** | `P4.1` Registry Resolver fails closed to `L0` on unknown `componentId`, unsupported `contractVersion`, or `deprecated` status. |

## 4. Validator Key Ownership & Cross-Process Provisioning Protocol
- **In-Process Ownership:** `TrustedValidatorBoundary` (composition root) owns the private HMAC-SHA256 signing key (`ValidatorReceiptAuthority` is `internal`); `UniDesignAndroidSdk` does **not** accept caller-supplied signing authorities and receives only a verify-only `ReceiptVerifier`.
- **Cross-Process / Remote P3 Validator Service (Future P5+/P6+):** If the P3 validator runs in a separate process or remote service, symmetric HMAC keys MUST NOT be shared with untrusted SDK clients. Instead, the validator service signs receipts with an asymmetric Ed25519/ECDSA private key (or hardware-backed Keystore key) and provisions only the pinned **public verification key** to `ReceiptVerifier`.
