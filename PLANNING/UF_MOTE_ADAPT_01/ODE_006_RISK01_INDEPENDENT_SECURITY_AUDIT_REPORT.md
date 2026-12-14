# ODE-006 — RISK-01 Independent Security Certification & Adversarial Forensic Audit Report

**Execution ID:** `ODE-006`  
**Execution Mode:** `CRITICAL` + `STRICT` (Read-Only Independent Security Audit)  
**Parent Workstream:** `UF-MA-02` — Unified Learning Lifecycle  
**Target:** `ODE-005` H1–H5 Implementation (`RISK-01-AUTH-SPEC-1.0`)  
**Final Verdict:** **`RISK01_INDEPENDENTLY_VERIFIED_WITH_CARRIED_CONDITIONS`**  
**H6 Readiness:** **`H6_READY_WITH_CARRIED_CONDITIONS`** *(Activation NOT authorized or executed in ODE-006)*  

---

## 1. Executive Summary

Independent source inspection, repository-wide authority boundary scanning, 6 new isolated adversarial probes, and independent reproduction of both the 43-test targeted suite (`7.59s`) and the 432-test combined regression suite (`58.52s`) confirm that the **H1–H5 RISK-01 implementation** enforces dual Ed25519 signature verification (human assertion + trusted issuer), operation/scope binding, atomic SQLite nonce replay protection, and fail-closed rejection of legacy string-only approvals.

**Explicit Independence Disclosure:** ODE-006 was executed in the same Python `3.14.10` runtime (`cryptography 50.0.2`, `pytest 9.2.0`) and repository workspace as ODE-005; no production files, tests, keys, or `.unigov/state.db` rows were modified.

---

## 2. Repository Preflight (`FACT`)

- **Branch / HEAD:** `feat/uf-mote-adapt-01-phase1` @ `e28efcb6d29e8433dacf7aff35642a7f3e764b73`
- **Production `.unigov/state.db` SHA-256 (Before & After):** `299a0fc8abb8721d0d0b9123e7eef87853d6e6a930f9640eff56ecd9b8fd61a3`
- **Governance State (Unchanged):** `UF-MA-01=COMPLETED`, `UF-MA-02=IN_PROGRESS`, `UF-MA-03=BLOCKED`, `UF-MA-04=COMPLETED`, `apr-70d8215842f049=PENDING_APPROVAL`.

---

## 3. Source Files & Exact Hashes Inspected (`FACT`)

| File | SHA-256 |
| :--- | :--- |
| `packages/unigov/src/unigov/auth_provider.py` | `7aa4a4e3df6a1ea61eb2efe0ed5c3cc2c67b1dc98a6047b7c61382df6962965e` |
| `packages/unigov/src/unigov/credential_issuer.py` | `6012ef38f1deba3158cbf6034648eaf64d39eeac02e8d25400640a57b4c2a60d` |
| `packages/unigov/src/unigov/credential_verifier.py` | `5313d06dca3a52259e91995f9ced8d0b799565e79f34b4ad588e3499afe710fa` |
| `packages/unigov/src/unigov/governance_approvals.py` | `6d5db239a8e912f8dd373d0907af6cac733c4db4699ba48619059c98d80bfd96` |
| `tests/test_risk01_human_auth.py` | `45931673fa51c0af2f6934fb368a40a7e3c98b5168c4afa8be7ae226aaceb9b7` |
| `tests/test_uf_ma_01_governance_approval.py` | `f7dd30565f6d93c25c699a69604c5e796b07c9a8c87ab3c54f05d9ace57216bd` |
| `tests/test_skill_runtime.py` | `403cf19a2a4a5cc9af15d53bc4cba75eab7c8f07713b849ae70902795f3a9217` |
| `PLANNING/UF_MOTE_ADAPT_01/RISK_01_CRYPTOGRAPHIC_HUMAN_AUTHENTICATION_SPEC.md` | `11584cad3a60b1c3657ce77b40df6852774e1f9c13334bf9004db6232736d4c1` |
| `PLANNING/UF_MOTE_ADAPT_01/ODE_005_RISK01_IMPLEMENTATION_REPORT.md` | `cc6360a7a668a1c062981c9f08dd7dd949863b148926d241802d630b1d119f30` |

---

## 4. Actual Architecture Reconstruction

1. **Human Principal + `auth_provider.py`:** Unlocks encrypted PKCS#8 Ed25519 key (`0600` POSIX, `sys.stdin.isatty()` enforced) and signs `ApprovalChallenge` with `b"UNIGOV-HUMAN-ASSERTION-V1\x00"` -> `HumanAuthAssertion`.
2. **`TrustedKeyRegistry`:** File-backed JSON outside `.unigov/state.db`, validating `0600`/`0644` permissions and SHA-256 public-key fingerprints.
3. **`TrustedCredentialIssuer` (`credential_issuer.py`):** Rejects machine actors, verifies `HumanAuthAssertion` against the `principal` public key, and signs `HumanApprovalCredential` v1.0 with `b"UNIGOV-HUMAN-APPROVAL-V1\x00"`.
4. **`verify_approval_credential()` (`credential_verifier.py`):** Enforces `Ed25519`-only allowlist, verifies **both** issuer and human assertion Ed25519 signatures, checks `30s` clock skew, expiry, operation bindings, and revocation tables.
5. **UniGov Persistence (`governance_approvals.py`):** `record_verified_human_decision()` executes inside `BEGIN IMMEDIATE` to atomically insert `governance_consumed_nonces` and update `governance_human_approvals` (`credential_id`, `key_id`, `authentication_method`, `credential_sha256`).

