# ODE-016 — UniExec Governed Sandbox Execution Integration Report

**Campaign:** `UF-MOTE-ADAPT-04` / `ODE-016`  
**Repository:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge` (`feat/uf-mote-adapt-01-phase1` @ `e28efcb6d29e8433dacf7aff35642a7f3e764b73`)  
**Host Isolation Environment:** `bubblewrap 0.11.0` (`/usr/bin/bwrap`), `libseccomp.so.2`, cgroup v2 delegated parent `/sys/fs/cgroup/user.slice/user-1000.slice/user@1000.service`  
**Final Verdict:** `ODE_016_COMPLETED_WITH_CARRIED_CONDITIONS`

---

## 1. Architecture & Integration Contract

`UnifiedInvocationDispatcher` (`packages/unigov/src/unigov/unified_invocation.py`) now routes `SANDBOX_REQUIRED` capabilities through **UniExec** (`LinuxBubblewrapBackend` + `build_default_compat_engine` + `PolicyBroker` + `UniExecEngine`) while keeping `HOST` and `SANDBOX_BWRAP` execution explicitly separated:

`Authenticate -> Resolve Capability -> Evaluate UniGov Policy -> Authorize -> UniExec PolicyBroker -> ExecutionSessionManager -> LinuxBubblewrapBackend (bwrap + cgroup v2 + libseccomp) -> Verify -> AgentTurnLedger -> Return`

- **Explicit Mode Separation:** `InvocationResult.execution_mode_used` reports `"SANDBOX_BWRAP"`, `"HOST"`, or `"NONE"`.
- **Fail-Closed Host Fallback Prohibition:** When `sandbox_enabled=False`, `preflight().ready == False`, or `bwrap` initialization fails, `SANDBOX_REQUIRED` capabilities return `FAILED` (`SANDBOX_UNAVAILABLE`, `SANDBOX_PREFLIGHT_FAILED`, or `SANDBOX_INIT_ERROR`) with `execution_mode_used="NONE"` — **never** falling back to host execution.
- **POSIX Key/Audit Storage:** UniExec's `state_dir` (which holds `signing.key` and `audit.db`) is placed under `~/.unicortex/uniexec_state/<workspace_hash>` on POSIX `ext4` rather than inside `/media/...` mounts.

## 2. Files Changed / Added

| File | Summary |
| :--- | :--- |
| [unified_invocation.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/packages/unigov/src/unigov/unified_invocation.py) | Added `execution_mode` (`HOST` / `SANDBOX_REQUIRED`) + `sandbox_source_builder` on `CapabilitySpec`, `execution_mode_used` + `sandbox_evidence` on `InvocationResult`, fail-closed UniExec Bubblewrap routing, and built-in `unigov.sandbox.inspect` capability. |
| [test_ode016_uniexec_sandbox_integration.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/tests/test_ode016_uniexec_sandbox_integration.py) | 12 integration, security, and live UniRetail Bubblewrap workload tests (`test_01`..`test_12`). |

## 3. Security & Isolation Verification (Empirical)

1. **PID Namespace Isolation (`test_01`, `test_11`):** Inside `bwrap`, `os.getpid() == 2`.
2. **Host Fallback Prohibited (`test_03`, `test_10`):** Disabled sandbox, failed preflight, and init exception all fail closed with `execution_mode_used == "NONE"`.
3. **Auth & Path Traversal (`test_04`, `test_05`):** Unauthenticated callers and `../../etc/passwd` traversal are rejected before sandbox startup.
4. **Unapproved Host Filesystem Blocked (`test_06`):** Reading `/etc/shadow` inside `bwrap` fails (`FAILED`, `execution_mode_used == "SANDBOX_BWRAP"`).
5. **Zero Host Env Leakage (`test_07`):** `HOST_SECRET_API_KEY` set in host `os.environ` is absent inside `bwrap` (`leaked == False`).
6. **Read-Only Workspace (`test_08`):** Writing `evil.txt` inside the mounted workspace fails inside `bwrap` and leaves host workspace untouched.
7. **Timeout & Process Termination (`test_09`):** Infinite loop with `timeout_seconds=0.3` terminates and returns `TIMED_OUT` (`exit_code=124`).

## 4. Real UniRetail Workload & Android/Gradle Boundary

- **Verified UniRetail Workload Inside `bwrap` (`test_11`):**
  - Command: `uniforge invoke unigov.sandbox.inspect --project /media/uniai/UniAi/PROJECTS_MIGRATED/UniRetail --input-json '{"target_path":"app/src/main/java/com/unicore/uniretail/domain/khata/KhataAgingSummary.kt"}' --json`
  - Observed: `status="COMPLETED"`, `execution_mode_used="SANDBOX_BWRAP"`, `sandbox_evidence["backend"]="LinuxBubblewrapBackend"`, `output["pid"]=2`, `output["has_suppress"]=False`, `output["has_float_double"]=False`, `output["sha256"]="4c025e135c9b3c9257cf117954be01e1d82bb985aa14999a4a87be9c7bbd981b"`, and `AgentTurnLedger.verify_turn_integrity()` = `True`.
- **Android/Gradle Sandbox Boundary (`test_12`):**
  - Empirically tested `gradlew --version` inside `LinuxBubblewrapBackend`: it **fails closed** (`status="FAILED"`, `execution_mode_used="SANDBOX_BWRAP"`, `exit_code != 0`) and never falls back to host.
  - **Root Cause:** `LinuxBubblewrapBackend` is a strict Python-source sandbox (`256MB` `RLIMIT_AS`, `32` `RLIMIT_NPROC`, read-only `/usr`+`/lib`+`/lib64`+`workspace_ro_dir`, `libseccomp` Python allowlist, no network, no writable `.gradle` or Android SDK mount). Full Android/Gradle builds require a dedicated writable JVM/Android container profile rather than this lightweight Python sandbox.

## 5. Regression Test Results

```bash
UNICORTEX_BRAIN_MEMORY_DB=/tmp/ode016_brain_memory3.db \
PYTHONPATH=src:packages/unigov/src:packages/uniskill/src:packages/unimemory/src:packages/univerify/src:packages/uniexec/src:. \
/home/uniai/.local/venv314/bin/pytest \
  tests/test_ode016_uniexec_sandbox_integration.py \
  tests/test_ode015_orchestration_integration.py \
  tests/test_uf_ma_07_unified_invocation.py \
  tests/test_uf_ma_05_progressive_context.py \
  tests/test_uf_ma_06_turn_ledger.py \
  tests/test_h6a_operator_cli.py \
  tests/test_risk01_human_auth.py \
  tests/test_uf_ma_01_governance_approval.py \
  packages/uniexec/tests/test_engine.py \
  packages/uniexec/tests/test_linux_backend.py -q
```
- **Observed Result:** **`165 passed in 49.33s`** (`0 failed`, `0 skipped`).

## 6. Carried Conditions & Open Risks

1. **`RISK-02` (`OPEN`):** Same-UID filesystem access to `.unigov/state.db` remains open.
2. **Experimental Opt-In Flag:** `LinuxBubblewrapBackend` currently requires `allow_unverified_for_testing=True` inside `LinuxSandboxConfig`.
3. **Android/Gradle Workload:** Verified at the boundary (`test_12` fails closed without host fallback); full Gradle JVM execution inside a sandbox requires a separate container profile with writable Gradle cache and JVM memory budget.

**Final Verdict:** `ODE_016_COMPLETED_WITH_CARRIED_CONDITIONS`
