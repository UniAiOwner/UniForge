# ODE-017 — UniBus + UniWatch Operational Integration Report

**Campaign:** `UF-MOTE-ADAPT-05` / `ODE-017`  
**Repository:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge` (`feat/uf-mote-adapt-01-phase1` @ `e28efcb6d29e8433dacf7aff35642a7f3e764b73`)  
**Final Verdict:** `ODE_017_COMPLETED_WITH_CARRIED_CONDITIONS`

---

## 1. Baseline Architecture & Findings

- **UniBus (`packages/unibus/src/unibus/bus.py`):** Provides SQLite WAL event persistence (`publish_event`, `claim_next_event`, `resolve_event`, `nack_event`), exclusive task leases (`acquire_lease`, `release_lease` returning `(acquired, rec, msg)`), and agent heartbeats. Previously unmounted from `UnifiedInvocationDispatcher`.
- **UniWatch (`packages/uniwatch/src/uniwatch/`):** Provides `UniWatchEngine.check_file()` (`FileWatchAuditResult` with `is_passed`, `errors`, `warnings`), `check_tree()`, `doctor()`, and `sentinel.py` checks. Previously unmounted from `UnifiedInvocationDispatcher`.
- **ODE-016 Trust Gate Investigation (`LinuxSandboxConfig.allow_unverified_for_testing`):**
  - Located in `packages/uniexec/src/uniexec/platforms/linux.py:582-585`.
  - It is an explicit fail-closed safety gate marking `LinuxBubblewrapBackend` as experimental until independently certified for unrestricted production use.
  - It was **preserved** (not silently removed or bypassed).

## 2. Root Causes & Integration Decisions

- Instead of creating a duplicate orchestrator, `UniBusCoordinator` and `UniWatchLifecycleMonitor` were implemented in [operational_lifecycle.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/packages/unigov/src/unigov/operational_lifecycle.py) and wired directly into `UnifiedInvocationDispatcher` ([unified_invocation.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/packages/unigov/src/unigov/unified_invocation.py)).
- **Strict Authority Separation:**
  - `UniGov` = sole authorization authority.
  - `UniBus` = task lease + correlated event coordination (`authoritative=False`).
  - `UniWatch` = lifecycle observation, alert deduplication, stall/missing-transition detection, and read-only file audit (`authoritative=False`).
  - `UniExec` = sandbox execution (`SANDBOX_BWRAP`).
  - `UniVerify` = independent artifact verification.
  - `AgentTurnLedger` = tamper-evident hash chain (`verify_turn_integrity()`).

## 3. Changed-File Inventory

| File | Summary |
| :--- | :--- |
| [operational_lifecycle.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/packages/unigov/src/unigov/operational_lifecycle.py) | `UniBusCoordinator` (task leases, idempotent correlated events, claim/ack/nack) and `UniWatchLifecycleMonitor` (deduplicated `INFO`/`WARNING`/`FAILURE`/`TIMEOUT`/`COMPLETED` observations, stall detection, `UniWatchEngine.check_file()`). |
| [unified_invocation.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/packages/unigov/src/unigov/unified_invocation.py) | Wired `UniBusCoordinator` and `UniWatchLifecycleMonitor` across `dispatch()` and `_finalize()`, added `correlation_id`, `bus_events`, `watch_observations`, `watch_anomalies`, `UniWatch` file audit, and `AgentTurnLedger.verify_turn_integrity()` completion gate. |
| [test_ode017_unibus_uniwatch_integration.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/tests/test_ode017_unibus_uniwatch_integration.py) | 13 integration, failure, recovery, and end-to-end UniRetail tests. |

## 4. Event & Lifecycle Contracts

- **UniBus Topics:** `invocation.execution_started`, `invocation.verified`, `invocation.completed`, `invocation.failed`, `invocation.timed_out`, `invocation.denied`, `invocation.cancelled`, `invocation.authorization_pending`.
- **UniWatch Stages & Severities:** `EXECUTION_STARTED` (`INFO`), `VERIFIED` (`INFO`), `COMPLETED` (`COMPLETED`), `TIMED_OUT` (`TIMEOUT`), `FAILED` / `DENIED` (`FAILURE`), `AUTHORIZATION_PENDING` / `CANCELLED` (`WARNING`).
- **Completion Gate:** `COMPLETED` is reached only after execution succeeds, `AgentTurnLedger.verify_turn_integrity()` returns `True`, and `VERIFIED` is observed.

## 5. End-to-End UniRetail Workload Evidence (`test_13`)

- **Command:** `uniforge invoke unigov.sandbox.inspect --project /media/uniai/UniAi/PROJECTS_MIGRATED/UniRetail --task-id ODE-017-UNIRETAIL-E2E --context-query "KhataAgingSummary Law ACC-001" --input-json '{"target_path":"app/src/main/java/com/unicore/uniretail/domain/khata/KhataAgingSummary.kt"}' --json`
- **UniGov:** `approved=True`, `POLICY_ALLOWED`.
- **UniBus:** Lease acquired for `ODE-017-UNIRETAIL-E2E`, `invocation.completed` published, lease released.
- **UniExec:** `execution_mode_used="SANDBOX_BWRAP"`, `backend="LinuxBubblewrapBackend"`, `output["pid"]=2`.
- **UniWatch:** `uniwatch_file_audit["passed"]=True`, `watch_anomalies=[]`, `COMPLETED` observed.
- **UniVerify:** `verify_execution_artifacts()` -> `VERIFIED`.
- **AgentTurnLedger:** `verify_turn_integrity()` -> `True`.

## 6. Failure, Recovery & Full Regression Results

All 12 failure/recovery scenarios (`test_01`..`test_12`) + `test_13` passed:
- Duplicate task lease (`DUPLICATE_TASK_IN_FLIGHT`), duplicate event dedup, stalled/missing transition detection, UniBus consumer nack/retry, UniWatch disabled (`watch_observations == []`), sandbox startup failure + lease release, timeout (`124`), non-zero exit, UniVerify rejection, ledger integrity failure (`LEDGER_INTEGRITY_FAILED`), retry with idempotency, and cancellation.

**Full Regression Command:**
```bash
UNICORTEX_BRAIN_MEMORY_DB=/tmp/ode017_brain_memory3.db \
PYTHONPATH=src:packages/unigov/src:packages/uniskill/src:packages/unimemory/src:packages/univerify/src:packages/uniexec/src:packages/unibus/src:packages/uniwatch/src:. \
/home/uniai/.local/venv314/bin/pytest \
  tests/test_ode017_unibus_uniwatch_integration.py \
  tests/test_ode016_uniexec_sandbox_integration.py \
  tests/test_ode015_orchestration_integration.py \
  tests/test_uf_ma_07_unified_invocation.py \
  tests/test_uf_ma_05_progressive_context.py \
  tests/test_uf_ma_06_turn_ledger.py \
  tests/test_h6a_operator_cli.py \
  tests/test_risk01_human_auth.py \
  tests/test_uf_ma_01_governance_approval.py \
  packages/unibus/tests/test_events.py \
  packages/unibus/tests/test_leases.py \
  packages/uniwatch/tests/test_sentinel.py \
  packages/uniexec/tests/test_engine.py \
  packages/uniexec/tests/test_linux_backend.py -q
```
- **Observed Result:** **`194 passed in 50.16s`** (`0 failed`, `0 skipped`).

## 7. Open Risks & Carried Conditions

1. **`RISK-02` (`OPEN`):** Same-UID filesystem access to `.unigov/state.db` remains open.
2. **Experimental Sandbox Flag:** `LinuxSandboxConfig.allow_unverified_for_testing=True` remains required until `LinuxBubblewrapBackend` is separately certified for unrestricted production use.
3. **Not Directly Exercised in ODE-017:** Live inotify daemon (`unigov-watcher.service`) background filesystem event streaming and full Android/Gradle container builds.

**Final Verdict:** `ODE_017_COMPLETED_WITH_CARRIED_CONDITIONS`
