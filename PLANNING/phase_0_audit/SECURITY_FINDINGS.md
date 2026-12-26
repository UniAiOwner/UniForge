# SECURITY FINDINGS — UniForge & UniExec V2

| Audit Dimension | Observed Result |
| :--- | :--- |
| **Target Runtime** | `packages/uniexec` v2.0.0 (`LinuxBubblewrapBackend` + `CgroupV2Manager`) |
| **Live Adversarial Suite** | `8/8` passed in `tests/integration/test_adversarial_security.py` + `6/6` in `test_linux_sandbox_live.py` |
| **Hardening Unit Suite** | `8/8` passed in `tests/test_step_a_hardening.py` |
| **Host Modification** | Zero host security settings, cgroups, or seccomp policies modified |

---

## 1. Security Boundary Architecture (UniExec V2)

```text
+----------------------------------------------------------------------+
|                        TRUSTED HOST PROCESS                          |
|  ExecutionRequest -> PolicyBroker (Default Deny + Approval Gates)    |
|                          |                                           |
|                          v ALLOW                                     |
|  CapabilityAuthority (HMAC-SHA256 + SQLiteRevocationStore)           |
|                          |                                           |
|                          v Signed Grants (NEVER leave host!)         |
|  ExecutionSession (CREATED -> ACTIVE -> CLOSED, RLock)               |
|         ^                                                            |
|         | HostRPCTransport (Replay check + Deadline + JSON bounds)   |
|  =======|================== Unix socketpair (fd 3) ==================|
|         |                                                            |
|  WorkloadRPCClient (No keys, no tokens, no actor/task IDs)           |
|  LinuxBubblewrapBackend (--unshare-all, --clearenv, RO mounts,       |
|    PR_SET_NO_NEW_PRIVS, libseccomp denylist, cgroup v2 cpu/mem/pids) |
|                       UNTRUSTED WORKLOAD                             |
+----------------------------------------------------------------------+
```

```mermaid
flowchart TD
    R["Untrusted Script"] --> P["PolicyBroker (Deny Default)"]
    P -->|ALLOW| A["CapabilityAuthority (HMAC)"]
    A --> S["ExecutionSession (Host Only)"]
    S --> C["CgroupV2 + Pre-Exec Gate"]
    C --> B["Bubblewrap + libseccomp"]
    B -->|fd 3 RPC| H["HostRPCTransport (Replay Guard)"]
    H --> K["CapabilityBroker + IO Gateway"]
    K --> L["SQLiteAuditSink (Hash Chain)"]
```

---

## 2. Empirically Verified Security Controls

| Control | Implementation File | Empirical Test Proof |
| :--- | :--- | :--- |
| **Fail-closed default runtime** | `runtime.py:92` (`allow_unverified_for_testing=False`) | `test_runtime_default_disables_unverified_backend` (PASS) |
| **Env secret non-disclosure** | `linux.py:236` (`--clearenv`, `HOME=/nonexistent`) | `test_adversarial_clearenv_hides_host_secrets` (PASS) |
| **Filesystem confinement** | `linux.py:231-265` (`/usr`, `/lib`, `/lib64` RO, no `/home`, no `/etc`) | `test_adversarial_filesystem_isolation_blocks_host_paths_and_writes` (PASS) |
| **Network isolation** | `linux.py:235` (`--unshare-all`) | `test_adversarial_network_namespace_blocks_outbound_sockets` (PASS) |
| **Seccomp + NoNewPrivs** | `linux.py:277-307` (`PR_SET_NO_NEW_PRIVS`, 34-syscall denylist) | `test_adversarial_seccomp_and_no_new_privs_enforced` (`ptrace` -> `EPERM`, PASS) |
| **PID & Memory exhaustion** | `cgroups.py:116-141` (`pids.max`, `memory.max`, `memory.swap.max=0`, `cgroup.kill`) | `test_adversarial_fork_bomb_capped_by_cgroup_pids_and_cleaned_up` & `test_adversarial_memory_exhaustion_is_contained` (PASS) |
| **Output & Timeout bounds** | `linux.py:531-569` (`selectors` budget + `cgroup.kill`) | `test_adversarial_output_flood_and_timeout_clean_up` (PASS) |
| **Workspace traversal/symlink** | `io_gateway.py:33-94` (`..`/abs/null/symlink/`O_NOFOLLOW` + atomic replace) | `test_io_gateway_blocks_traversal_symlink_and_quota_escapes` & `test_adversarial_rpc_blocks_workspace_escape_and_ungranted_actions` (PASS) |
| **RPC replay & deadline** | `rpc.py:145-190` (`_seen_request_ids`, `handler_timeout_seconds`) | `test_rpc_rejects_duplicate_request_id_replay` & `test_rpc_handler_timeout_returns_action_timeout` (PASS) |
| **Durable revocation & audit** | `capabilities.py:27`, `audit.py:269`, `engine.py:157` | `test_sqlite_revocation_persists_across_authority_restarts`, `test_audit_checkpoint_saves_and_detects_tampering`, `test_engine_fails_closed_when_final_audit_append_fails` (PASS) |

---

## 3. Residual Security Gaps & Risks (Verified Open)

| ID | Severity | Finding | File & Symbol | Recommended Action |
| :--- | :---: | :--- | :--- | :--- |
| **SEC-01** | **P1** | `libseccomp` enforces a 34-syscall denylist (`linux.py:291`) rather than a strict syscall allowlist. Novel kernel syscalls outside the 34-item list remain callable inside the namespace. | `packages/uniexec/src/uniexec/platforms/linux.py:291` | Design & benchmark a strict Python/bwrap syscall allowlist in Phase 3. |
| **SEC-02** | **P1** | Cgroup v2 `io.max` (block I/O bandwidth & IOPS throttling) is not configured or enforced in `CgroupV2Manager`. | `packages/uniexec/src/uniexec/platforms/cgroups.py:39` (`_REQUIRED_CONTROLLERS`) | Add optional `io.max` detection/enforcement where host delegates `io` controller. |
| **SEC-03** | **P1** | `unigov/doctor.py:318`, `triad/python_specialist.py:195`, and `deliberation/mcts_planner.py:60` explicitly pass `allow_unverified_for_testing=True` to use the experimental Linux backend. | `doctor.py`, `python_specialist.py`, `mcts_planner.py` | Promote backend out of experimental flag only after SEC-01 & Phase 2/3 sign-off. |
| **SEC-04** | **P2** | `adapters.py` default handlers rely on `rpc.py` JSON/type validation and do not enforce per-action JSON schemas (e.g. `top_k` bounds). | `packages/uniexec/src/uniexec/adapters.py:23-188` | Add strict per-action argument schema/range validation in `adapters.py`. |
| **SEC-05** | **P2** | Windows has no OS isolation backend and fails closed (`BLOCKED`). | `packages/uniexec/src/uniexec/platforms/linux.py:446` | Keep fail-closed on Windows until an AppContainer/Job-Object backend is built. |
| **SEC-06** | **P2** | `WorkspaceIOGateway` checks directory `is_symlink()` and uses `O_NOFOLLOW` on reads, while `write_text` re-verifies parent path after `mkdir`; TOCTOU under concurrent host writers outside single-session locks warrants formal review. | `packages/uniexec/src/uniexec/io_gateway.py:100-142` | Hold directory fd (`dir_fd` / `os.open(..., O_DIRECTORY | O_NOFOLLOW)`) for path operations in Phase 3. |
