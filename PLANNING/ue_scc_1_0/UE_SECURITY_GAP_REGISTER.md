# UE-SCC 1.0: Security Gap Register (`UE-P1`)

| Gap ID | Severity | Workstream | File & Line | Summary | Remediation Target |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **GAP-01** | **HIGH** | WS-E (`UE-1409`) | `io_gateway.py:85-103, 236-250` | `read_text` and `list_dir` do not use `_open_pinned_parent_dir_fd` (`O_DIRECTORY \| O_NOFOLLOW`), allowing intermediate parent-dir TOCTOU symlink escape | `UE-R8` |
| **GAP-02** | **HIGH** | WS-D (`UE-1304`) | `io_gateway.py:252-271` | `_scope` returns static `"workspace"` regardless of path; handlers coerce `str(args[...])` instead of strict `isinstance(..., str)` validation | `UE-R5` / `UE-R8` |
| **GAP-03** | **HIGH** | WS-A (`UE-1005`) | `engine.py:76-158` | `BaseException` / cancellation bypasses `session.close()` and `EXECUTION_FINISHED` audit due to missing `try...finally` | `UE-R4` |
| **GAP-04** | **MEDIUM** | WS-B (`UE-1105`) | `platforms/linux.py:110-112, 293-295` | `forbidden` check only rejects exact root match, not subdirectories (`/etc/ssh`, `/root/.ssh`, `/sys/kernel`, `/var`, `/run`, `/boot`) | `UE-R1` |
| **GAP-05** | **MEDIUM** | WS-A/B/C (`UE-1006, 1212`) | `platforms/linux.py:539-552, 594-595`; `cgroups.py:87-100` | `CgroupV2Manager.create()` outside `try...finally`; `CgroupV2Lease.close()` loop can run 0 times on preemption; blocking `stdin.write(source)` before selector deadline | `UE-R3` / `UE-R4` |
| **GAP-06** | **MEDIUM** | WS-D (`UE-1305`) | `session.py:114-123` | `ExecutionSession.close` transitions to `CLOSED` before revoking grants and auditing | `UE-R5` |
| **GAP-07** | **MEDIUM** | WS-A/E (`UE-1406, 1411`) | `runtime.py:59-71`; `audit.py:111-134, 179-188, 242-247` | Signing key TOCTOU (`O_CREAT \| O_TRUNC`); `head()`/`snapshot()` TOCTOU between `verify_chain()` and read; missing secret redaction in `SQLiteAuditSink._payload` | `UE-R7` |
| **GAP-08** | **MEDIUM** | WS-E (`UE-1410`) | `io_gateway.py:156-161` | Unlocked `_current_total_bytes()` quota check allows concurrent `write_text` race past `max_total_bytes` | `UE-R8` |
| **GAP-09** | **LOW** | WS-B/D/E | `linux.py:338-344`; `rpc.py:153-159, 194-196`; `capabilities.py:37, 145`; `models.py:27, 52` | Unconditional socket/fork syscalls (mitigated by `--unshare-all`/no `execve`), unbounded `_revoked_grants`, `-wal`/`-shm` chmod, RPC thread timeout continuation, mutable `dict` in frozen dataclasses | Tracked / Residual |
