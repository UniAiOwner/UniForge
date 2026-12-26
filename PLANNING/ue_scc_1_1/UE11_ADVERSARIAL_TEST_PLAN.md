# UE11 Adversarial Test Plan (`ADV-11-01` – `ADV-11-16`)

| Test ID | Category | Threat / Attack Setup | Expected Secure Behavior | Environment |
| :--- | :--- | :--- | :--- | :--- |
| **`ADV-11-01`** | RPC | Handler sleeps indefinitely (`threading.Event.wait()`); RPC timeout fires | Returns `ACTION_TIMEOUT`; `session.close()` completes in `<1s` without hanging | Portable CI |
| **`ADV-11-02`** | RPC | 20 repeated timeout requests saturating `BoundedSemaphore` | Bounded worker count never exceeds cap; excess calls fail closed (`ACTION_BUSY`/`TIMEOUT`) | Portable CI |
| **`ADV-11-03`** | RPC | Concurrent `dispatch()` and `session.close()` while handler blocked | `CLOSING` denies new dispatches immediately; no deadlock | Portable CI |
| **`ADV-11-04`** | RPC | Malformed RPC frames, oversized payloads, host disconnect mid-request | `RPCProtocolError` raised; connection closed cleanly | Portable CI |
| **`ADV-11-05`** | Session | `authority.revoke()` fails on 1st or 2nd grant during `close()` | Session enters `CLOSING`; subsequent `dispatch()` raises `CapabilityError`; retry completes `CLOSED` | Portable CI |
| **`ADV-11-06`** | Session | Concurrent `close()` from 4 threads + expired/revoked/cross-session replay | Idempotent `close()`, single `SESSION_CLOSED` audit, replay denied | Portable CI |
| **`ADV-11-07`** | Session | Audit failure during `close()` | Session stays `CLOSING` (not `ACTIVE` or `CLOSED`); retry succeeds | Portable CI |
| **`ADV-11-08`** | Runtime Key | 8 concurrent processes calling `_load_or_create_signing_key()` | All 8 processes converge on identical 32-byte key; `0o600` perms | Portable CI |
| **`ADV-11-09`** | Runtime Key | Empty (`0` B), truncated (`16` B), symlinked, or `0o644` existing key | Explicit `ValueError`/`OSError` fail-closed; symlink rejected | Portable CI |
| **`ADV-11-10`** | Workspace | Two `WorkspaceIOGateway` instances + two engines + two processes racing `max_total_bytes` | Aggregate bytes strictly `<= max_total_bytes`; failed writes leave quota intact | Portable CI |
| **`ADV-11-11`** | Workspace | Named pipe (`os.mkfifo`), Unix socket, symlink escape, `..` traversal in `read_text()` | Immediate `WorkspaceIOError` without blocking host worker | Portable CI |
| **`ADV-11-12`** | Workspace | TOCTOU parent-dir symlink swap during `read_text()` / `write_text()` | `O_DIRECTORY \| O_NOFOLLOW` `dir_fd` rejects swap | Portable CI |
| **`ADV-11-13`** | Audit | `privateKey`, `PrivateKey`, `private_key`, `private-key`, `accessToken` in nested dicts/lists | All normalized and stored as `"[REDACTED]"` | Portable CI |
| **`ADV-11-14`** | Audit | Missing checkpoint, corrupted checkpoint, tail truncation, rollback | `AuditIntegrityError` raised; never silently passes | Portable CI |
| **`ADV-11-15`** | Resource | Live fork bomb, memory OOM, CPU loop, output flood, stalled >90 KiB stdin | Cgroup/rlimit/timeout kills workload cleanly; `populated 0` cleanup | **Privileged Linux** |
| **`ADV-11-16`** | Resource | Unsupported `io_device` / missing `UNIEXEC_LIVE_CGROUP_PARENT` | Explicit `SKIPPED`/`LinuxIsolationUnavailable`, never false pass | Portable / Privileged |
