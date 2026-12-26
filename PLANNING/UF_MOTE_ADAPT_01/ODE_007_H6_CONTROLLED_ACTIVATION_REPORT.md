# ODE-007 — H6 Controlled Activation & Post-Activation Verification Report

**Execution ID:** `ODE-007`  
**Execution Mode:** `CRITICAL` + `STRICT`  
**Parent Workstream:** `UF-MA-02` — Unified Learning Lifecycle  
**Target Approval:** `apr-70d8215842f049`  
**Final Verdict:** **`H6_COMPLETED_WITH_CARRIED_CONDITIONS`**  

---

## 1. Executive Verdict

- **H6-A (`unigov keygen` + `unigov approve` Operator CLI):** **COMPLETE & VERIFIED** (`F-AUD-02` resolved).
- **H6-B (Founder Production Key Setup):** **COMPLETE & VERIFIED** — Founder Shoeb Ahmad generated encrypted Ed25519 keys interactively on `/dev/tty` outside the repository (`~/.config/unigov/founder_keys/`, `0700`/`0600`) and registered public keys in `~/.config/unigov/trusted_principals.json` (`0600`).
- **H6-C (Cryptographic Approval & `UF-MA-02` Closure):** **COMPLETE & VERIFIED** — `apr-70d8215842f049` signed with `cred-7ebff27e0b524e3c`, nonce atomically consumed, `verify_governance_decision_in_db()` returned `(True, 'HUMAN_RECORD_VALID')`, `evaluate_governance_approval()` returned `approved=True, human_approved=True`, and `UF-MA-02` transitioned to **`COMPLETED`** (`2026-12-12T16:41:59.785644+00:00`), while **`UF-MA-03` remains `BLOCKED`**.

---

## 2. Founder Authorization & Accepted ODE-006 Findings

- **Authorized Scope:** `H6-A -> H6-B -> H6-C` for `apr-70d8215842f049` -> `UF-MA-02` closure.
- **Not Authorized / Not Performed:** `UF-MA-03` unblocking/execution, `RISK-02` remediation, git commit/push.
- **Accepted Findings Preserved:**
  - `F-AUD-01` (`MEDIUM`): Carried condition (`RISK-02` remains `OPEN`; same-UID `ptrace`/TTY limitation).
  - `F-AUD-02` (`LOW`): Resolved via H6-A (`operator_cli.py` + `cli.py`).
  - `F-AUD-03` (`LOW`): Accepted (stateless issuer; `governance_consumed_nonces` + `approval_request_id` binding).
  - `F-AUD-04` (`INFORMATIONAL`): Accepted (shared runtime/workspace independence limitation).

---

## 3. Repository & Key-Custody Baseline (`FACT`)

- **Branch / HEAD:** `feat/uf-mote-adapt-01-phase1` @ `e28efcb6d29e8433dacf7aff35642a7f3e764b73`
- **Python / Cryptography:** `3.14.10` / `50.0.2`
- **H6-B Key Custody & Fingerprints (No Secret Material Exposed):**
  - `~/.config/unigov` (`0700`), `~/.config/unigov/founder_keys` (`0700`), `*.pk8` (`0600`), `trusted_principals.json` (`0600`).
  - Principal Key: `founder-ed25519-2026-01` (`shoeb_ahmad`, `founder`), SHA-256 `6fabe9a3ecc0237f492242f9b556b2297c7fc158bcb8a3e84c9666dc4bba81ec`.
  - Issuer Key: `issuer-ed25519-2026-01` (`unigov-local-founder-issuer`), SHA-256 `487abf97415a4ec9ff073b7c6d35a2e318f8646489be8fae11d7be6a84198fd1`.

---

## 4. H6-A Implementation & Test Evidence (`FACT`)

- `packages/unigov/src/unigov/operator_cli.py`: `run_operator_keygen()`, `run_operator_approve()`, `_reject_symlink()`, `_reject_in_repo_path()` (ignores stale non-repo `~/.git` dir lacking `HEAD`).
- `packages/unigov/src/unigov/cli.py`: `@app.command("keygen")` and `@app.command("approve")` with `enforce_tty=True`.
- `tests/test_h6a_operator_cli.py`: 5 focused CLI tests.

