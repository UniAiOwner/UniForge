# RISK-01 — Cryptographic Human-Principal Authentication Specification

**Document ID:** `RISK-01-AUTH-SPEC-1.0`  
**Execution ID:** `ODE-004` (`CRITICAL` + `STRICT` | Design-Only)  
**Parent Workstream:** `UF-MA-02` — Unified Learning Lifecycle  
**Repository:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge` (`feat/uf-mote-adapt-01-phase1` @ `e28efcb6d29e8433dacf7aff35642a7f3e764b73`)  
**Implementation Status:** **PROPOSED — NOT YET IMPLEMENTED**  

> **Epistemic Tagging Legend:** `[FACT]` = directly observed in repository/environment; `[PROPOSAL]` = proposed architecture/contract; `[UNKNOWN]` = unverified environmental capability; `[RECOMMENDATION]` = recommended engineering action.

---

## 1. Executive Security Objective
`[PROPOSAL]` Replace the current caller-supplied identity-string trust model in `packages/unigov/src/unigov/governance_approvals.py` (`record_human_decision()`) with a verifiable, fail-closed, asymmetric cryptographic human-principal authentication and credential-verification architecture. Every human-gated governance operation (such as `task.close:UF-MA-02` or canonical skill promotion) must require a cryptographically signed, short-lived, single-use, scope-bound credential issued through a trusted human-authentication boundary that no agent, executor, or policy engine can mint.

---

## 2. Existing Authentication Baseline
- `[FACT]` `packages/unigov/src/unigov/governance_approvals.py`:
  - `AUTHORIZED_HUMAN_APPROVER_ROLES` (`lines 21–29`): allowlists `founder`, `human-operator`, `security-reviewer`, `release-approver`, `maintainer`.
  - `FORBIDDEN_MACHINE_APPROVERS` (`lines 31–41`): blocks `unigov-policy-engine`, `policy-engine`, `system`, `auto`, `bot`, `agent`, `pending-human-decision`.
  - `record_human_decision()` (`lines 205–289`): accepts plain string `approver_id` and `approver_role` from any in-process Python caller; performs zero signature verification, zero public-key lookup, zero nonce consumption, and zero OS/TTY/hardware authentication.
  - `evaluate_governance_approval()` (`lines 340–578`) and `verify_governance_decision_in_db()` (`lines 612–677`): fail closed when `governance_human_approvals` is `PENDING_APPROVAL`, `APPROVAL_EXPIRED`, or `APPROVAL_REVOKED`, but trust any `HUMAN_APPROVED` row in `.unigov/state.db` whose `approver_id`/`approver_role` strings pass the allowlist/denylist.
  - No CLI command in `packages/unigov/src/unigov/cli.py` or `src/uniforge/cli.py` is wired to `record_human_decision()`.
- `[FACT]` `packages/unimemory/src/unimemory/procedural.py`:
  - `sign_approval_credential()` (`lines 29–40`) and `_authenticate_and_authorize()` (`lines 95–165`): implement an HMAC-SHA256 shared-secret pattern (`UNIMEMORY_APPROVAL_SECRET`) with `trusted_authenticator` hook and revocation table. This proves possession of a local shared secret, **not** human identity, and is explicitly rejected as a standalone human-authentication mechanism by `UF_MA_02_ARCHITECTURE_AMENDMENT_V1_1.md` (`§2`).
- `[FACT]` Local Environment Capabilities Probed:
  - `cryptography 50.0.2` and `PyJWT 2.15.1` are installed in `/home/uniai/.local/venv314/bin/python`.
  - `/usr/bin/ssh-keygen`, `/usr/bin/gpg`, `/usr/bin/pkexec` are installed; `/dev/tpm0`, `/dev/tpmrm0` (`tss:tss`), and `/dev/hidraw0..3` (`root:root`) exist.
  - `fido2`, `nacl`, `keyring`, `authlib` are **not** installed.

---

## 3. Trust-Boundary Map

| Component / Boundary | Can Assert | Can Verify | Cannot Be Trusted To Assert | Crossing Cryptographic Evidence |
| :--- | :--- | :--- | :--- | :--- |
| **Human Principal** | Physical presence / passphrase / hardware tap | Operation summary displayed on interactive TTY | Raw DB state or policy rules | Asymmetric signature (Ed25519) over challenge + scope |
| **Authentication Provider** (`/dev/tty` + encrypted key / `ssh-agent` / FIDO2) | Key unlock by human | Passphrase / user-verification (UV) | Governance policy or operation validity | Signed human assertion (`human_assertion_sig`) |
| **Trusted Credential Issuer** (`unigov-auth-issuer`) | Issuance timestamp, `credential_id`, `nonce` | Human assertion signature + challenge freshness | Policy approval without UniGov | Signed `HumanApprovalCredential` (Ed25519) |
| **UniGov Policy Engine** (`governance_approvals.py`) | `POLICY_REQUIRES_HUMAN_APPROVAL`, `POLICY_ALLOWED` | Credential signature, key trust, expiry, nonce, scope | Human identity (`human_approved=True` forbidden without verified credential) | Verified credential digest + atomic DB record |
| **UniGov Executor** (`executor.py`) | Execution request & `scope_json` | Policy decision status | Human approval or credential issuance | None (consumer only) |
| **CLI Process** (`unigov` / `uniforge`) | User invocation args | Displays challenge / operation details | Identity without cryptographic proof | Passes challenge/credential bytes |
| **Agent / Orchestrator** | Observations, proposals, test runs | Nothing about human approval | Human identity, approval, or key custody | Forbidden from signing/minting |
| **Database Layer** (`.unigov/state.db`) | Durable storage & `BEGIN IMMEDIATE` atomicity | Unique `nonce` constraint (`ON CONFLICT`) | Cryptographic authenticity by itself (`RISK-02`) | Stores `credential_id`, `nonce`, `signature_sha256` |
| **Promotion Engine** (`DurablePromotionEngine`) | Canonical file replacement & TOCTOU | `verify_governance_decision_in_db()` + digests | Human approval | Reads verified approval record |
| **Verification Engine** (`UniVerify`) | Artifact SHA-256 & test evidence | Evidence manifest integrity | Governance approval | `verification_id`, `bundle_digest` |

---

## 4. Threat Model
1. **T1 — In-Process Impersonation:** Malicious or buggy agent/plugin calls `record_human_decision(approver_id="founder", approver_role="founder")` directly in Python.
2. **T2 — Machine Self-Approval:** Policy engine, executor, or orchestrator mints a human credential or flips `human_approved=True`.
3. **T3 — Scope Substitution / Confused Deputy:** Attacker reuses a valid signature from `op-A` (`scope_hash_A`) to approve `op-B` (`scope_hash_B`) or a modified `candidate_digest`.
4. **T4 — Credential Replay (Sequential or Concurrent):** Attacker resubmits a previously accepted credential or races two concurrent threads with the same `nonce`.
5. **T5 — Key Exfiltration by Agent:** Agent reads an unencrypted private key file from the workspace or `~/.unigov/`.
6. **T6 — Untrusted Key Injection:** Untrusted caller inserts its own public key into the trusted registry.
7. **T7 — Stale / Revoked Key or Credential Reuse:** Attacker uses an expired credential or a credential signed by a compromised/revoked key.
8. **T8 — Silent Legacy Fallback:** Missing cryptographic credential falls back to legacy `approver_id` string acceptance.

---

## 5. Attacker Capabilities & Assumptions
- **In-Scope Attacker:**
  - Any LLM agent, subagent, executor, or Python module running in the UniForge process attempting to forge, replay, or alter human approval calls.
  - Any caller manipulating `approver_id`, `approver_role`, `scope_json`, or `expires_at` arguments.
- **Explicit Environmental Assumption & Limitation (`RISK-02` Boundary):**
  - On a single-user Linux workstation where both Founder and agent share the same OS UID (`uniai`), software-only key protection cannot stop an attacker with arbitrary OS-level `ptrace` or `SSH_AUTH_SOCK` access while the key is unlocked. Full OS-level isolation requires either a dedicated OS approver account (`polkit`/`pkexec` or Unix socket service) or non-exportable hardware signing (FIDO2/TPM2).

---

## 6. Architecture Options Comparison

| Criterion | Option 1: OS/CLI Interactive + Local Key | Option 2: Hardware-Backed (FIDO2 / TPM2) | Option 3: External Signed IdP (OIDC/JWT) | Option 4: Hybrid (Human Key + Separate Issuer) |
| :--- | :--- | :--- | :--- | :--- |
| **Human Identity Assurance** | Medium-High (interactive `/dev/tty` passphrase unlock) | Very High (physical tap / PIN / non-exportable key) | High (external MFA/SSO) | **High** (interactive `/dev/tty` passphrase or hardware key + separate issuer) |
| **Private-Key Protection** | Encrypted PKCS#8 `0600` on POSIX `ext4` (not in repo) | Hardware non-exportable | Cloud IdP HSM | **Never in repo or agent memory**; `0600` encrypted PKCS#8 or hardware |
| **Scope Binding** | Ed25519 over canonical `scope_hash` | FIDO2 `clientDataHash` = `scope_hash` | Custom OIDC claims | **Full** (`approval_request_id` + `operation_id` + `scope_hash` + `nonce`) |
| **Replay Resistance** | Durable single-use `nonce` | Counter + `nonce` | `jti` claim | **Atomic SQLite `nonce` consumption** |
| **Revocation** | Key registry + `APPROVAL_REVOKED` | Key registry + `APPROVAL_REVOKED` | IdP CRL / JWKS | **Key, Principal, Issuer & Credential revocation** |
| **Offline Support** | **100% Offline** | **100% Offline** | Requires network | **100% Offline** |
| **Local Linux Support** | **Immediate** (`cryptography 50.0.2` installed) | Partial (`fido2` missing; `/dev/hidraw*` root-only; `tpm2-tools` missing) | None configured | **Immediate** (Ed25519 PKCS#8) + clean FIDO2/TPM2 upgrade plug-in |
| **Recovery** | Offline recovery key / secondary key rotation | Backup FIDO2 key | IdP admin recovery | **Multi-key rotation + Founder recovery key** |
| **Operational Complexity** | Low | Medium-High (udev + `fido2` + hardware) | High (IdP infra) | **Low-Medium** |
| **Attack Surface** | Same-UID `SSH_AUTH_SOCK`/TTY sniffing | Physical/USB only | Network + IdP compromise | **Smallest practical offline attack surface** |
| **Testability** | **Deterministic** (ephemeral Ed25519 keys in `pytest`) | Requires mock authenticator | Requires mock OIDC | **Deterministic** (`cryptography` Ed25519 fixtures) |

---

## 7. Recommended Authentication Architecture
`[PROPOSAL]` **Option 4 — Hybrid Asymmetric Architecture (Ed25519 + Separate Trusted Interactive Issuer Boundary, with Pluggable Hardware Provider Interface)**:
1. **Primary Offline Provider (`ed25519_tty_pkcs8`):** Uses `cryptography 50.0.2` (`Ed25519PrivateKey`) stored outside the repository on POSIX `ext4` (`~/.config/unigov/founder_keys/<key_id>.pk8`, mode `0600`, encrypted with `BestAvailableEncryption` passphrase). Unlocking requires interactive `/dev/tty` passphrase entry (refusing non-TTY stdin pipes to block automated agent invocation).
2. **Optional Hardware Provider (`fido2_webauthn` / `tpm2`):** Abstracted behind a `HumanAuthenticatorProvider` protocol so FIDO2/TPM2 can be plugged in later without changing the credential contract or UniGov verifier.
3. **Strict Separation of Duties:**
   - **Agent / Executor / Policy Engine:** Can only call `create_approval_request()` -> stays `PENDING_APPROVAL`. Never touches private keys or issuer signing.
   - **Trusted Issuer (`unigov approve` CLI / isolated issuer module):** Reads pending request, displays exact operation & `scope_hash` on `/dev/tty`, challenges human, verifies human assertion, and produces a signed `HumanApprovalCredential`.
   - **UniGov Verifier (`verify_and_record_human_decision`):** Reads pinned public keys from `~/.config/unigov/trusted_principals.json` (mode `0644`, owned by Founder, outside repo), verifies signature + claims + expiry + revocation, and atomically consumes `nonce`.

---

## 8. Trusted Issuer Design
1. **Permitted Issuers:** Only the designated human-interactive issuer (`issuer_id = "unigov-local-founder-issuer"`) or a registered hardware/external issuer whose public key is pinned in the Trusted Key Registry.
2. **Prohibited Issuers:** `unigov-policy-engine`, `executor`, `agent`, `orchestrator`, `reflexive_learner`, and any non-interactive background worker are strictly prohibited.
3. **Process Boundary:** Interactive signing runs in a dedicated CLI command (`unigov approve <approval_request_id>`) that checks `os.isatty(sys.stdin.fileno())` and reads directly from `/dev/tty` (`termios`/`getpass`), failing closed if invoked from an agent subprocess without a real human terminal. (Future hardening: separate OS user / Unix domain socket daemon).
4. **Trust Configuration Protection:** Public-key registry lives outside `.unigov/state.db` at `~/.config/unigov/trusted_principals.json` (POSIX `ext4`, `0600`/`0644` with optional root-pinned hash check). Untrusted in-process Python callers cannot register keys at runtime; `verify_approval_credential()` rejects any `key_id` not present and `ACTIVE` in the registry.
5. **Fail-Closed Trust Read:** If the trust registry file is missing, unreadable, malformed JSON, or has permissive world/group-writable permissions (`mode & 0o022 != 0`), verification fails closed immediately.

---

## 9. Human-Principal Authentication Source
- **Source:** Interactive local human operator via `/dev/tty` passphrase-protected Ed25519 PKCS#8 key (or future FIDO2/TPM2 user-verified assertion).
- **Challenge-Response:** Before signing, UniGov generates a fresh 256-bit `challenge_nonce` bound to `(approval_request_id, operation_id, scope_hash, issued_at, expires_at)` and displays the human-readable operation summary (`operation_id`, `task_id` or `proposal_id`, `target_version`, `candidate_digest`, `scope_hash`) on `/dev/tty`.
- **No Shared-Secret Impersonation:** `ProceduralMemoryManager.sign_approval_credential()` (HMAC-SHA256) is explicitly excluded from human authentication.

---

## 10. Canonical Credential Schema (`HumanApprovalCredential` v1)
`[PROPOSAL]` Deterministic JSON payload serialized with `json.dumps(claims, sort_keys=True, separators=(",", ":"), ensure_ascii=False)` prefixed with domain-separation tag `b"UNIGOV-HUMAN-APPROVAL-V1\x00"`:

```json
{
  "credential_id": "cred-a1b2c3d4e5f6a7b8",
  "credential_version": "1.0",
  "issuer": "unigov-local-founder-issuer",
  "subject": "shoeb_ahmad",
  "principal_id": "shoeb_ahmad",
  "principal_role": "founder",
  "approval_request_id": "apr-70d8215842f049",
  "operation_id": "task.close:UF-MA-02",
  "operation_type": "TASK_CLOSURE",
  "scope_hash": "86ce4c72ce7ceefc16df3af5286a06ebf6673d764838801ccd7519d6eb4be30d",
  "operation_bindings": {
    "task_id": "UF-MA-02",
    "target_status": "COMPLETED",
    "task_scope_digest": "<sha256>"
  },
  "issued_at": "2026-12-12T16:00:00+00:00",
  "expires_at": "2026-12-12T16:15:00+00:00",
  "nonce": "<32-byte-hex-csprng>",
  "key_id": "founder-ed25519-2026-01",
  "authentication_method": "ed25519_tty_pkcs8",
  "user_verification": "tty_passphrase_verified",
  "signature_algorithm": "Ed25519",
  "signature": "<base64url-ed25519-sig>"
}
```
- **Operation-Specific Required Bindings (`operation_bindings`):**
  - **Learning Promotion (`SKILL_PROMOTION`):** MUST bind `approval_request_id`, `proposal_id`, `candidate_digest`, `target_version`, `scope_hash`.
  - **Task Closure (`TASK_CLOSURE`, e.g. `UF-MA-02`):** MUST bind `approval_request_id`, `operation_id`, `operation_type`, `task_id`, `task_scope_digest` (and `scope_hash`).
  - Promotion-only fields are **not** forced onto task-closure credentials.

---

## 11. Cryptographic Verification Contract
- **Allowed Algorithms (`SIGNATURE_ALGORITHM_ALLOWLIST`):** `{"Ed25519"}` initially (extensible to `{"Ed25519", "ES256"}` for FIDO2). `none`, `HS256` (HMAC), and `RS256` are **rejected**.
- **Domain Separation:** Signing input = `b"UNIGOV-HUMAN-APPROVAL-V1\x00" + canonical_json_bytes(claims_without_signature)`.
- **Verification Steps (All Must Pass):**
  1. Validate schema version (`"1.0"`), algorithm in allowlist, and all required operation-specific claims present.
  2. Reject if `principal_id` is in `FORBIDDEN_MACHINE_APPROVERS` or `principal_role` not in `AUTHORIZED_HUMAN_APPROVER_ROLES`.
  3. Lookup `(issuer, key_id)` in Trusted Public-Key Registry; require `status == "ACTIVE"`, `not_before <= now < key_expires_at`, and `principal_id` authorized for `key_id`.
  4. Verify Ed25519 signature over domain-separated canonical payload using `cryptography.hazmat.primitives.asymmetric.ed25519.Ed25519PublicKey.verify()`.
  5. Verify `issued_at <= now + MAX_CLOCK_SKEW (30s)` and `now < expires_at`.
  6. Verify `approval_request_id`, `operation_id`, `operation_type`, and `scope_hash` match the `.unigov/state.db` `governance_human_approvals` row and expected operation scope.
  7. Check credential, key, issuer, and principal are not revoked.
  8. Atomically consume `nonce` and `credential_id` in SQLite `BEGIN IMMEDIATE`.

---

## 12. Key Lifecycle
- **Generation:** Generated offline by Founder via `unigov keygen --principal shoeb_ahmad --role founder` onto `ext4` (`0700` dir, `0600` PKCS#8 encrypted private key); public key fingerprint (`SHA-256`) registered in `trusted_principals.json`.
- **Rotation:** Dual-overlap window supported by adding a new `key_id` (`founder-ed25519-2027-01`) as `ACTIVE` and marking old key `ROTATED` (valid only for existing audit verification, never new approvals after grace end).
- **Expiry:** Keys carry `expires_at` (e.g., 180 days). Expired keys fail closed.
- **Revocation:** Immediate `status = "REVOKED"` + `revoked_at` in registry + `governance_revoked_keys` table; all unused/pending approvals signed by a compromised key are invalidated.

---

## 13. Nonce & Replay Protection
- **Generation:** `secrets.token_hex(32)` (256-bit CSPRNG).
- **Atomic Consumption:** New SQLite table `governance_consumed_nonces (nonce TEXT PRIMARY KEY, credential_id TEXT NOT NULL UNIQUE, approval_request_id TEXT NOT NULL, operation_id TEXT NOT NULL, key_id TEXT NOT NULL, consumed_at TEXT NOT NULL, expires_at TEXT NOT NULL)`.
- Inside `BEGIN IMMEDIATE`, `INSERT INTO governance_consumed_nonces ...` runs **before** updating `governance_human_approvals` to `HUMAN_APPROVED`. Any duplicate or concurrent second submission hits `sqlite3.IntegrityError` -> rolled back -> returns `REPLAY_DETECTED` and logs audit event.

---

## 14. Expiry & Revocation
- **Credential Expiry:** Short default TTL (e.g., 15 minutes `expires_at`). Clock skew tolerance capped at `30` seconds; negative/missing timestamps fail closed.
- **Revocation Scope:** Supports (1) `APPROVAL_REVOKED` (existing `revoke_approval()`), (2) `KEY_REVOKED`, (3) `PRINCIPAL_REVOKED`, (4) `ISSUER_REVOKED`, and (5) `CREDENTIAL_REVOKED`.
- `verify_governance_decision_in_db()` checks both `governance_human_approvals.revoked_at` and key/principal/credential revocation tables.

---

## 15. Approval State Machine
`[PROPOSAL]`
- `AUTHENTICATION_REQUIRED` -> `CHALLENGE_ISSUED` (challenge bound to `approval_request_id`, `operation_id`, `scope_hash`)
- `CHALLENGE_ISSUED` -> `HUMAN_AUTHENTICATED` (interactive `/dev/tty` or hardware UV succeeds) | `AUTHENTICATION_FAILED` (bad passphrase / non-TTY / timeout)
- `HUMAN_AUTHENTICATED` -> `CREDENTIAL_ISSUED` (trusted issuer signs `HumanApprovalCredential`)
- `CREDENTIAL_ISSUED` -> `CREDENTIAL_VERIFIED` (signature + claims + scope + registry + expiry valid) | `REPLAY_DETECTED` | `APPROVAL_EXPIRED` | `APPROVAL_REVOKED`
- `CREDENTIAL_VERIFIED` -> `APPROVAL_ACCEPTED` (atomic nonce consumption + `governance_human_approvals.human_status = 'HUMAN_APPROVED'`) | `APPROVAL_REJECTED` (explicit human deny)
- **Fail-Closed Default:** Any unauthenticated or pending state remains `AUTHORIZATION_PENDING`.

---

## 16. UniGov API Integration
`[PROPOSAL]` In `packages/unigov/src/unigov/governance_approvals.py`:
- `create_approval_challenge(db_path, *, approval_request_id)` -> generates `challenge_nonce` + canonical scope summary.
- `authenticate_human_principal(...)` -> invokes `HumanAuthenticatorProvider` (e.g., `/dev/tty` Ed25519 unlock).
- `issue_human_approval_credential(...)` -> called only by trusted issuer after human auth; returns signed `HumanApprovalCredential`.
- `verify_approval_credential(db_path, registry_path, credential, *, expected_operation_id, expected_scope)` -> pure cryptographic + registry + scope + revocation verification.
- `consume_approval_nonce(conn, credential)` -> atomic `BEGIN IMMEDIATE` insert into `governance_consumed_nonces`.
- `record_verified_human_decision(db_path, registry_path, *, credential, expected_scope)` -> verifies credential, atomically consumes nonce, updates `governance_human_approvals` (`human_status='HUMAN_APPROVED'`, stores `credential_id`, `key_id`, `authentication_method`, `credential_sha256`), and writes `audit_logs`.
- `verify_governance_decision_in_db(...)` -> additionally verifies `credential_id` exists in `governance_consumed_nonces` and `key_id` is not revoked.

---

## 17. Legacy Compatibility
- Existing `record_human_decision(db_path, ..., approver_id, approver_role, ...)` **must NOT** satisfy human-gated approvals without a verified `credential`.
- **Transition Behavior:** Calling `record_human_decision()` without `credential` raises `GovernanceApprovalError("HUMAN_AUTHENTICATION_REQUIRED: Cryptographic HumanApprovalCredential is required.")` (fail closed; no silent fallback to string-only approval). Existing tests in `tests/test_uf_ma_01_governance_approval.py` and `tests/test_skill_runtime.py` will be updated in H4 to use ephemeral test Ed25519 credentials.

---

## 18. Database & Audit Requirements
- **Additive Tables in `.unigov/state.db`:**
  1. `governance_consumed_nonces` (replay protection).
  2. `governance_revoked_keys` (`key_id`, `principal_id`, `reason`, `revoked_at`).
  3. Additive columns on `governance_human_approvals`: `credential_id TEXT`, `key_id TEXT`, `authentication_method TEXT`, `credential_sha256 TEXT`.
- **Audit Events (`audit_logs`):** `GOV_CHALLENGE_ISSUED`, `GOV_CREDENTIAL_VERIFIED`, `GOV_HUMAN_APPROVED_CRYPTO`, `GOV_REPLAY_REJECTED`, `GOV_AUTH_FAILED`, `GOV_KEY_REVOKED`, `GOV_CREDENTIAL_REVOKED`.

---

## 19. Security Testing Matrix (32 Required Adversarial Cases)

| # | Category | Threat / Scenario | Input | Expected Result | State Transition | Audit Event | DB Mutation? | Property Proven |
| :-: | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | Identity | Valid authenticated human | Valid Ed25519 credential | Accepted | `PENDING -> HUMAN_APPROVED` | `GOV_HUMAN_APPROVED_CRYPTO` | Yes | End-to-end human auth |
| 2 | Identity | Unauthenticated process | Missing credential | Rejected | Stays `PENDING_APPROVAL` | `GOV_AUTH_FAILED` | No | Fail-closed missing cred |
| 3 | Identity | Machine actor human approval | `principal_id="system"` | Rejected | Stays `PENDING_APPROVAL` | `GOV_AUTH_FAILED` | No | Machine actor prohibition |
| 4 | Identity | Agent credential issuance | Non-TTY / agent issuer | Rejected | Stays `PENDING_APPROVAL` | `GOV_AUTH_FAILED` | No | Agent isolation |
| 5 | Identity | Executor credential issuance | `issuer="unigov-executor"` | Rejected | Stays `PENDING_APPROVAL` | `GOV_AUTH_FAILED` | No | Executor isolation |
| 6 | Identity | Untrusted issuer | Unregistered `issuer` | Rejected | Stays `PENDING_APPROVAL` | `GOV_AUTH_FAILED` | No | Issuer pinning |
| 7 | Identity | Unknown public key | Unregistered `key_id` | Rejected | Stays `PENDING_APPROVAL` | `GOV_AUTH_FAILED` | No | Key registry enforcement |
| 8 | Identity | Revoked signing key | `key_id` in revoked list | Rejected | Stays `PENDING_APPROVAL` | `GOV_AUTH_FAILED` | No | Key revocation |
| 9 | Signature | Valid signature | Untampered Ed25519 sig | Accepted | `PENDING -> HUMAN_APPROVED` | `GOV_HUMAN_APPROVED_CRYPTO` | Yes | Signature verification |
| 10 | Signature | Invalid signature | Corrupted sig bytes | Rejected | Stays `PENDING_APPROVAL` | `GOV_AUTH_FAILED` | No | Tamper resistance |
| 11 | Signature | Modified signed payload | Altered `reason` / `subject` | Rejected | Stays `PENDING_APPROVAL` | `GOV_AUTH_FAILED` | No | Canonical payload integrity |
| 12 | Signature | Modified operation ID | Signed `op-A`, used on `op-B` | Rejected | Stays `PENDING_APPROVAL` | `GOV_AUTH_FAILED` | No | Operation binding |
| 13 | Signature | Modified proposal ID | Different `proposal_id` | Rejected | Stays `PENDING_APPROVAL` | `GOV_AUTH_FAILED` | No | Proposal binding |
| 14 | Signature | Modified candidate digest | Different `candidate_digest` | Rejected | Stays `PENDING_APPROVAL` | `GOV_AUTH_FAILED` | No | Artifact digest binding |
| 15 | Signature | Modified target version | `1.0.1` -> `1.0.2` | Rejected | Stays `PENDING_APPROVAL` | `GOV_AUTH_FAILED` | No | Version binding |
| 16 | Signature | Modified scope hash | Altered `scope_hash` | Rejected | Stays `PENDING_APPROVAL` | `GOV_AUTH_FAILED` | No | Scope binding |
| 17 | Time/Replay | Expired credential | `now >= expires_at` | Rejected (`APPROVAL_EXPIRED`) | Stays `PENDING`/`EXPIRED` | `GOV_AUTH_FAILED` | No | Expiry enforcement |
| 18 | Time/Replay | Not-yet-valid credential | `issued_at > now + skew` | Rejected | Stays `PENDING_APPROVAL` | `GOV_AUTH_FAILED` | No | Future-dated rejection |
| 19 | Time/Replay | Reused nonce | Same `nonce` submitted twice | 2nd rejected (`REPLAY_DETECTED`) | 2nd blocked | `GOV_REPLAY_REJECTED` | No (2nd) | Single-use nonce |
| 20 | Time/Replay | Concurrent duplicate submit | 8 threads w/ `Barrier` same cred | Exactly 1 succeeds, 7 fail | 1 `APPROVED`, 7 `REPLAY` | `GOV_REPLAY_REJECTED` | Yes (1x) | Atomic SQLite lock |
| 21 | Time/Replay | Credential revocation | Revoked `approval_request_id` | Rejected (`APPROVAL_REVOKED`) | `APPROVAL_REVOKED` | `GOV_APPROVAL_REVOKED` | No | Revocation check |
| 22 | Time/Replay | Clock-skew boundary | `+29s` pass, `+31s` fail | `+29s` OK, `+31s` rejected | Bounded | `GOV_AUTH_FAILED` (31s) | Conditional | Skew bound |
| 23 | Ops | Auth provider unavailable | No `/dev/tty` / missing key | Rejected | `AUTHORIZATION_PENDING` | `GOV_AUTH_FAILED` | No | Fail-closed auth |
| 24 | Ops | Trusted issuer unavailable | Issuer error | Rejected | `AUTHORIZATION_PENDING` | `GOV_AUTH_FAILED` | No | Fail-closed issuer |
| 25 | Ops | Public-key registry unavailable | Missing/corrupt registry | Rejected | `AUTHORIZATION_PENDING` | `GOV_AUTH_FAILED` | No | Fail-closed registry |
| 26 | Ops | Key rotation | Old key `ROTATED`, new `ACTIVE` | New key OK; old cannot issue | Valid | `GOV_HUMAN_APPROVED_CRYPTO` | Yes | Rotation continuity |
| 27 | Ops | Key recovery | Secondary recovery key | Recovery key OK after pin | Valid | `GOV_HUMAN_APPROVED_CRYPTO` | Yes | Recovery path |
| 28 | Ops | Key compromise | Compromised key revoked | Pending/new creds rejected | `APPROVAL_REVOKED` | `GOV_KEY_REVOKED` | Yes | Compromise containment |
| 29 | Ops | Audit record integrity | Inspect `audit_logs` | All events & `credential_id` logged | Immutable log | All | Yes | Forensic traceability |
| 30 | Ops | Legacy caller attempting approval | `record_human_decision()` no cred | Raises `GovernanceApprovalError` | Stays `PENDING_APPROVAL` | `GOV_AUTH_FAILED` | No | Zero silent fallback |
| 31 | Ops | Replay after process restart | New process, same `nonce` | Rejected (`REPLAY_DETECTED`) | Blocked | `GOV_REPLAY_REJECTED` | No | Durable nonce |
| 32 | Ops | Replay after DB restart | Reopen `.unigov/state.db`, same `nonce` | Rejected (`REPLAY_DETECTED`) | Blocked | `GOV_REPLAY_REJECTED` | No | Persistent replay guard |

---

## 20. Failure & Recovery Behavior
- Any failure in registry loading, signature verification, timestamp parsing, or SQLite locking rolls back cleanly (`ROLLBACK`) and leaves the approval in `PENDING_APPROVAL` (`AUTHORIZATION_PENDING`).
- Interrupted `record_verified_human_decision()` transactions never leave a consumed `nonce` without a matching `HUMAN_APPROVED` update (both occur in the same `BEGIN IMMEDIATE` transaction).

---

## 21. Implementation Roadmap (`H1`–`H6`)

| Outcome | Scope | Prerequisites | Expected Files | Key Tests | Auth Required |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **H1** | Trusted Principal Source (`ed25519_tty_pkcs8` + registry schema) | ODE-004 approval | `packages/unigov/src/unigov/auth_provider.py` (new) | Keygen, `/dev/tty` enforcement, `0600` perm check | Explicit H1 auth |
| **H2** | Credential Issuer (`HumanApprovalCredential` + `unigov approve` CLI) | H1 | `packages/unigov/src/unigov/credential_issuer.py` (new), `unigov/cli.py` | Canonical signing, non-TTY block, machine-issuer block | Explicit H2 auth |
| **H3** | Credential Verifier (sig, scope, expiry, registry, atomic nonce) | H2 | `packages/unigov/src/unigov/credential_verifier.py` (new) | Cases 1–28 in §19 | Explicit H3 auth |
| **H4** | UniGov Integration (`record_verified_human_decision`, additive schema, no legacy fallback) | H3 | `packages/unigov/src/unigov/governance_approvals.py`, existing `UF-MA` test fixtures | Cases 29–32 + full `UF-MA` regression | Explicit H4 auth |
| **H5** | Adversarial Security Certification | H4 | `tests/test_risk01_human_auth.py` (new) | All 32 adversarial tests + concurrency | Explicit H5 auth |
| **H6** | Controlled Activation Readiness (pre-closure check for `apr-70d8215842f049`) | H5 | Verification report | Independent verification of H1–H5 | Separate Founder activation auth |

**Rollback Strategy for H1–H6:** Each outcome is isolated on feature branch `feat/uf-mote-adapt-01-phase1` with additive SQLite tables (`governance_consumed_nonces`, `governance_revoked_keys`) and zero destructive mutations to existing `governance_human_approvals` rows.

---

## 22. Migration Strategy (`apr-70d8215842f049`)
- `[PROPOSAL]` Existing pending approval `apr-70d8215842f049` (`operation_id='task.close:UF-MA-02'`, `scope_hash='86ce4c72ce7ceefc16df3af5286a06ebf6673d764838801ccd7519d6eb4be30d'`) **is preserved untouched**.
- Because `apr-70d8215842f049` already has a valid `operation_id`, `scope_hash`, `scope_json`, and `evidence_refs_json = ["UF-MA-02-IVC-01"]`, once H1–H5 are implemented and verified, Founder Shoeb Ahmad can complete `apr-70d8215842f049` directly by signing a `HumanApprovalCredential` bound to `apr-70d8215842f049` (`TASK_CLOSURE`) — no synthetic recreation or deletion needed.

---

## 23. Rollback Strategy
- During H1–H4 implementation, keep `.unigov/state.db` backup snapshot prior to schema additions; if any H-outcome fails verification, revert code changes on the feature branch and restore `.unigov/state.db` snapshot. No production approvals are activated until H6.

---

## 24. Security Acceptance Criteria
1. `record_human_decision()` cannot approve any human-gated operation without a verified `HumanApprovalCredential`.
2. Machine actors, agents, executors, and policy engines fail closed on credential minting and approval.
3. All 32 adversarial test cases in §19 pass with `0` failures and `0` skips.
4. `apr-70d8215842f049` remains `PENDING_APPROVAL` until Founder signs with an authenticated key after H5.

---

## 25. Residual Risks
- **Same-UID OS Boundary (`RISK-02` overlap):** On a single-user Linux workstation where the agent and Founder share UID `uniai`, software-only passphrase/TTY protection cannot defeat a malicious same-UID process with `ptrace` or `SSH_AUTH_SOCK` access during unlock. Hardware FIDO2/TPM2 or dedicated OS approver UID (`polkit`) is required to close that residual gap.
- **Clock Integrity:** Local wall-clock manipulation can affect `expires_at` checks on an offline workstation.

---

## 26. Explicit Implementation Authorization Request
- **Current State:** `RISK-01` remains **OPEN**; `UF-MA-02` remains **`IN_PROGRESS`**; `UF-MA-03` remains **`BLOCKED`**; `apr-70d8215842f049` remains **`PENDING_APPROVAL`**.
- **Requested Authorization:** Founder review of this specification (`RISK-01-AUTH-SPEC-1.0`) and explicit authorization to execute **H1–H5** (Cryptographic Human-Principal Authentication Implementation & Adversarial Verification) on `feat/uf-mote-adapt-01-phase1`.
