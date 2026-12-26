# ISC-P1 — UniExec 2.0 Security Certification Report

**Branch:** `cert/isc-p1-uniexec-security` (base: `v2/master` `8d8daab`)  
**Host Environment:** Linux (`bwrap` + delegated `cgroup v2` parent `/sys/fs/cgroup/user.slice/user-1000.slice/user@1000.service` + `libseccomp`)  
**Test Evidence:** `179 passed, 0 failed, 0 skipped in 4.00s` (`UNIEXEC_LIVE_CGROUP_PARENT` enabled)  
**Lint Evidence:** `ruff check --ignore EXE002 packages/uniexec/src packages/uniexec/tests` -> `All checks passed!`

---

## 1. Verified Security Controls (Empirically Tested)

| Control | Implementation Location | Live Adversarial Test Evidence |
| :--- | :--- | :--- |
| **Strict Syscall Allowlist (Default `EPERM`)** | `packages/uniexec/src/uniexec/platforms/linux.py:322-333` (`seccomp_init(0x00050000 \| errno.EPERM)`) + `PR_SET_NO_NEW_PRIVS` | `test_adversarial_seccomp_and_no_new_privs_enforced` (`PASSED`) |
| **Bubblewrap Filesystem Isolation (`ro` + `--clearenv`)** | `packages/uniexec/src/uniexec/platforms/linux.py` (`LinuxBubblewrapBackend`) | `test_adversarial_clearenv_hides_host_secrets`, `test_adversarial_filesystem_isolation_blocks_host_paths_and_writes` (`PASSED`) |
| **Network Namespace Isolation (`--unshare-net`)** | `packages/uniexec/src/uniexec/platforms/linux.py` | `test_adversarial_network_namespace_blocks_outbound_sockets` (`PASSED`) |
| **Cgroup v2 Resource Limits (`memory`, `cpu`, `pids`) & Cleanup** | `packages/uniexec/src/uniexec/platforms/cgroups.py:65-95` (`CgroupV2Config`, `CgroupV2Lease.attach`, `cgroup.kill`) | `test_adversarial_fork_bomb_capped_by_cgroup_pids_and_cleaned_up`, `test_adversarial_memory_exhaustion_is_contained`, `test_adversarial_output_flood_and_timeout_clean_up` (`PASSED`) |
| **Host RPC & Workspace IO Confinement** | `packages/uniexec/src/uniexec/rpc.py`, `io_gateway.py` | `test_adversarial_rpc_blocks_workspace_escape_and_ungranted_actions`, `test_io_gateway_blocks_traversal_symlink_and_quota_escapes` (`PASSED`) |
| **Fail-Closed Without Sandbox / Audit** | `packages/uniexec/src/uniexec/engine.py`, `runtime.py` | `test_compat_engine_without_backend_fails_closed`, `test_runtime_default_disables_unverified_backend`, `test_engine_fails_closed_when_final_audit_append_fails` (`PASSED`) |

---

## 2. Residual Scope Boundaries (Explicitly Documented)

1. **Block I/O Bandwidth (`io.max`):** `CgroupV2Config` supports `io_device` (`<major>:<minor>`), `io_rbps`, and `io_wbps`, which must be explicitly configured per target block device; `io.max` is not auto-discovered across arbitrary mounts.
2. **Windows Isolation:** Intentionally fails closed (no Windows AppContainer/Job-Object sandbox backend implemented).
3. **Restricted CI Runners:** GitHub-hosted runners without writable `cgroup v2` skip the 17 `UNIEXEC_LIVE_CGROUP_PARENT` live-kernel tests; full kernel-isolation certification requires a Linux host with delegated `cgroup v2` + `bwrap` (verified on this host: `179/179 passed`).

---

## 3. Verdict

**ISC-P1 (UniExec 2.0 Security Certification): `PASS` on supported Linux (`cgroup v2` + `bwrap` + `libseccomp`).**
