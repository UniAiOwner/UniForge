# UniExec v2.0 — Architecture Baseline

**Document state:** Current (`packages/uniexec` v2.0.0). Core API, default-deny policy broker, supervisor orchestration, HMAC-SHA256 capability authority with durable SQLite revocation, host-managed `CREATED -> ACTIVE -> CLOSED` session lifecycle, host capability broker, framed JSON RPC with replay/deadline hardening, scoped `WorkspaceIOGateway`, 13 capability-gated UniForge/UniMemory RPC adapters, `CompatUniExecEngine`, host runtime auto-wiring (`runtime.py`), dependency-free CLI (`cli.py`), SQLite WAL hash-chain audit ledger with external HMAC-signed checkpoints, Linux Bubblewrap + cgroup v2 (`cpu`, `memory`, `pids`) + `libseccomp` denylist, and live Pop!_OS adversarial verification are implemented and tested.

## 1. Trust Model

### Trusted Computing Base (TCB)
- `engine.py` / `compat.py` / `runtime.py` (host supervisor and runtime wiring)
- `policy.py`, `capabilities.py`, `session.py`, `broker.py`, `rpc.py`
- `io_gateway.py` and `adapters.py` (host-side resource and tool adapters)
- `platforms/linux.py` and `platforms/cgroups.py` (isolation and resource backend)
- `audit.py` (tamper-evident SQLite WAL hash-chain + external checkpoint)

Submitted scripts, generated code, task payloads, and RPC arguments are untrusted.

### Core Invariants
1. Untrusted code never decides its own permissions.
2. No ambient authority: access is granted only through explicit, task/scope-bound capabilities.
3. Deny by default.
4. Policy evaluation occurs before workload creation.
5. Required isolation unavailable = execution denied (fail closed).
6. Workload resource budgets are enforced via cgroup v2 (`cpu`, `memory`, `swap=0`, `pids`, `oom.group=1`, `cgroup.kill`) plus `RLIMIT_*` and bounded I/O.
7. The supervisor remains outside the workload's writable namespace.
8. Human approval (`approved_capabilities`) is required for configured high-impact actions (`*.write`, etc.).
9. Every decision, session transition, host action, and outcome is recorded in the HMAC-signed SQLite audit chain.
10. Capability tokens and signing keys remain in trusted host memory and never cross the RPC boundary.

## 2. Request & RPC Lifecycle
`Request -> Validate -> Policy Decision -> Capability Grant -> Host Execution Session -> cgroup Attach Gate -> Bubblewrap Launch -> Framed RPC Dispatch -> Bounded Result -> Session Close & Revoke -> Audit`

For host actions over the local `socketpair`:
`Untrusted Workload (fd 3) -> HostRPCTransport (frame/depth/finite/duplicate-key/replay checks, handler deadline) -> ExecutionSession (ACTIVE) -> CapabilityBroker (grant verify, freeze args, audit-before-dispatch) -> Registered HostAction`

## 3. Implemented Modules (`packages/uniexec/src/uniexec/`)

| Module | Responsibility |
|---|---|
| `models.py` | Immutable `ExecutionRequest`, `ExecutionResult`, `AuditRecord`, `ExecutionStatus` |
| `policy.py` | Default-deny `PolicyBroker`, timeout/size/surrogate checks, human approval gates |
| `capabilities.py` | HMAC-SHA256 `CapabilityAuthority` + durable `SQLiteRevocationStore` |
| `session.py` | Thread-safe `CREATED -> ACTIVE -> CLOSED` `ExecutionSession` & `ExecutionSessionManager` |
| `broker.py` | `CapabilityBroker` with argument deep-freezing and audit-before-dispatch |
| `rpc.py` | Framed JSON RPC (`HostRPCTransport`, `WorkloadRPCClient`), replay & handler timeout guards |
| `io_gateway.py` | `WorkspaceIOGateway` (traversal/symlink/`O_NOFOLLOW` blocking, atomic writes, byte quotas) |
| `adapters.py` | 13 capability-gated `HostAction` adapters (UniMemory, UniVerify, UniBus, Research, Council, Git) |
| `compat.py` | `CompatUniExecEngine` & `LegacyExecutionResult` over V2 engine |
| `runtime.py` | `build_default_compat_engine()` + delegated cgroup v2 auto-discovery |
| `cli.py` | Dependency-free CLI (`version`, `doctor`, `eval`, `run`) |
| `audit.py` | `InMemoryAuditSink`, `SQLiteAuditSink` (HMAC hash-chain), `save_checkpoint`/`load_checkpoint` |
| `platforms/linux.py` | `LinuxBubblewrapBackend` (`--unshare-all`, `--clearenv`, symlink preservation, `libseccomp`, pre-exec PID gate) |
| `platforms/cgroups.py` | `CgroupV2Manager` & `CgroupV2Lease` (`cpu.max`, `memory.max`, `memory.swap.max=0`, `pids.max`, `cgroup.kill`) |

## 4. Residual Limitations
- Linux `libseccomp` enforces a strict syscall allowlist (`SCMP_ACT_ERRNO(EPERM)` default deny) with `PR_SET_NO_NEW_PRIVS`.
- Cgroup v2 `io.max` block I/O bandwidth quotas (`io_device`, `io_rbps`, `io_wbps`) are supported in `CgroupV2Config`/`CgroupV2Manager` when the `io` controller is delegated.
- Windows has no isolation backend and fails closed (`BLOCKED`).
