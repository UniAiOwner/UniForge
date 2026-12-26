# UM-GIF P2.4 — Trusted Aggregate Approval Security Audit

**Audit ID:** UM-GIF-P2.4-SEC-01  
**Version:** 1.1.0  
**Status:** EXISTING TRUSTED AUTHENTICATION FOUND — AGGREGATE/UPIS INTEGRATION REQUIRED  
**Audited branch:** `feat/um-gif-01-repo-fit-readme`  
**Scope:** GlobalIntelligence aggregate approval ledger, UniGov trusted principal authentication, UPIS proposal decisions, governance approval state and signed event verification.

---

## 1. Corrected executive finding

The repository already contains a substantial trusted human approval subsystem in **UniGov**. It must be reused rather than replaced.

Verified source components include:
- `unigov.auth_provider`: Ed25519 principal/issuer keys, trusted public-key registry, principal ID/role binding, validity windows, key status, passphrase-protected private-key loading and signed human assertions.
- `unigov.credential_issuer`: verifies the human assertion and issues an issuer-signed `HumanApprovalCredential` bound to approval request, operation, scope and operation bindings.
- `unigov.credential_verifier`: verifies issuer and principal signatures, role, subject, operation/scope binding, validity, key registry and revocation state.
- `unigov.governance_approvals`: records verified human decisions, consumes one-time nonces transactionally, stores credential/key provenance and rejects legacy string-only decisions.
- `unigov.operator_cli`: provides the interactive keygen/approve workflow and enforces TTY, key-file, registry and path safety.

The actual P2.4 blocker is **integration**, not absence of trusted identity infrastructure:
1. The GlobalIntelligence aggregate approval API still accepts caller-supplied `actor_id` and `actor_type` strings.
2. The aggregate approval ledger does not require a UniGov `HUMAN_APPROVED` record or its verified credential provenance.
3. The UPIS `KnowledgeProposalManager` decision path still accepts actor labels rather than a verified UniGov approval reference.
4. The signed event pipeline and the human-principal credential pipeline are separate; event signatures alone do not imply human authorization.
5. Aggregate revocation must be bound to an authenticated decision, not a caller-supplied actor label. Upstream project-sharing consent and contribution approval also need this binding.

**Security decision:** the existing UniGov credential system is the authority. UM-GIF must consume its verified approval record; it must not invent a second identity system or treat the GlobalIntelligence actor strings as authenticated.

## 2. Repository evidence

### F-01 — Trusted human principal authentication already exists

`packages/unigov/src/unigov/auth_provider.py` defines `TrustedKeyRecord`, `TrustedKeyRegistry`, `authenticate_human_principal`, Ed25519 challenge signing and a deny-list for machine actors. Key records bind key ID to principal ID, principal role and issuer ID.

The module explicitly discloses a remaining host limitation: software-only key custody cannot defend against a malicious same-UID process with ptrace or access to the TTY/SSH agent at unlock time. This must remain in the threat model.

### F-02 — Credential issuance and verification already exist

`packages/unigov/src/unigov/credential_issuer.py` issues an issuer-signed `HumanApprovalCredential` only after verifying the challenge-bound human assertion and registered key-to-principal/role binding.

`packages/unigov/src/unigov/credential_verifier.py` verifies both Ed25519 signatures, operation ID/type, approval request ID, scope hash, operation bindings, expiry, trusted key records and revocation state.

### F-03 — UniGov records cryptographically verified decisions

`packages/unigov/src/unigov/governance_approvals.py` exposes `record_verified_human_decision`. It verifies the credential, atomically consumes its nonce, records `HUMAN_APPROVED` or `HUMAN_REJECTED`, and stores credential ID, key ID, authentication method and credential SHA-256. `verify_governance_decision_in_db` checks the persisted approval record, scope binding, credential provenance, nonce consumption, expiry and revocation.

Legacy string-only approval is explicitly rejected by the UniGov decision API.

### F-04 — Global aggregate approval bypasses the existing authority

`GlobalIntelligenceLayer.approve_aggregate_projection(... actor_id, actor_type ...)` currently accepts ordinary strings and stores them in its own ledger. It does not require a verified UniGov approval request or credential digest.

**Risk:** the aggregate path is weaker than the existing UniGov approval path and can be invoked without the trusted principal workflow.

### F-05 — UPIS proposal lifecycle is not yet bound to UniGov credentials

`KnowledgeProposalManager.transition_status` and the proposal decision path record actor IDs as lifecycle metadata. The proposal lifecycle must not treat those labels as proof of human authorization.

