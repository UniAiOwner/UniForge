# `uniexec.platforms`

Platform-specific OS isolation, resource-control, and build-sandbox backends for UniExec.

## Modules

| Module | Responsibility |
|---|---|
| [`__init__.py`](__init__.py) | Exports `CgroupV2Config`, `CgroupV2Manager`, `CgroupV2Unavailable`, `LinuxBubblewrapBackend`, `LinuxIsolationUnavailable`, `LinuxSandboxConfig` |
| [`linux.py`](linux.py) | `LinuxBubblewrapBackend` (`preflight()`, `execute()`), `verify_sandbox_trust_posture`; enforces cgroup attach before `exec`, bounded streaming I/O, and RPC socketpair lifecycle |
| [`linux_config.py`](linux_config.py) | `LinuxSandboxConfig`, `LinuxPreflightCheck`, `LinuxPreflightReport`, `LinuxIsolationUnavailable`, `OutputLimitExceeded`, `_check_posix_state_dir` (rejects non-POSIX mounts like `ntfs`/`vfat`/`cifs` and permissive modes), `verify_sandbox_trust_posture_with_deps` |
| [`linux_bootstrap.py`](linux_bootstrap.py) | `build_bwrap_args` (`--unshare-all`, `--clearenv`, `--die-with-parent`, `--new-session`), `build_gate_launcher`, `build_sandbox_bootstrap` (`RLIMIT_*`, `PR_SET_NO_NEW_PRIVS`, `libseccomp.so.2` strict syscall allowlist with `0x00050000 \| errno.EPERM` default deny) |
| [`cgroups.py`](cgroups.py) | `CgroupV2Config`, `CgroupV2Manager`, `CgroupV2Lease`, `CgroupV2Unavailable` (`cpu.max`, `memory.max`, `memory.swap.max=0`, `pids.max`, `oom.group=1`, `cgroup.kill`, optional `io.max`) |
| [`jvm_gradle.py`](jvm_gradle.py) | `JvmGradleBubblewrapRunner` & `GradleSandboxResult` — dedicated Bubblewrap (`--unshare-pid`, `--unshare-net`) offline JVM/Android Gradle runner with read-only JDK/SDK/caches and isolated writable `GRADLE_USER_HOME` |

## Key Invariants & Limitations

- **Fail-closed cgroup & userns**: `LinuxBubblewrapBackend` requires Linux, `bwrap`, `libseccomp.so.2`, user-namespace UID mapping, and a delegated `cgroup v2` parent (`cpu`, `memory`, `pids`). Missing any prerequisite fails preflight and blocks execution.
- **No host fallback**: Neither `LinuxBubblewrapBackend` nor `JvmGradleBubblewrapRunner` falls back to unsandboxed host execution.
- **Platform coverage**: Non-Linux hosts (e.g., Windows) have no isolation backend and fail closed.
