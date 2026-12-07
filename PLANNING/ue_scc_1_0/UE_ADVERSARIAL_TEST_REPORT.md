# UE-SCC 1.0: Adversarial & Regression Security Verification Report (`UE-P3`)

**Suite:** `packages/uniexec/tests/` (including `tests/integration/test_adversarial_security.py`, `tests/integration/test_linux_sandbox_live.py`, and `tests/test_ue_scc_remediations.py`)

## 1. Execution Profiles
| Profile | Command | Observed Result |
| :--- | :--- | :--- |
| **Privileged Linux CI** | `UNIEXEC_LIVE_CGROUP_PARENT=/sys/fs/cgroup/user.slice/user-1000.slice/user@1000.service /home/uniai/.local/venv314/bin/python -m pytest packages/uniexec/tests -q --tb=short` | **`187 passed in 5.32s`** (`0` failed, `0` skipped) |
| **Static Lint** | `/home/uniai/.local/venv314/bin/ruff check --ignore EXE002 packages/uniexec/src packages/uniexec/tests` | **`All checks passed!`** |

## 2. Adversarial & Remediation Coverage (`GAP-01`..`GAP-08`)
- **Workspace Symlink Escape (`GAP-01`):** `read_text` and `list_dir` pinned via `O_DIRECTORY | O_NOFOLLOW` `dir_fd`; symlink escape blocked (`test_gap01_read_and_list_block_symlinks`).
- **Host Action Type Validation (`GAP-02`):** Non-string arguments (`None`, `int`) rejected with `WorkspaceIOError` (`test_gap02_host_actions_reject_non_string_args`).
- **Cancellation / `BaseException` Safety (`GAP-03`):** `KeyboardInterrupt` during backend execution still closes session, revokes grants, and records `CANCELLED_OR_ABORTED` + `SESSION_CLOSED` (`test_gap03_engine_closes_session_on_base_exception`).
- **System Subdirectory Rejection (`GAP-04`):** `/etc/ssh`, `/root/.ssh`, `/var/log`, `/sys/kernel` rejected by `LinuxSandboxConfig` (`test_gap04_linux_config_rejects_system_subdirectories`).
- **Large Source Non-Blocking Stdin + Timeout (`GAP-05`):** `> 90 KiB` stalled workload killed at `1.0s` timeout inside live Bubblewrap + cgroup v2 (`test_gap05_large_source_stalled_workload_respects_timeout`).
- **Session Close Revocation Ordering (`GAP-06`):** Failed revocation keeps session non-`CLOSED` so retry succeeds (`test_gap06_session_close_does_not_mark_closed_if_revoke_fails`).
- **Audit Secret Redaction & Atomic Signing Key (`GAP-07`):** `api_key` redacted to `[REDACTED]` in `SQLiteAuditSink`, atomic `0o600` key creation verified (`test_gap07_audit_redacts_secrets_and_key_creation_is_atomic`).
- **Concurrent Write Quota Enforcement (`GAP-08`):** 5 concurrent threads racing `max_total_bytes=1000` never exceed quota (`test_gap08_concurrent_writes_cannot_exceed_quota`).
