# ODE-004 — RISK-01 Cryptographic Human-Principal Authentication Design Report

**Execution ID:** `ODE-004`  
**Execution Mode:** `CRITICAL` + `STRICT` (Design, Threat Model & Readiness Only)  
**Founder Decision:** Option C — `RISK-01` Cryptographic Human-Principal Authentication First  
**Repository:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge`  
**Branch / HEAD:** `feat/uf-mote-adapt-01-phase1` @ `e28efcb6d29e8433dacf7aff35642a7f3e764b73`  

---

## 1. Final Verdict

**Verdict:** **`RISK01_DESIGN_READY_WITH_ENVIRONMENT_DEPENDENCIES`**

- All mandatory security architecture, threat modeling, credential schema, issuer separation, replay/revocation, UniGov integration, and 32-case adversarial testing requirements are completely specified in [`RISK_01_CRYPTOGRAPHIC_HUMAN_AUTHENTICATION_SPEC.md`](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/PLANNING/UF_MOTE_ADAPT_01/RISK_01_CRYPTOGRAPHIC_HUMAN_AUTHENTICATION_SPEC.md).
- The primary **Ed25519 + interactive `/dev/tty` passphrase PKCS#8** architecture is immediately implementable using `cryptography 50.0.2` already present in `/home/uniai/.local/venv314`.
- Optional hardware backing (FIDO2/WebAuthn or TPM2) has unresolved environmental dependencies (`fido2` package missing, `/dev/hidraw*` root-only, `tpm2-tools` CLI missing), and same-UID OS isolation (`RISK-02` overlap) remains a documented residual condition.
- **`RISK-01` remains OPEN** until implementation and independent adversarial verification pass.

---

## 2. Repository Preflight (`FACT`)

- **Branch / HEAD:** `feat/uf-mote-adapt-01-phase1` @ `e28efcb6d29e8433dacf7aff35642a7f3e764b73` (unchanged).
- **Protected `.unigov/state.db` SHA-256:** `299a0fc8abb8721d0d0b9123e7eef87853d6e6a930f9640eff56ecd9b8fd61a3` (identical before and after ODE-004).
- **Governance State:** `UF-MA-01=COMPLETED`, `UF-MA-02=IN_PROGRESS`, `UF-MA-03=BLOCKED`, `UF-MA-04=COMPLETED`, `apr-70d8215842f049=PENDING_APPROVAL`.

---

## 3. Current Authentication Limitations (`FACT`)

- `packages/unigov/src/unigov/governance_approvals.py`:
  - `record_human_decision()` (`lines 205–289`) trusts caller-supplied `approver_id` and `approver_role` strings checked only against `FORBIDDEN_MACHINE_APPROVERS` (`lines 31–41`) and `AUTHORIZED_HUMAN_APPROVER_ROLES` (`lines 21–29`).
  - Zero asymmetric signature verification, zero public-key registry, zero atomic nonce consumption, and no CLI command wired in `packages/unigov/src/unigov/cli.py` or `src/uniforge/cli.py`.
- `packages/unimemory/src/unimemory/procedural.py`:
  - `sign_approval_credential()` (`lines 29–40`) and `_authenticate_and_authorize()` (`lines 95–165`) use HMAC-SHA256 (`UNIMEMORY_APPROVAL_SECRET`), which proves local shared-secret possession rather than human identity.

---

## 4. Authentication Option Comparison (`PROPOSAL`)

Evaluated 4 options across 11 criteria (`SPEC §6`):
1. **Option 1 (OS/CLI Interactive + Local Key):** Immediate offline support via `cryptography 50.0.2`, but lacks clean issuer/provider separation.
2. **Option 2 (Hardware-Backed FIDO2 / TPM2):** Strongest non-exportable key custody, but blocked on missing `fido2` / `tpm2-tools` packages and root-only `/dev/hidraw*`.
3. **Option 3 (External IdP OIDC/JWT):** Unsuitable for offline workstation requirement; no IdP configured.
4. **Option 4 (Hybrid — Human Key + Separate Trusted Interactive Issuer):** **Selected**. Separates human `/dev/tty` key unlock, trusted issuer credential minting, and UniGov verification, with a pluggable `HumanAuthenticatorProvider` for future FIDO2/TPM2 hardware keys.

---

## 5. Recommended Architecture (`PROPOSAL`)

- **Primary Offline Path (`ed25519_tty_pkcs8`):** Passphrase-encrypted Ed25519 PKCS#8 private key (`0600` on POSIX `ext4`, outside repo) unlocked interactively via `/dev/tty` (non-TTY stdin pipes rejected).
- **Separate Trusted Issuer (`unigov approve`):** Authenticates human challenge on `/dev/tty` and mints `HumanApprovalCredential` v1.0.
- **UniGov Verifier:** Reads pinned public keys from `~/.config/unigov/trusted_principals.json`, verifies Ed25519 signature, scope, expiry, and revocation, and atomically consumes `nonce` in `governance_consumed_nonces`.

---

## 6. Credential Contract Summary (`PROPOSAL`)

- `HumanApprovalCredential` v1.0 (`SPEC §10`): canonical JSON (`sort_keys=True`, domain tag `b"UNIGOV-HUMAN-APPROVAL-V1\x00"`), signed with `Ed25519` (`HMAC`/`HS256`/`none` rejected).
- Binds `credential_id`, `issuer`, `principal_id`, `principal_role`, `approval_request_id`, `operation_id`, `operation_type`, `scope_hash`, operation-specific `operation_bindings` (`task_id`+`task_scope_digest` for `TASK_CLOSURE`; `proposal_id`+`candidate_digest`+`target_version` for `SKILL_PROMOTION`), `issued_at`, `expires_at`, `nonce` (256-bit CSPRNG), `key_id`, `authentication_method`, `user_verification`.

---

## 7. Threat Model Summary (`SPEC §4–5`)

Covers 8 primary threats (`T1` in-process impersonation, `T2` machine self-approval, `T3` scope substitution, `T4` sequential/concurrent replay, `T5` key exfiltration, `T6` untrusted key injection, `T7` stale/revoked key reuse, `T8` silent legacy fallback) and explicitly documents the same-UID OS boundary limitation.

---

## 8. UniGov Integration Design (`PROPOSAL`)

- `governance_approvals.py` (`SPEC §16–17`): adds `create_approval_challenge()`, `verify_approval_credential()`, `consume_approval_nonce()`, and `record_verified_human_decision()`.
- `record_human_decision()` fails closed (`GovernanceApprovalError`) if called without a verified `HumanApprovalCredential` (zero silent fallback to legacy string-only approval).
- Additive `.unigov/state.db` tables: `governance_consumed_nonces`, `governance_revoked_keys`, plus `credential_id`, `key_id`, `authentication_method`, `credential_sha256` on `governance_human_approvals`.
- Existing pending `apr-70d8215842f049` is preserved untouched for completion after H1–H5 verification.

---

## 9. Adversarial Test Plan (`PROPOSAL`)

- 32-case matrix (`SPEC §19`) covering identity/issuer isolation (1–8), Ed25519 signature & scope binding (9–16), expiry/replay/8-thread concurrent `Barrier` race/revocation/skew (17–22), and operational fail-closed/key-rotation/compromise/restart-replay checks (23–32).

---

## 10. Implementation Outcomes (`PROPOSAL`)

Bounded into 6 reviewable outcomes (`SPEC §21`): **H1** Trusted Principal Source -> **H2** Credential Issuer -> **H3** Credential Verifier -> **H4** UniGov Integration -> **H5** Adversarial Verification (32 tests) -> **H6** Controlled Activation Readiness.

---

## 11. Environment Dependencies (`FACT` / `UNKNOWN`)

- **Available (`FACT`):** `cryptography 50.0.2`, `PyJWT 2.15.1`, `/usr/bin/ssh-keygen`, `/usr/bin/gpg`, `/usr/bin/pkexec`, `/dev/tpm0`, `/dev/tpmrm0`.
- **Missing / Unverified (`FACT` / `UNKNOWN`):** `fido2` Python package not installed, `/dev/hidraw*` permissions are `root:root`, `tpm2-tools` CLI not in PATH (`UNKNOWN` TPM2 user permission), and no separate OS approver UID configured.

---

## 12. Residual Risks

- **`RISK-01` (`OPEN`):** Unresolved until H1–H5 implementation and independent verification complete.
- **`RISK-02` (`OPEN`):** Raw in-process/filesystem SQLite writes and same-UID `ptrace`/TTY access remain outside SQLite ACLs.

---

## 13. Files Created (`FACT`)

1. `PLANNING/UF_MOTE_ADAPT_01/RISK_01_CRYPTOGRAPHIC_HUMAN_AUTHENTICATION_SPEC.md`
2. `PLANNING/UF_MOTE_ADAPT_01/ODE_004_RISK01_AUTHENTICATION_DESIGN_REPORT.md`

---

## 14. Explicit Operations Not Performed (`FACT`)

Zero production/test code edits, zero `.unigov/state.db` migrations or writes, zero private key generation, zero approvals/revocations, zero `UF-MA-02` closure, and zero `UF-MA-03` unblocking.

---

## 15. Next Smallest Correct Action (`RECOMMENDATION`)

Founder reviews [`RISK_01_CRYPTOGRAPHIC_HUMAN_AUTHENTICATION_SPEC.md`](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/PLANNING/UF_MOTE_ADAPT_01/RISK_01_CRYPTOGRAPHIC_HUMAN_AUTHENTICATION_SPEC.md) and authorizes bounded execution of **H1–H5** (Cryptographic Human-Principal Authentication Implementation & 32-Case Adversarial Verification) on `feat/uf-mote-adapt-01-phase1`.

---

### Security Acceptance Gates Summary (A–H)

| Gate | Status | Evidence |
| :--- | :--- | :--- |
| A — Human identity assurance | **PASS** | `SPEC §6, §9, §25` (Ed25519 `/dev/tty` + honest same-UID disclosure) |
| B — Trusted issuer separation | **PASS** | `SPEC §3, §8` (separate interactive issuer; agent/executor/policy forbidden) |
| C — Credential integrity | **PASS** | `SPEC §10, §11` (`Ed25519` + canonical JSON + operation-specific bindings) |
| D — Replay and revocation | **PASS** | `SPEC §13, §14` (256-bit nonce, `governance_consumed_nonces`, 5 revocation scopes) |
| E — UniGov boundary | **PASS** | `SPEC §16, §17` (`record_verified_human_decision`, zero legacy string fallback) |
| F — Failure safety | **PASS** | `SPEC §11, §15, §20` (fail-closed registry/sig/clock/SQLite rollback) |
| G — Testability | **PASS** | `SPEC §19` (32 deterministic adversarial test cases) |
| H — Operational feasibility | **CONDITIONAL PASS** | Primary `cryptography 50.0.2` path ready; optional FIDO2/TPM2 deps listed in §11 |