### F-06 — Signed event security is a separate control

`EventSecurityProcessor` verifies event integrity, signatures, key lifecycle, replay/idempotency and project scope. Its module signing identity is not automatically equivalent to a trusted human principal or role. Human governance decisions must continue to use the UniGov principal/credential chain.

### F-07 — Global sharing consent and contribution approval actor-label bypass (IMPLEMENTED; CI PENDING)

The original APIs `authorize_project_sharing(... actor_id, actor_type ...)` and `approve_and_aggregate(... actor_id, actor_type ...)` relied on caller-supplied labels. They now require UniGov-backed approval request references. The consent grant, consent withdrawal and contribution approval bind exact policy/content digests and verify the persisted UniGov decision before changing source eligibility.

The live source-verification path rechecks every active consent and approved contribution against the UniGov database, including operation/scope, credential digest, key ID, consumed nonce, expiry and revocation state. Aggregate projection verification and global pattern queries fail closed if any active source approval is missing, stale, revoked or mismatched.

Legacy actor-label-only active consent rows are disabled during writable schema migration; legacy approved contributions are withdrawn and affected aggregate patterns retired. Read-only access to legacy schemas fails closed.

**Remaining qualification:** migration is fail-closed and may temporarily reduce global pattern availability until sources are re-consented/re-approved through UniGov. The exact-head package/root CI must pass before this change is certified.


## 3. Required target architecture

### 3.1 Single authority

- UniGov remains the sole authority for human identity, role binding, credential issuance, verification, nonce consumption, expiry and key/principal revocation.
- UM-GIF receives a reference to a UniGov approval request and verifies the persisted decision against the exact operation and scope.
- No new actor registry, parallel credential format or second principal system is permitted.

### 3.2 Aggregate approval operation

A projection approval request must bind:
- operation type: `GLOBAL_AGGREGATE_PROJECTION`;
- aggregate ID;
- exact GlobalIntelligence source/consent revision digest;
- decision purpose;
- evidence reference to the aggregate revision.

The request must be created in `.unigov/state.db`. The existing `unigov approve` interactive command authenticates the human and records the cryptographically verified decision. The aggregate ledger then records the verified request ID, operation ID, principal/role, credential ID, key ID and credential digest.

### 3.3 Aggregate projection verification

Before any approved aggregate projection is built, verify:
- current aggregate/source/consent revision equals the approved revision;
- matching UniGov request exists and is `HUMAN_APPROVED`;
- operation type, operation ID, approval request ID and canonical scope match;
- credential ID, key ID, authentication method and credential digest are present;
- credential nonce is recorded as consumed for this request;
- approval is not expired or revoked;
- principal/key has not been revoked;
- aggregate ledger row references the same UniGov decision.

Any missing, stale, mismatched or revoked condition fails closed.

### 3.4 Revocation

Aggregate approval revocation must be a separate authenticated UniGov operation bound to the original approval reference and aggregate revision. A free-form actor string must never revoke or approve an aggregate. Key/principal revocation and consent withdrawal must also invalidate projection eligibility.

### 3.5 UPIS lifecycle

For aggregate governance, stage an explicit UPIS proposal containing the aggregate revision and evidence. A verified UniGov decision is the only allowed transition into an approved state. Preserve atomicity between the UPIS proposal and aggregate ledger using a deterministic idempotency key or transactional outbox/reconciliation record. Until this is implemented, keep the aggregate approval integration marked partial.

## 4. Implementation sequence

| Step | Work | Exit condition |
|---|---|---|
| P2.4-A | Reuse existing UniGov request/credential/decision APIs; define aggregate operation and canonical scope | No new identity subsystem; exact scope binding tested |
| P2.4-B | Replace actor-string aggregate approval with UniGov-backed approval reference | Legacy string-only path fails closed |
| P2.4-C | Make aggregate projection verification check UniGov state, credential provenance, nonce, expiry and revocation | Missing/stale/revoked approval cannot build |
| P2.4-D | Add authenticated revocation, sharing-consent and contribution-approval flows | Every cross-project admission/approval action has verified UniGov provenance |
| P2.4-E | Adversarial tests and CI | Package + monorepo integration gates pass |

## 5. Security qualification

The existing UniGov chain provides application-level cryptographic authentication and key-to-principal/role binding. It does not by itself protect against a malicious process sharing the same OS UID or a party with write access to the governance database and trusted-key registry. Deployment hardening must include OS account separation, restrictive filesystem permissions, protected key custody (KMS/HSM where appropriate), backup/restore controls and independent audit.

