# UniExec v2.0

**Status:** Canonical execution runtime at `packages/uniexec` (`version 2.0.0`, module `uniexec`, CLI `uniexec`). Verified across `195 passed, 18 skipped` in standard CI (where the 18 live Linux sandbox & adversarial tests are explicitly gated on `UNIEXEC_LIVE_CGROUP_PARENT`) and full pass when `UNIEXEC_LIVE_CGROUP_PARENT` points to a delegated `cgroup v2` parent with `cpu`, `memory`, and `pids` controllers.

See [`ARCHITECTURE.md`](ARCHITECTURE.md) for the trust model and [`tests/README.md`](tests/README.md) for verification details.

## Goals
- Enforce execution policy outside the untrusted workload (`Policy -> Capability -> Session -> Broker -> Backend -> Audit`).
- Default-deny filesystem, network, process, environment, and host integration access.
- Apply workload-wide resource limits via `cgroup v2` (`cpu`, `memory`, `swap=0`, `pids`, `oom.group=1`, `cgroup.kill`) and `RLIMIT_*`.
- Verify read-only parser/pytest runtimes via SHA-256 manifests ([`trusted_runtime.py`](src/uniexec/trusted_runtime.py), [`parser_sandbox.py`](src/uniexec/parser_sandbox.py)).
- Produce tamper-evident SQLite WAL HMAC hash-chain audit records with external checkpoints ([`audit.py`](src/uniexec/audit.py)).
- Fail closed whenever required Linux isolation or delegated `cgroup v2` is unavailable.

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

## Sub-Modules

- [`src/uniexec/`](src/uniexec/README.md) — Core supervisor, policy broker, capability authority, session manager, framed JSON RPC, I/O gateway, audit ledger, and trusted runtime verifiers
- [`src/uniexec/platforms/`](src/uniexec/platforms/README.md) — Linux Bubblewrap backend, `libseccomp` bootstrap, `cgroup v2` manager, and offline JVM/Gradle Bubblewrap runner

## Linux cgroup v2 Prerequisite & Test Gate
On Linux, [`LinuxBubblewrapBackend`](src/uniexec/platforms/linux.py) requires a delegated `cgroup v2` parent with `cpu`, `memory`, and `pids` controllers enabled (auto-discovered via `UNIEXEC_CGROUP_PARENT`, `UNIEXEC_LIVE_CGROUP_PARENT`, or `/sys/fs/cgroup/user.slice/user-<uid>.slice/user@<uid>.service`). UniExec never modifies systemd or host cgroup delegation; if unavailable, execution fails closed.

To run the 18 gated live Linux integration & adversarial tests:

```bash
UNIEXEC_LIVE_CGROUP_PARENT="/sys/fs/cgroup/user.slice/user-1000.slice/user@1000.service" \
  pytest packages/uniexec/tests -v
```

## Honest Limitations
- Current `libseccomp` profile in [`linux_bootstrap.py`](src/uniexec/platforms/linux_bootstrap.py) enforces a strict syscall allowlist (`0x00050000 | errno.EPERM` default deny) with `PR_SET_NO_NEW_PRIVS`.
- Cgroup v2 `io.max` block I/O limits (`io_device`, `io_rbps`, `io_wbps`) are supported in [`CgroupV2Config`](src/uniexec/platforms/cgroups.py) only when the `io` controller is delegated on the parent cgroup.
- Windows has no isolation backend and fails closed (`BLOCKED`).
- Core package has zero third-party runtime dependencies ([`pyproject.toml`](pyproject.toml)); optional `adapters` extras (`unibus`, `unimemory`) are needed only when wiring live ecosystem adapters.
