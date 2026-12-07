# UniGov 2.1 — U3: Antigravity MCP Lifecycle Contract Execution Matrix

**Branch:** `feature/unigov-2.1-hardening` (`HEAD`: `125b12497451f5764328272e51f1ad800d4ed5a1`)  
**Foundation:** U0 (`UG-001`..`UG-007`), U1 (`UG-101`..`UG-108`), U2 (Five Organs Integration) — ALL CLOSED  
**Authoritative Control Plane:** UniGov (`state_machine.py`, `db.py`, `path_confinement.py`, `executor.py`, `reconciler.py`, `mcp.py`, `mcp_lifecycle.py`)  
**Note on Workstream IDs:** No historical U3 task IDs existed in prior planning docs; `U3-01`..`U3-14` below are derived from the approved U3 Master Execution Plan.

| Workstream | Deliverable (Derived) | Implementation Target | Current Maturity | Dependencies | Security & Governance Controls | Verification & Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `U3-01` | MCP architecture & role boundaries | `mcp.py`, `mcp_lifecycle.py` | Complete | U0, U1, U2 | Agent / MCP / Governance / Execution 4-boundary separation | **CLOSED** (`test_real_mcp_stdio_subprocess_full_lifecycle`) |
| `U3-02` | Antigravity identity & registration | `mcp_lifecycle.py` (`register_agent`, `revoke_agent`) | Complete | `U3-01` | SHA-256 credential hash, duplicate rejection, capability allowlist | **CLOSED** (`test_identity_session_and_authorization_attacks`) |
| `U3-03` | Session & connection lifecycle | `mcp_lifecycle.py` (`open_session`, `get_validated_session`, `close_session`) | Complete | `U3-02` | Session-to-agent binding, expiry, revocation invalidation | **CLOSED** (`test_identity_session_and_authorization_attacks`) |
| `U3-04` | Governed task discovery & claiming | `mcp_lifecycle.py` (`discover_tasks`, `claim_governed_task`) | Complete | `U3-03`, U1 `claim_task` | Read-only discovery, atomic single-owner claim, revision lock | **CLOSED** (`test_verification_failure_recovery_cancellation_and_concurrency`) |
| `U3-05` | Authorization & policy enforcement | `mcp_lifecycle.py` (`grant_human_approval`, `start_execution`) | Complete | `U3-04` | Single-use scoped human approval, anti-spoofing, no self-auth | **CLOSED** (`test_identity_session_and_authorization_attacks`) |
| `U3-06` | Execution lifecycle & heartbeat | `mcp_lifecycle.py` (`start_execution`, `heartbeat`, `report_progress`) | Complete | `U3-05` | Owner-only lease extension, progress never mutates `COMPLETED` | **CLOSED** (`test_real_mcp_stdio_subprocess_full_lifecycle`) |
| `U3-07` | Evidence submission & verification | `mcp_lifecycle.py` (`submit_evidence_and_verify`) | Complete | `U3-06`, U1 `verification_runs` | Path-confined artifacts, independent UniGov verification | **CLOSED** (`test_verification_failure_recovery_cancellation_and_concurrency`) |
| `U3-08` | Completion & dependency unlock | `state_machine.transition_task`, `evaluate_and_unlock_dependents` | Complete | `U3-07` | Only verified `passed=1` evidence unlocks `COMPLETED` & DAG | **CLOSED** (`test_real_mcp_stdio_subprocess_full_lifecycle`) |
| `U3-09` | Cancellation & interruption | `mcp_lifecycle.py` (`cancel_execution`) | Complete | `U3-06` | Governed cancellation, no false `SUCCESS`, audit preserved | **CLOSED** (`test_verification_failure_recovery_cancellation_and_concurrency`) |
| `U3-10` | Recovery & reconciliation | `mcp_lifecycle.py` (`recover_execution`), `reconciler.py` | Complete | `U3-03`..`U3-09` | Re-auth, revision check, lease check, idempotent resume | **CLOSED** (`test_verification_failure_recovery_cancellation_and_concurrency`) |
| `U3-11` | MCP tool & resource contract | `mcp.py` (`TOOLS_MANIFEST`, `TOOL_HANDLERS`, `resources/*`) | Complete | `U3-02`..`U3-10` | 13 new lifecycle tools, 2 read-only resources, structured errors | **CLOSED** (`test_real_mcp_stdio_subprocess_full_lifecycle`) |
| `U3-12` | Security, replay & concurrency | `mcp_lifecycle.py` (`mcp_idempotency`) | Complete | `U3-11` | Durable idempotency, replay/spoof/forgery/traversal rejection | **CLOSED** (`test_identity_session_and_authorization_attacks`) |
| `U3-13` | End-to-end Antigravity integration | `tests/test_u3_antigravity_mcp_lifecycle.py` + isolated `agy` CLI | Complete | `U3-11`, `U3-12` | Real stdio JSON-RPC `run_mcp_server` subprocess + live isolated `agy mcp add` & `agy -p` `unigov_status` invocation | **CLOSED** (`3 passed` + live `agy` client pass) |
| `U3-14` | Documentation & acceptance certification | Execution matrix, `dev_logs.txt`, Acceptance Report | Complete | All above | All 14 Acceptance Gates verified; `196 passed` UniGov, `179 passed` UniExec, `45 passed` Root; `TaskStatus` canonical | **CLOSED** |
