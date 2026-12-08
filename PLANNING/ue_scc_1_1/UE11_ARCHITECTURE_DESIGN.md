# UE11 Target Architecture Design

## 1. RPC Containment & Lock-Safe Dispatch (`UE11-001`)
### Options Evaluated
- **Option A (Killable Subprocess Worker per/pooled Host Action):** Full `SIGKILL` termination on timeout, but breaks in-process `ActionHandler` closures, mocks, and `InMemoryAuditSink` / in-memory `CapabilityAuthority` bindings in `adapters.py`.
- **Option B (Recommended — Bounded Global Worker Semaphore + Lock-Free Handler Execution + `CLOSING` Gate):**
  - `ExecutionSession.dispatch()` acquires `self._lock` ONLY to validate `self._state is ACTIVE`, copy the `grant.to_json()` + check capability, increment `_in_flight_dispatches`, and release `self._lock` BEFORE calling `self._broker.dispatch(...)` (which is stateless/thread-safe). Decrement `_in_flight_dispatches` in `finally`.
  - `HostRPCTransport` uses a bounded `ThreadPoolExecutor` guarded by a global `threading.BoundedSemaphore(max_concurrent_host_workers)` (fail-fast `ACTION_BUSY` / `ACTION_TIMEOUT` if saturated), preventing unbounded thread accumulation.
  - *Trade-off (Explicitly Accepted for Human Sign-Off in ADR-01):* Pure Python threads cannot be `SIGKILL`-ed mid-C-call; blocking I/O handlers (like FIFOs) are eliminated at the source (`O_NONBLOCK` + `S_ISREG` in `UE11-006`), while `session.close()` no longer deadlocks waiting on a blocked handler!

## 2. Session Lifecycle State Machine (`UE11-002`)
States: `NEW` -> `ACTIVE` -> `CLOSING` -> `CLOSED` | `FAILED`.

| From | Event | Guard | To | Side Effect |
| :--- | :--- | :--- | :--- | :--- |
| `NEW` | `activate()` | Valid state | `ACTIVE` | Audit `SESSION_ACTIVATED` |
| `ACTIVE` | `dispatch()` | `state == ACTIVE` | `ACTIVE` | Issue/verify grant, increment in-flight, release lock, execute |
| `ACTIVE` | `close()` | None | `CLOSING` | Block all new `dispatch()` immediately; revoke grants |
| `CLOSING` | `close()` (retry) | All grants revoked & audited | `CLOSED` | Audit `SESSION_CLOSED` |
| `CLOSING` | `close()` (retry) | Revocation raises | `CLOSING` (or `FAILED` if fatal) | Propagate error; `dispatch()` remains denied |
| `CLOSING`/`CLOSED`/`FAILED` | `dispatch()` | Always | Unchanged | Raise `CapabilityError` immediately |

## 3. Atomic Signing-Key Initialization (`UE11-003`)
- Acquire `fcntl.flock(LOCK_EX)` on `<state_dir>/signing.key.lock` (`0o600`).
- Inside lock: if `signing.key` exists, reject symlink (`O_NOFOLLOW`), validate `(st_mode & 0o777) == 0o600` (or non-group/world readable) and `len >= 32`; otherwise write 32 random bytes to temp file (`O_CREAT | O_EXCL | O_NOFOLLOW`, `0o600`), `flush()` + `os.fsync()`, `os.replace(tmp, signing.key)`, and `fsync` parent dir FD.

## 4. Cross-Process Workspace Quota & Special-File Policy (`UE11-004`, `UE11-006`)
- Acquire `fcntl.flock(LOCK_EX)` on a dedicated lockfile (e.g. `<workspace_root>/.uniexec-quota.lock`, excluded from `_current_total_bytes()` and `list_dir()`) across `write_text` and `delete_file` so multiple gateways/processes serialize quota checks.
- `read_text()`: open with `os.O_RDONLY | O_NOFOLLOW | getattr(os, "O_NONBLOCK", 0)`, `os.fstat(fd)`, require `stat.S_ISREG(st.st_mode)` (rejecting FIFOs, sockets, char/block devices, directories).

## 5. Audit Redaction & Checkpoints (`UE11-005`, `UE11-007`)
- Normalize keys by stripping `_`/`-` and lowercasing (`re.sub(r"[^a-z0-9]", "", key.lower())`) against normalized sensitive tokens (`secret`, `token`, `password`, `passwd`, `apikey`, `authorization`, `privatekey`, `accesstoken`, `refreshtoken`, `clientsecret`, `credential`, `sessioncookie`), recursing into `dict` and `list`.
- `build_default_compat_engine()` / `UniExecEngine` optionally persists & verifies `audit.checkpoint` (`save_checkpoint` on clean shutdown / session close, `load_checkpoint` on startup when present).

## 6. Cgroup `io.max` Wiring Decision (`UE11-008` / ADR-02)
- **Recommended (Option B — Explicit Unsupported Contract until Dedicated Privileged Runner):** Keep `CgroupV2Config.io_device` as an internal manager capability, document explicitly in `README.md` + `ARCHITECTURE.md` that `LinuxSandboxConfig` does not expose `io.max` (matching `README.md:40`), and fix `README.md:3, 39` (`169/18` portable / `187` privileged, `libseccomp` `SCMP_ACT_ERRNO(EPERM)` allowlist).
