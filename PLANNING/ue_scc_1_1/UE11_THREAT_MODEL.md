# UE11 Threat Model (`UniExec 2.0` Host-Side Trust Boundaries)

## 1. Protected Assets
1. **Host Process Availability & Thread/Lock Pool** (`rpc.py`, `session.py`, `engine.py`)
2. **Cryptographic Signing Key & Capability Authority** (`runtime.py`, `capabilities.py`)
3. **Workspace Quota & Host I/O Integrity** (`io_gateway.py`, `adapters.py`)
4. **Tamper-Evident Audit Chain & Checkpoints** (`audit.py`)

## 2. Trust Boundaries & Attack Surfaces
- **TB-1 (Untrusted Workload -> Host RPC):** Workload on FD `3` invokes permitted `HostAction`s (`workspace.read`, `memory.recall`, etc.). Abuse: triggering blocking/slow operations (FIFO read, repeated timeouts) to exhaust host threads or deadlock `session.close()`.
- **TB-2 (Concurrent Host Initializers -> `signing.key`):** Two processes calling `build_default_compat_engine()` simultaneously race on `signing.key` creation/truncation, splitting capability/audit HMAC keys.
- **TB-3 (Concurrent Engines/Processes -> Workspace):** Multiple `WorkspaceIOGateway` instances write concurrently to exceed `max_total_bytes` or plant FIFOs/device nodes.
- **TB-4 (Caller Metadata -> Audit DB):** Callers pass camelCase/kebab-case/nested credentials (`privateKey`, `accessToken`, nested dicts) into `AuditRecord.details`, bypassing flat substring redaction; external tail truncation if checkpoints are unused.

## 3. Non-Negotiable Security Invariants
- **INV-11-01:** Host-side RPC timeouts MUST NOT hold `session._lock` or allow unbounded background worker accumulation.
- **INV-11-02:** `ExecutionSession` entering `CLOSING` MUST immediately deny all new `dispatch()` calls; `CLOSED` is unreachable until all grants are revoked and audited.
- **INV-11-03:** `_load_or_create_signing_key` MUST publish atomically via temp file + `fsync` + `os.replace` / exclusive lock; partial keys MUST never be returned or truncated.
- **INV-11-04:** Workspace byte quotas MUST be enforced across gateway instances and OS processes via OS file lock (`fcntl.flock` on a lockfile outside or pinned inside workspace metadata).
- **INV-11-05:** `read_text()` MUST open with `O_NONBLOCK | O_NOFOLLOW`, verify `stat.S_ISREG(st_mode)`, and reject FIFOs/sockets/devices.
- **INV-11-06:** Audit redaction MUST normalize key casing/separators (`privateKey` == `private_key` == `private-key`) and redact recursively across nested dicts/lists.
