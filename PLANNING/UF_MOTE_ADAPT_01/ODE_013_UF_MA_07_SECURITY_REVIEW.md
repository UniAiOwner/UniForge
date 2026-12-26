# ODE-013 — UF-MA-07 Unified Invocation Contract Security Review

**Execution ID:** ODE-013  
**Target Workstream:** `UF-MA-07` — Unified Governed Invocation Contract  
**Repository:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge`  
**Branch:** `feat/uf-mote-adapt-01-phase1`  
**Status:** `VERIFIED_WITH_CARRIED_CONDITIONS` (`RISK-02` remains `OPEN`)

---

## 1. Threat Model & Attack Surfaces Evaluated

1. **Adapter Bypass & Privilege Spoofing (CLI / JSON / MCP):**
   - `CLIInvocationAdapter`, `JSONInvocationAdapter`, and `MCPInvocationAdapter` all normalize inputs into `InvocationRequest` (`extra="forbid"`) and dispatch through `UnifiedInvocationDispatcher.dispatch()`.
   - Claiming `claimed_principal_type="HUMAN_AUTHENTICATED"` in JSON, CLI, or MCP payloads does **not** grant human approval. All capabilities with `requires_human_approval=True` invoke `evaluate_governance_approval()` and `verify_governance_decision_in_db()` against `.unigov/state.db`.
   - `MCPInvocationAdapter.invoke_tool()` explicitly rejects override keys (`human_approved`, `approved`, `bypass_gov`, `force`) with `DENIED` / `FORBIDDEN_MCP_OVERRIDE_FIELD`, and catches malformed or non-dict arguments cleanly with `FAILED` / `INVALID_MCP_ARGUMENTS`.
2. **Unauthenticated Access:**
   - Capabilities default to `allow_unauthenticated=False`; `PrincipalType.UNAUTHENTICATED` callers are rejected with `DENIED` / `UNAUTHENTICATED_CALLER`.
3. **Path Traversal & Workspace Confinement:**
   - `_check_path_params()` recursively inspects `file_path`, `path`, `target_path`, `workspace_path`, `destination`, `src_path`, and `dst_path` across nested dicts and lists, rejecting `..` segments and paths escaping `project_root` with `DENIED` / `SECURITY_REJECTED` before capability execution.
4. **Secret Exposure & Ledger Integrity:**
   - Outputs and ledger records are scrubbed via `redact_secrets()` before persistence and return.
   - `AgentTurnLedger` (MA-06) records turn lifecycle and SHA-256 hash-chained events (`verify_turn_integrity()` verified).
5. **Payload Bounding, Idempotency & Timeout:**
   - `JSONInvocationAdapter` enforces `MAX_JSON_INPUT_BYTES = 131072`.
   - `idempotency_key` replays return cached results (`idempotent_replay=True`) without re-executing handlers, and mismatched payloads under the same key fail closed (`DENIED` / `IDEMPOTENCY_CONFLICT`).
   - Bounded thread-pool execution enforces `timeout_seconds` (`TIMED_OUT`, `exit_code=124`).

## 2. Cryptographic Human-Principal Verification

- Verified end-to-end in `test_16_governed_capability_executes_after_real_ed25519_human_approval`:
  - First governed invocation returns `AUTHORIZATION_PENDING` (`exit_code=2`) and creates a `PENDING_APPROVAL` record in `.unigov/state.db`.
  - Signing with an ephemeral Ed25519 principal + issuer keypair via `create_approval_challenge()`, `authenticate_human_principal()`, `TrustedCredentialIssuer.issue_credential()`, and `record_verified_human_decision()` transitions the approval to `HUMAN_APPROVED`, allowing subsequent invocation of the exact matching scope.
  - Scope changes (`test_17`) do not reuse approvals for a different scope.

## 3. Residual Risks (Explicitly Disclosed)

- **`RISK-02` (`OPEN`):** Raw in-process filesystem write access to `.unigov/state.db` under the same OS UID remains an unmitigated OS-level trust boundary until a future dedicated OS-isolation workstream.
- **Idempotency Cache Scope:** `UnifiedInvocationDispatcher._idempotency_cache` is per-dispatcher-instance in memory; cross-process durable idempotency persistence is not claimed.
- **Secret Redaction Patterns:** `redact_secrets()` covers sensitive dict keys (e.g. `api_key`, `token`) and configured value regexes (`sk-...`, `Bearer ...`); arbitrary unlabeled token prefixes outside `turn_ledger.py`'s regex list are not automatically masked unless keyed sensitively.