---

## 5. H6-C Post-Activation Verification (`FACT`)

- **Approval Record (`.unigov/state.db?mode=ro`):**
  - `approval_request_id`: `apr-70d8215842f049`
  - `operation_id`: `task.close:UF-MA-02` (`TASK_CLOSURE`)
  - `scope_hash`: `86ce4c72ce7ceefc16df3af5286a06ebf6673d764838801ccd7519d6eb4be30d`
  - `human_status`: `HUMAN_APPROVED` (`approver_id='shoeb_ahmad'`, `approver_role='founder'`)
  - `credential_id`: `cred-7ebff27e0b524e3c`
  - `key_id`: `founder-ed25519-2026-01`
  - `authentication_method`: `ed25519_tty_pkcs8`
  - `credential_sha256`: `2679f07a8d2cc23feba62c5b00af175cc56272dd2e24eeac501a8b525927353c`
  - `decided_at`: `2026-12-12T16:40:49.304382+00:00`
- **Consumed Nonce (`governance_consumed_nonces`):**
  - `nonce`: `819f095fe23aac980d9d201e0a0d0b80c31f775af4f380c19f56d16e5c6d2522` -> `credential_id='cred-7ebff27e0b524e3c'`
- **UniGov Verification Calls:**
  - `verify_governance_decision_in_db(...)`: `True HUMAN_RECORD_VALID`
  - `evaluate_governance_approval(...)`: `approved=True`, `human_approved=True`, `human_approval_status='HUMAN_APPROVED'`
- **Audit Trail (`audit_logs`):** `GOV_HUMAN_APPROVAL_REQUESTED` -> `GOV_CHALLENGE_ISSUED` -> `GOV_HUMAN_APPROVED_CRYPTO` -> `GOV_TASK_CLOSED` (all `passed=1`).

---

## 6. Before / After Governance State (`FACT`)

| Item | Before ODE-007 | After ODE-007 |
| :--- | :--- | :--- |
| `UF-MA-01` | `COMPLETED` | `COMPLETED` |
| `UF-MA-02` | `IN_PROGRESS` | **`COMPLETED`** (`2026-12-12T16:41:59.785644+00:00`) |
| `UF-MA-03` | `BLOCKED` | **`BLOCKED`** |
| `UF-MA-04` | `COMPLETED` | `COMPLETED` |
| `apr-70d8215842f049` | `PENDING_APPROVAL` | **`HUMAN_APPROVED`** (`cred-7ebff27e0b524e3c`) |
| `RISK-02` | `OPEN` | **`OPEN`** (carried condition) |

---

## 7. Post-Activation Regression Results (`FACT`)

- **Command:** `UNICORTEX_BRAIN_MEMORY_DB=/tmp/ode007_post_brain_memory.db PYTHONPATH=. /home/uniai/.local/venv314/bin/pytest tests/test_h6a_operator_cli.py tests/test_risk01_human_auth.py tests/test_uf_ma_01_governance_approval.py tests/test_skill_runtime.py -q`
- **Result:** **`48 passed in 8.12s`** (exit code `0`, `0` failed, `0` skipped).

---

## 8. Carried Conditions, Operations Not Performed & Next Action

- **Carried Conditions:** `RISK-02` (`OPEN`), `F-AUD-01` (same-UID OS boundary), `F-AUD-03`, `F-AUD-04`.
- **Explicitly NOT Performed:** Did NOT unblock or accept `UF-MA-03`, did NOT modify `RISK-02`, did NOT perform canonical skill promotion, and did NOT run git commit/push.
- **Recommended Next Smallest Action:** With `UF-MA-02` now legitimately **`COMPLETED`**, Founder reviews formal governance disposition/authorization for **`UF-MA-03`** (`Durable Reflection Persistence`, already technically verified in ODE-002).
