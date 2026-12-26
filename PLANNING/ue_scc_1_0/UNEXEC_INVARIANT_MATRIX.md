# UE-SCC 1.0: Security Invariant Matrix (`UniExec 2.0`)

| Invariant | Enforcement Mechanism | Verification Evidence |
| :--- | :--- | :--- |
| **No subprocess fallback on sandbox failure** | `UniExecEngine` blocks when `backend is None`; `LinuxBubblewrapBackend` raises `LinuxIsolationUnavailable` | `test_default_deny.py`, `FAIL_CLOSED=True` |
| **No execution without valid policy authorization** | `PolicyBroker.evaluate()` runs before session open or backend execution | `engine.py:41-50`, `test_policy.py` |
| **No capability scope / type bypass** | `CapabilityAuthority.verify()` HMAC-SHA256 + `_require_str()` in `io_gateway.py` | `test_capabilities.py`, `test_gap02` |
| **No symlink or `..` workspace escape** | `O_DIRECTORY \| O_NOFOLLOW` `dir_fd` pinning across `read_text`, `write_text`, `delete_file`, `list_dir` | `test_gap01`, `test_phase3_hardening.py` |
| **No system root/subdirectory mount** | `forbidden` + `.parents` check (`/`..`/boot`) in `LinuxSandboxConfig` & `_validate_environment` | `test_gap04` |
| **No unbounded resource or stalled-stdin timeout bypass** | Pre-exec `cgroup.attach(pid)` + `b"G"` gate + non-blocking `EVENT_WRITE` stdin + `cgroup.kill()` | `test_gap05`, `test_cgroups.py`, `test_linux_sandbox_live.py` |
| **No `BaseException` session or audit leak** | `try...finally` in `engine.py` + revoke-before-`CLOSED` in `session.py` | `test_gap03`, `test_gap06` |
| **No tamper-prone or secret-leaking audit** | SHA-256 hash chain + HMAC-SHA256 + locked `head()`/`snapshot()` + key redaction | `test_audit.py`, `test_gap07` |