---

## 5. Trust-Boundary Analysis

- **Authentication vs. Authorization vs. Integrity vs. Replay vs. Governance:** Clearly separated across `auth_provider.py` (key control + TTY), `credential_issuer.py` (human assertion -> credential), `credential_verifier.py` (Ed25519 + scope + revocation), `consume_approval_nonce()` (single-use SQLite `PRIMARY KEY`), and `evaluate_governance_approval()` (policy + DB provenance).
- **Same-UID Limitation:** Code-level isolation blocks agents/executors/policy-engine from minting credentials via API, **but** same-UID OS isolation (`ptrace`, TTY/env access) remains an open environmental boundary (`RISK-02`).

---

## 6. H1–H5 Implementation Audit & Independent Probes (6/6 PASS)

Independent `/tmp` adversarial probes executed against H1–H5:
- `A1_weak_passphrase_rejected`: **PASS** (empty & short passphrases rejected).
- `A2_A3_A4_wrong_malformed_unencrypted_rejected`: **PASS** (wrong passphrase, malformed PEM, unencrypted PKCS#8 PEM rejected).
- `A5_A6_permissive_mode_and_symlink_rejected`: **PASS** (`0644` private key, symlink to `0644` target, and `0666` registry rejected).
- `C5_C6_C7_assertion_tamper_mismatch_expiry_rejected`: **PASS** (challenge scope mismatch, tampered assertion signature, expired challenge rejected by issuer).
- `D3_D6_algo_allowlist_and_domain_separation`: **PASS** (`none`, `HS256`, `Ed448`, and wrong domain-separation tag rejected).
- `E4_F11_forged_raw_sql_and_atomic_rollback`: **PASS** (failed verification leaves `governance_consumed_nonces == 0` and `PENDING_APPROVAL`; raw SQL `HUMAN_APPROVED` without consumed nonce fails closed with `HUMAN_CREDENTIAL_PROVENANCE_MISSING`).

---

## 7. Human Identity Assurance Assessment

- **Assurance Level:** **Key possession + passphrase knowledge + interactive TTY presence** (`ed25519_tty_pkcs8`).
- **Not Claimed:** Not civil identity, not hardware-backed FIDO2/TPM2 (`fido2` and `tpm2-tools` absent), and not immune to same-UID OS-level compromise.

---

## 8. Dual-Signature Chain Verification

Confirmed in `credential_issuer.py` and `credential_verifier.py`: `HumanAuthAssertion` (`UNIGOV-HUMAN-ASSERTION-V1`) is embedded inside `HumanApprovalCredential` (`UNIGOV-HUMAN-APPROVAL-V1`), and `verify_approval_credential()` independently verifies **both** Ed25519 signatures plus claim consistency (`principal_id`, `key_id`, `approval_request_id`, `operation_id`, `operation_type`, `scope_hash`).

---

## 9. Cryptographic Verification Matrix

Covered across `test_risk01_human_auth.py` (`test_01`–`test_32`) and independent probes (`D3_D6`): invalid sig, payload tamper, `none`/`HS256`/`Ed448`, wrong domain tag, missing bindings, expired/future-dated, `±30s` skew, operation/proposal/digest/version/scope substitutions, and revoked key/credential/principal/issuer all fail closed without mutating `governance_consumed_nonces` or `governance_human_approvals`.

---

## 10. UniGov Authority-Boundary Analysis

Repository-wide grep (`record_human_decision`, `record_verified_human_decision`, `HUMAN_APPROVED`, `TrustedCredentialIssuer`, `issue_credential`, `authenticate_human_principal`) confirmed zero unauthorized callers in `packages/` or `src/`. `record_human_decision()` without a verified credential fails closed (`HUMAN_AUTHENTICATION_REQUIRED`). `UniMemory`, `ReflexiveLearner`, `UniSkill`, `UniVerify`, and `DurablePromotionEngine` boundaries remain intact.

---

## 11. SQLite & Replay-Protection Results

- `record_verified_human_decision()` uses `BEGIN IMMEDIATE` + `consume_approval_nonce()` (`PRIMARY KEY (nonce)`, `UNIQUE (credential_id)`).
- 8-thread `Barrier` concurrent replay (`test_20`) allows exactly `1` success and rejects `7` with `REPLAY_DETECTED`.
- Process restart (`test_31`), DB reopen (`test_32`), and failed-verification rollback (`E4_F11`) all verified.

---

## 12. All 32 Adversarial Tests Assessment (`tests/test_risk01_human_auth.py`)

All 32 tests (`test_01`–`test_32`) were inspected and independently reproduced (`PASSED`):
- `test_01`, `test_09`, `test_26`, `test_27`, `test_29`: Positive auth, sig, key rotation, recovery, audit provenance (**PASS** — exercise real `Ed25519` keys, real `TrustedKeyRegistry`, real SQLite DB).
- `test_02`–`test_08`, `test_10`–`test_18`, `test_21`–`test_25`, `test_28`, `test_30`: Negative/fail-closed checks (**PASS** — exercise real verifier/issuer/DB exceptions).
- `test_19`, `test_20`, `test_31`, `test_32`: Sequential, 8-thread `Barrier` concurrent, process-restart, and DB-reopen replay (**PASS** — genuine concurrency & persistence).

---

## 13. Independent 43-Test Result (`FACT`)

- Command: `UNICORTEX_BRAIN_MEMORY_DB=/tmp/ode006_brain_memory.db PYTHONPATH=. /home/uniai/.local/venv314/bin/pytest tests/test_risk01_human_auth.py tests/test_uf_ma_01_governance_approval.py tests/test_skill_runtime.py -q`
- Result: **`43 passed in 7.59s`**, exit code `0`, `0` failed, `0` skipped.

---

## 14. Independent 432-Test Result (`FACT`)

- Command: `UNICORTEX_BRAIN_MEMORY_DB=/tmp/ode006_brain_memory.db PYTHONPATH=. /home/uniai/.local/venv314/bin/pytest tests/test_risk01_human_auth.py tests/test_uf_ma_01_governance_approval.py tests/test_uf_ma_04_artifact_verification.py tests/test_uf_ma_02_wp1_proposals.py tests/test_uf_ma_02_wp2_promotion.py tests/test_uf_ma_02_wp3_p2_direct_write_elimination.py tests/test_uf_ma_02_wp3_p3_sync_and_write_closure.py tests/test_uf_ma_02_wp3_p5_adversarial_closure.py tests/test_uf_ma_02_wp4_e2e_lifecycle.py tests/test_uf_ma_03_durable_reflection.py tests/test_repo_anatomy_ingestion.py tests/test_skill_runtime.py packages/uniskill/tests/ packages/unigov/tests/ -q`
- Result: **`432 passed in 58.52s`**, exit code `0`, `0` failed, `0` skipped.

---

## 15. RISK-02 Assessment (`OPEN`)

Same-UID process interference (`ptrace`/TTY), raw in-process SQLite filesystem writes, and local wall-clock trust remain outside SQLite ACLs. `RISK-02` stays **OPEN** as a carried architectural condition.

---

## 16. Findings & Severity

1. **`F-AUD-01` (`MEDIUM` — Non-blocking under carried conditions):** Same-UID OS boundary (`RISK-02` overlap) — software PKCS#8 `/dev/tty` custody does not defeat a same-UID OS attacker during unlock; FIDO2/TPM2 or separate OS UID needed to close `RISK-02`.
2. **`F-AUD-02` (`LOW` — Non-blocking for H1–H5, needed for H6 UX):** No `unigov keygen` / `unigov approve` CLI wrapper wired yet in `unigov/cli.py` (Python APIs are complete).
3. **`F-AUD-03` (`LOW` — Defense-in-depth):** `TrustedCredentialIssuer` is stateless and does not track `consumed_challenges` separately from `governance_consumed_nonces` (though issued credentials remain bound to the single `approval_request_id`).
4. **`F-AUD-04` (`INFORMATIONAL`):** Shared runtime/auditor workspace between ODE-005 and ODE-006.

---

## 17. H6 Readiness Assessment

**Verdict:** **`H6_READY_WITH_CARRIED_CONDITIONS`**  
H1–H5 cryptographic verification, replay protection, and fail-closed UniGov integration are verified. H6 controlled activation requires: (a) Founder authorization for H6, (b) CLI/operator script for keygen + `apr-70d8215842f049` signing, and (c) carrying `F-AUD-01` (`RISK-02`).

---

## 18. Production-State Integrity Evidence (`FACT`)

`.unigov/state.db` SHA-256 before and after ODE-006: `299a0fc8abb8721d0d0b9123e7eef87853d6e6a930f9640eff56ecd9b8fd61a3` (0 bytes altered).

---

## 19. Explicit Operations Not Performed (`FACT`)

Zero production keys generated/registered, zero credentials issued/signed for production, zero `.unigov/state.db` writes, zero `apr-70d8215842f049` transitions, zero `UF-MA-02` closure, zero `UF-MA-03` unblocking, and zero git commits/pushes.

---

## 20. Final Verdict & Gates (`A`–`M` All PASS)

- **Gates `A`–`M`:** All 13 gates **PASS** (with `F-AUD-01`..`04` transparently carried).
- **Final Verdict:** **`RISK01_INDEPENDENTLY_VERIFIED_WITH_CARRIED_CONDITIONS`**.

---

## 21. Recommended Next Smallest Action

Founder reviews this audit report and, if accepted, grants explicit authorization for **H6 Controlled Activation** (operator CLI/key setup + cryptographic signing of `apr-70d8215842f049` -> `UF-MA-02` closure).
