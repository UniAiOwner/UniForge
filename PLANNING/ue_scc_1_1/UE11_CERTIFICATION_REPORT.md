# UE-SCC 1.1: Security Remediation & Re-Certification Report

**Campaign:** `UE-SCC-1.1`  
**Branch:** `campaign/ue-scc-1.1` (branched from `master` `1402730ca36311162aa9c159283d3905a148ffa0`)  
**Target Package:** `packages/uniexec/` (`version = "2.0.0"`)

## 1. Remediations Implemented (`UE11-001` – `UE11-010`)
- **`UE11-001` & `UE11-002` (`session.py`, `rpc.py`):** Added `CLOSING` and `FAILED` states to `ExecutionSessionState`; `dispatch()` now copies the grant token and releases `self._lock` before calling `self._broker.dispatch(...)`, preventing blocked handlers from hanging `session.close()`. `close()` transitions to `CLOSING` immediately before revoking grants so failed revocations still deny all dispatches. `HostRPCTransport` enforces a global `_HOST_WORKER_SEMAPHORE` (`16` max concurrent workers).
- **`UE11-003` (`runtime.py`):** `_load_or_create_signing_key()` uses `fcntl.flock(LOCK_EX)` on `signing.key.lock`, rejects symlinks (`O_NOFOLLOW`), validates `0o600` permissions and `>=32` bytes without truncating existing invalid keys, and publishes new keys atomically via temp file + `fsync` + `os.replace` + dir `fsync`.
- **`UE11-004` & `UE11-006` (`io_gateway.py`):** Added cross-process `fcntl.flock(LOCK_EX)` on `.uniexec-quota.lock` around `write_text()`, and updated `read_text()` to open with `O_NONBLOCK | O_NOFOLLOW` and require `stat.S_ISREG(stat_info.st_mode)` (rejecting FIFOs, sockets, and devices).
- **`UE11-005` & `UE11-007` (`audit.py`, `runtime.py`):** Normalized key casing/separators (`re.sub(r"[^a-z0-9]", "", key.lower())`) with recursive JSON object/list redaction, and wired `audit.checkpoint` persistence + startup verification into `SQLiteAuditSink` and `build_default_compat_engine()`.
- **`UE11-008` & `UE11-009` (`packages/uniexec/README.md`):** Updated `README.md` to reflect `169/18` portable / `187+` privileged baseline counts and `SCMP_ACT_ERRNO(EPERM)` syscall allowlist, while preserving explicit `io.max` unsupported status (ADR-02 Option B).

## 2. Empirical Verification (Post-Final-Edit)
- **Portable Profile (`UNIEXEC_LIVE_CGROUP_PARENT` unset):** `178 passed, 18 skipped in 2.21s`
- **Privileged Linux Profile (`UNIEXEC_LIVE_CGROUP_PARENT` set):** `196 passed in 5.89s` (`0` failed, `0` skipped)
- **Ruff (`packages/uniexec/src packages/uniexec/tests`):** `All checks passed!`
- **Cross-Module Integration (`UE11-T14`):** `21 passed in 7.67s`
