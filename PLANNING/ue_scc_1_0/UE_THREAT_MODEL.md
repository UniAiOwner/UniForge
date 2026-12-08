# UE-SCC 1.0: Threat Model (`UniExec 2.0`)

**Scope:** `packages/uniexec/src/uniexec/` (Engine, Linux Bubblewrap + Seccomp Sandbox, Cgroup v2 Governance, Capability Authority, Host RPC Transport, Audit Log, Workspace I/O Gateway).

## 1. Trust Boundaries
1. **Host Control Plane -> Execution Engine (`engine.py`, `policy.py`, `runtime.py`):** Trusted caller supplies `ExecutionRequest` and `ExecutionContext`; `PolicyBroker` enforces default-deny before any session or sandbox starts.
2. **Host Process -> Sandboxed Workload (`platforms/linux.py`, `platforms/cgroups.py`):** Untrusted Python workload executes inside `bwrap --unshare-all --clearenv --new-session --die-with-parent`, `PR_SET_NO_NEW_PRIVS`, `libseccomp` `SCMP_ACT_ERRNO(EPERM)` allowlist, and delegated cgroup v2 (`cpu.max`, `memory.max`, `memory.swap.max=0`, `pids.max`).
3. **Sandboxed Workload -> Host RPC (`rpc.py`, `broker.py`, `capabilities.py`, `session.py`):** Untrusted peer communicates solely over FD `3` (`socketpair`) with 4-byte length-prefixed JSON frames (`<= max_frame_bytes`), strict 3-key schema, no duplicate keys, no `NaN`/`Infinity`, and HMAC-SHA256 signed capability grants.
4. **Host Actions -> Local Filesystem & Audit (`io_gateway.py`, `audit.py`):** Workspace I/O confined to `workspace_root` with pinned `dir_fd` (`O_DIRECTORY | O_NOFOLLOW`); audit records hash-chained (`SHA-256`) and HMAC-SHA256 signed in SQLite WAL.

## 2. Primary Threat Actors & Attack Vectors
- **Malicious Workload Code:** Host FS escape (symlinks, `..`, `/etc/*` workspace mount), fork bomb / OOM / CPU / pipe-buffer deadlock, inherited FD / env secret leakage, `execve` / raw socket abuse.
- **Forged / Replayed RPC Peer:** Oversized frames, duplicate JSON keys, `NaN` injection, forged/expired/revoked/cross-session capability tokens, non-string action arguments, background thread exhaustion via timed-out RPC calls.
- **Concurrent / Crash Faults:** `BaseException` cancellation leaking active sessions, signing-key creation TOCTOU, cgroup directory leak on setup/preemption, audit `head()`/`snapshot()` TOCTOU, workspace quota race.
