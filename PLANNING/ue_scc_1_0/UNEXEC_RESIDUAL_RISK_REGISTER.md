# UE-SCC 1.0: Residual Risk Register (`GAP-09`)

| Risk ID | Severity | Area | Description & Mitigation |
| :--- | :--- | :--- | :--- |
| **RES-01** | LOW | `platforms/linux.py` | `socket`/`fork` syscalls in seccomp allowlist; mitigated by `--unshare-all` (empty netns), no `execve`, and cgroup `pids.max`. |
| **RES-02** | LOW | `capabilities.py` | In-memory `_revoked_grants` set is unpruned across process lifetime; low impact per-session. |
| **RES-03** | LOW | `capabilities.py`, `audit.py` | `os.chmod(0o600)` applied to main SQLite DB; `-wal`/`-shm` sidecars inherit process umask. |
| **RES-04** | LOW | `rpc.py` | On `ACTION_TIMEOUT`, timed-out worker thread finishes in background while transport returns `ACTION_TIMEOUT`. |
| **RES-05** | LOW | `io_gateway.py` | `build_host_actions(scope=...)` uses configured capability scope (e.g. `"workspace"`) rather than per-file sub-scopes; `WorkspaceIOGateway` enforces `workspace_root` confinement. |
| **RES-06** | LOW | `models.py` | `metadata`/`details` `dict` fields on frozen dataclasses remain mutable if caller retains reference. |
