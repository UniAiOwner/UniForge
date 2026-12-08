# UE11 Residual Risk Register

| Risk ID | Status | Severity | Area | Description & Disposition |
| :--- | :--- | :--- | :--- | :--- |
| **`RES-11-01`** | **Accepted / Trade-off** | LOW | `rpc.py` | Under ADR-01 Option B, a C-level blocking syscall in an arbitrary custom `ActionHandler` cannot be `SIGKILL`-ed in-thread; mitigated by `BoundedSemaphore`, lock-free `dispatch()`, and eliminating blocking I/O in `io_gateway.py` (`O_NONBLOCK` + `S_ISREG`). |
| **`RES-11-02`** | **Deferred** | LOW | `platforms/linux.py` | `socket`/`fork` syscalls in seccomp allowlist; mitigated by `--unshare-all`, no `execve`, and `pids.max`. |
| **`RES-11-03`** | **Deferred** | LOW | `capabilities.py` | In-memory `_revoked_grants` set grows across process lifetime; durable store handles cross-restart revocation. |
| **`RES-11-04`** | **Deferred** | LOW | `capabilities.py`, `audit.py` | SQLite `-wal`/`-shm` companion files inherit umask on creation. |
| **`RES-11-05`** | **Deferred** | LOW | `io_gateway.py` | `build_host_actions(scope=...)` uses configured capability scope rather than per-file sub-scopes; `WorkspaceIOGateway` enforces `workspace_root` confinement. |
| **`RES-11-06`** | **Explicitly Unsupported** | LOW | `platforms/cgroups.py` | Under ADR-02 Option B, `io.max` is not exposed on `LinuxSandboxConfig` (`README.md` documents this explicitly). |
