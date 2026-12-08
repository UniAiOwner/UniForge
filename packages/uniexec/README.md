# UniExec v2.0

**Status:** Canonical execution runtime at `packages/uniexec` (`version 2.0.0`, module `uniexec`, CLI `uniexec`). Verified across `169 passed, 18 skipped` (portable CI) and `187+ passed, 0 skipped` (privileged Pop!_OS Linux with delegated `cgroup v2`, Bubblewrap, `libseccomp`, RPC, and adversarial tests).

## Goals
- Enforce execution policy outside the untrusted workload.
- Use capability-based authorization (`Policy -> Capability -> Session -> Broker -> Backend -> Audit`).
- Default-deny filesystem, network, process, environment, and host integration access.
- Apply workload-wide resource limits via cgroup v2 (`cpu`, `memory`, `swap=0`, `pids`) and `RLIMIT_*`.
- Produce tamper-evident SQLite WAL HMAC hash-chain audit records with external checkpoints.
- Fail closed whenever required Linux isolation or delegated cgroup v2 is unavailable.

## Quick Start

```bash
# Check host Bubblewrap, libseccomp, and delegated cgroup v2 readiness
uniexec doctor

# Execute an inline Python snippet inside the isolated sandbox
uniexec eval "result = 6 * 7"

# Execute a script file
uniexec run script.py
```

Or programmatically from Python:

```python
from uniexec.runtime import build_default_compat_engine

engine = build_default_compat_engine()
res = engine.execute("result = 21 * 2")
```

## Linux cgroup v2 Prerequisite
On Linux, `LinuxBubblewrapBackend` requires a delegated cgroup v2 parent with `cpu`, `memory`, and `pids` controllers enabled (auto-discovered via `UNIEXEC_CGROUP_PARENT`, `UNIEXEC_LIVE_CGROUP_PARENT`, or `/sys/fs/cgroup/user.slice/user-<uid>.slice/user@<uid>.service`). UniExec never modifies systemd or host cgroup delegation; if unavailable, execution fails closed.

## Residual Limitations
- Current `libseccomp` profile enforces a strict syscall allowlist (`SCMP_ACT_ERRNO(EPERM)` default) rather than a denylist.
- Block I/O bandwidth/IOPS (`io.max`) limits are not enforced.
- Windows has no isolation backend and fails closed.