Do not describe the system as production-secure against a hostile same-UID process until those host controls exist.

## 6. Safe operating policy

Until P2.4-A through P2.4-E pass:
- Do not use GlobalIntelligence actor strings as authenticated identities.
- Do not use aggregate approval to authorize sensitive cross-project actions.
- Do not permit raw multi-project graph union.
- Continue using synthetic or explicitly single-project benchmark fixtures.
- Keep aggregate reads read-only and source/consent revision checked.
- Keep P2.4 status **PARTIAL / SECURITY BLOCKED**.

---

## 7. Audit conclusion

The repository has a reusable trusted human authentication and approval implementation. The next correct step is to integrate UM-GIF with UniGov's existing signed credential and approval ledger, then bind that verified decision into the aggregate projection and UPIS lifecycle. Rebuilding identity primitives would duplicate authority and increase attack surface.

## 8. Feature-branch integration checkpoint — 2026-12-19

The first implementation slice now reuses the existing UniGov trusted credential system:
- `unigov.aggregate_approvals` creates exact-revision aggregate approval and revocation requests in `.unigov/state.db`.
- The standard interactive UniGov operator flow signs and records each decision; UM-GIF does not issue credentials.
- `GlobalIntelligenceLayer.approve_aggregate_projection` now requires a persisted `HUMAN_APPROVED` request with matching operation ID/type, canonical scope, credential digest, consumed nonce, expiry and non-revoked principal/key provenance.
- Aggregate projection build now requires the UniGov governance DB and revalidates that same approval record and current source/consent revision.
- Aggregate revocation requires a separate UniGov `HUMAN_APPROVED` revocation request.
- The old actor-string-only approval/revocation signatures no longer satisfy the API contract.
- Root monorepo integration tests exercise real Ed25519 principal assertion, issuer credential, nonce consumption, sharing consent, contribution approval, aggregate approval, projection build, provenance tampering, authenticated consent withdrawal and aggregate revocation.

**Not yet complete:** the exact-head package/root CI must pass; UPIS `KnowledgeProposalManager` lifecycle linkage and cross-database transactional outbox/reconciliation remain pending; same-UID host compromise remains outside software-only key custody guarantees.

### 8.1 Source-consent authorization implementation update

The source admission path is now wired to UniGov:
- `GLOBAL_PROJECT_SHARING_AUTHORIZE` binds project ID, requested retention policy and a digest of the exact prior sharing-policy state.
- `GLOBAL_PROJECT_SHARING_WITHDRAW` binds project ID, current policy digest and withdrawal decision; it remains a separately approved operation.
- `GLOBAL_CONTRIBUTION_APPROVAL` binds contribution ID, project ID, pattern key and digest of content, sanitization state and lifecycle state.
- The corresponding `unigov.aggregate_approvals` request/finalize functions reuse the existing signed operator approval workflow.
- Writes re-check the same scope inside the GlobalIntelligence DB connection to reject stale approval requests and TOCTOU changes.

The integration suite now provisions real test-only Ed25519 credentials for consent, contribution approval, aggregate approval and separate revocation, rather than using actor labels in its end-to-end fixture. The UniMemory package Ruff gate passed and pytest reported **151 passed in 5.71s** on run `50384257920`. The root monorepo job completed with **471 passed, 8 failed, 6 skipped**; the new UM-GIF trusted-approval integration tests were not among the failures. The eight failures were in Dialogue/MCP, UniExec sandbox, UniBus/UniWatch timeout, self-learning hygiene and UI Designer build-gate tests. The overall monorepo job remains red, so do not claim a full repository pass.

### 8.2 Legacy source migration and live provenance enforcement

- New schema columns persist consent/contribution UniGov request ID, operation ID, credential SHA-256 and key ID.
- Project-sharing policy also stores the salted contributor digest used to bind consent to the contributing project.
- Aggregate source revision now includes those provenance fields, so changing source approval references changes the approved revision.
- `get_sharing_policy` treats legacy rows without provenance as unauthorized.
- `submit_candidate` cannot use a legacy consent row.
- Contribution approval requires a currently active consent row and a UniGov approval bound to the contribution content/sanitization digest and pre-approval lifecycle state.
- Global pattern queries and approved aggregate projections revalidate every active source consent and contribution against live UniGov records; revoked/expired keys and altered content fail closed.
- Writable schema migration disables legacy actor-label consent, withdraws legacy approved contributions and retires affected patterns. Read-only old-schema paths fail closed.
