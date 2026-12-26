# UniForge 2.0 — Serial Master Remediation Plan & Execution Report

**Status:** `COMPLETED_WITH_VERIFIED_REGRESSIONS`  
**Regression Evidence:** `171 passed in 65.20s` (`0 failed, 0 skipped`) across 11 UniForge suites + 14 live `cgroup v2` / `seccomp` / adversarial `bwrap` integration tests (`UNIEXEC_LIVE_CGROUP_PARENT=/sys/fs/cgroup/user.slice/user-1000.slice/user@1000.service`).

---

## Serial TODO Task List & Completion Status

| Step | Task | Status | File(s) Modified | Empirical Verification |
|---|---|---|---|---|
| **1** | Eliminate `UR-REL-001` (`HIGH`) & refactor long functions in `unified_invocation.py` | **DONE** | `packages/unigov/src/unigov/unified_invocation.py` | Replaced silent `except Exception: pass` with `(json.JSONDecodeError, TypeError, ValueError)` + `stdout_parse_error`; extracted `_record_turn_completion` and `_build_sandbox_inspect_source`; `UniReview` score `7.15 -> 8.0` (0 `HIGH`). |
| **2** | Fix global skill `SECURITY_REJECTED` in `ProgressiveContextBuilder` | **DONE** | `packages/unigov/src/unigov/progressive_context.py` | Added `trusted_skill_roots` (`~/.agents/skills`, `~/.gemini/skills`) allowlist strictly for `SKILL` candidates (`source_type == "skill"` or `item_id.startswith("skill:")`) with `..` traversal still blocked; verified by `test_progressive_context_allows_trusted_skill_roots_only_for_skills`. |
| **3** | Add `cgroup v2` resource limits to `JvmGradleBubblewrapRunner` | **DONE** | `packages/uniexec/src/uniexec/platforms/jvm_gradle.py` | Wrapped `bwrap` with `systemd-run --user --scope --quiet -p MemoryMax=6G -p CPUQuota=200% -p TasksMax=256`; verified live via `test_jvm_gradle_real_bwrap_offline_version`. |
| **4** | Empirically verify `LinuxSandboxBackend` live `cgroup v2` & `seccomp` suite | **DONE** | `packages/uniexec/tests/integration/` | Ran all 14 live `cgroup v2` + `seccomp` + adversarial tests (`14 passed in 2.72s`). Preserved `LinuxSandboxConfig.allow_unverified_for_testing=False` default invariant required by `test_linux_backend.py`. |
| **5** | Add `fuseblk` detection & `ext4` `0o700`/`0o600` POSIX state store relocation helpers | **DONE** | `packages/unigov/src/unigov/db.py` | Added `detect_filesystem_type`, `is_non_posix_mount`, `resolve_posix_state_dir`, `migrate_state_to_posix_store`, and `0o600` chmod enforcement on POSIX DBs; verified by `test_posix_state_dir_detection_on_fuseblk_and_tmp`. |
| **6** | Fix `UniMemory` concurrent SQLite locking (`busy_timeout` + WAL retry) | **DONE** | `packages/unimemory/src/unimemory/db.py` | Enforced `PRAGMA busy_timeout = 5000;` before `PRAGMAS` + 3-attempt jittered retry on transient `locked`/`busy` errors. |
| **7** | Add unit tests & run full UniForge + live `cgroup v2` regression suite | **DONE** | `tests/test_ode019_production_readiness.py` | `171 passed in 65.20s` (`0 failed, 0 skipped`). |
| **8** | Persist Master Remediation Plan & Report | **DONE** | `PLANNING/UNIFORGE_REMEDIATION_MASTER_PLAN.md` | Saved. |

---

## Remaining Carried Boundaries (Not Altered Without Explicit Authorization)
1. **`RISK-02` (`OPEN`):** Same-UID process isolation requires OS-level multi-user separation; `migrate_state_to_posix_store()` provides the `ext4` `0o700`/`0o600` relocation primitive for non-POSIX (`fuseblk`) mounts.
2. **`allow_unverified_for_testing` Default (`False`):** Preserved per `test_linux_backend.py` fail-closed contract; production callers remain explicitly opt-in while live `cgroup v2` execution is now empirically verified (`14/14` passed).
