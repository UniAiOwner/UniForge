# Phase 4 — Task 4 Assurance (`LinuxSandboxBackend`)

- **Target:** `packages/uniexec/src/uniexec/platforms/linux.py`
- **Default:** `LinuxSandboxConfig.allow_unverified_for_testing = False` (verified by `test_backend_execution_is_disabled_without_explicit_testing_opt_in`).
- **Live cgroup v2 + seccomp + adversarial suite:** **14/14 passed in 2.72s** with `UNIEXEC_LIVE_CGROUP_PARENT=/sys/fs/cgroup/user.slice/user-1000.slice/user@1000.service`.
- **Confidence:** `VERIFIED`
