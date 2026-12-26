# TEST VERIFICATION REPORT — UniForge 2.0 Phase 0

| Dimension | Observed Value |
| :--- | :--- |
| **Verification Date** | 2026-12-06 |
| **Branch / Commit** | `feature/uniexec-2.0-rewrite` (`6ba8c063de250d51a486cb4dc1485e0098fd5b6c`) |
| **Primary Runner** | `/home/uniai/.local/venv314/bin/python` (Python 3.14.10, `pytest 9.2.0`) |
| **System Sandbox Python** | `/usr/bin/python3` (Python 3.12.3, `pytest 9.0.3`, `ruff 0.15.12`) |
| **Delegated cgroup v2 Parent** | `/sys/fs/cgroup/user.slice/user-1000.slice/user@1000.service` (`cpu`, `memory`, `pids`) |
| **CI Reference** | GitHub Actions Run `47671792883` (`completed` / `success`, `packages/uniexec` only) |

---

## 1. Execution Summary Across All Suites

```text
+-----------------------------------------------------------------------+
|                UNIFORGE EMPIRICAL TEST EXECUTION SUMMARY              |
+-----------------------------------------------------------------------+
|  Root Integration & Engine Suite (pytest tests/)     :  32 /  32 PASS |
|  9-Package Sovereign Suite (uniforge test w/ cgroup) : 404 / 404 PASS |
|  -------------------------------------------------------------------  |
|  Combined Local Target-Host Execution                : 436 / 436 PASS |
|  Hosted GitHub Actions CI (Run 47671792883)          : 137 PASS, 16*  |
|  (*16 live Linux tests skipped in CI: no delegated cgroup on runner)  |
+-----------------------------------------------------------------------+
```

```mermaid
flowchart TD
    T["Test Verification"] --> L["Local Pop!_OS Target"]
    T --> C["GitHub Actions CI"]
    L --> R["Root tests/: 32/32 PASS"]
    L --> P["9 Packages: 404/404 PASS"]
    P --> U["uniexec: 153/153 PASS"]
    C --> CU["uniexec unit: 137 PASS"]
    C --> CS["uniexec live: 16 SKIP"]
    C --> CR["Ruff lint: PASS"]
```

---

## 2. Package-by-Package Empirical Ledger (`uniforge test` + Root `pytest tests/`)

| # | Suite | Path | Passed | Failed | Skipped | Duration | Observed Notes / Warnings |
| :-: | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| 0 | **Root Engines** | `tests/` | **32** | 0 | 0 | `5.01s` | `test_android_engine`, `test_design_engine`, `test_e2e_pipeline`, `test_genesis`, `test_invention_engine`, `test_portability_gate`, `test_repo_manager`, `test_review_engine`, `test_spec_architect`, `test_task_engine` |
| 1 | `unigov` | `packages/unigov` | **92** | 0 | 0 | `15.68s` | All 13 test modules passed |
| 2 | `uniskill` | `packages/uniskill` | **26** | 0 | 0 | `0.78s` | All 10 test modules passed |
| 3 | `unimemory` | `packages/unimemory` | **23** | 0 | 0 | `1.29s` | `test_beacon` (7), `test_cli` (5), `test_unimemory` (11) |
| 4 | `univerify` | `packages/univerify` | **40** | 0 | 0 | `0.45s` | Includes Z3 SMT proofs (`test_z3_prover`, 13 cases) |
| 5 | `uniexec` | `packages/uniexec` | **153** | 0 | 0 | `3.92s` | Includes 17 live Bubblewrap/cgroup/seccomp/RPC/adversarial tests |
| 6 | `unibus` | `packages/unibus` | **29** | 0 | 0 | `3.59s` | **WARN:** `PytestUnraisableExceptionWarning` in `_SelectorTransport.__del__` (`TypeError: 'NoneType' object is not iterable`) |
| 7 | `uniwatch` | `packages/uniwatch` | **24** | 0 | 0 | `0.68s` | Includes `test_inotify`, `test_parsers`, `test_sentinel`, `test_watchdog_cross_platform` |
| 8 | `triad` | `packages/triad` | **9** | 0 | 0 | `0.50s` | `test_sovereign_triad_loop.py` |
| 9 | `deliberation` | `packages/deliberation` | **8** | 0 | 0 | `1.67s` | `test_deliberation_frontal_lobe.py` (includes MCTS + UniExec V2 compat) |
| **Σ** | **Total** | **Monorepo** | **436** | **0** | **0** | **`33.57s`** | **1 non-failing asyncio teardown warning (`unibus`)** |

---

## 3. `packages/uniexec` 17 Test Modules Breakdown (153 Tests)

| Test File | Lines | Category | Key Verified Behaviors |
| :--- | :---: | :--- | :--- |
| `tests/test_models.py` | 11 | Unit | Immutable `ExecutionRequest` & `ExecutionResult` contracts |
| `tests/test_default_deny.py` | 19 | Unit | Default-deny policy baseline |
| `tests/test_policy_configuration.py` | 15 | Unit | Rejects `0`, `-1`, `inf`, `nan`, `bool` in policy limits |
| `tests/test_policy.py` | 115 | Unit | Actor/task binding, UTF-8 surrogate rejection, human approval gates |
| `tests/test_capabilities.py` | 220 | Unit | HMAC-SHA256 signing, expiry, scope binding, duplicate JSON key rejection |
| `tests/test_broker.py` | 156 | Unit | Grant verification before dispatch, argument deep-freezing, audit-first gate |
| `tests/test_session.py` | 193 | Unit | `CREATED -> ACTIVE -> CLOSED` `RLock` FSM, grant revocation on close |
| `tests/test_rpc.py` | 358 | Unit | Framed JSON `!I`, nesting <= 16, `NaN`/`Infinity` rejection, sanitized errors |
| `tests/test_audit.py` | 139 | Unit | SQLite WAL `0o600`, HMAC hash-chain, payload/column tampering detection |
| `tests/test_cgroups.py` | 106 | Unit | Delegated parent validation, positive limits, fail-closed missing controllers |
| `tests/test_linux_backend.py` | 334 | Unit | Bubblewrap arg generation, `/lib` symlink aliases, pre-exec PID gate |
| `tests/test_engine.py` | 193 | Unit | Supervisor orchestration, session lifecycle cleanup, timeout/error mapping |
| `tests/test_adapters_and_compat.py` | 126 | Unit + Live (1) | All 13 `UniExecPrelude` `HostAction`s, `result` extraction, live RPC |
| `tests/test_runtime_and_cli.py` | 118 | Unit + Live (2) | Durable store creation, fail-closed no-cgroup, live CLI `doctor`/`eval`/`run` |
| `tests/test_step_a_hardening.py` | 298 | Unit | `WorkspaceIOGateway`, replay `request_id`, `ACTION_TIMEOUT`, `SQLiteRevocationStore`, external checkpoint, default `allow_unverified_for_testing=False`, final audit failure |
| `tests/integration/test_linux_sandbox_live.py` | 396 | Live Linux (6) | Real Bubblewrap + cgroup v2 + seccomp + RPC fd 3 + session revocation + SQLite audit |
| `tests/integration/test_adversarial_security.py` | 249 | Live Linux (8) | `--clearenv`, RO FS, `--unshare-all` network, `ptrace` `EPERM`, fork bomb, OOM, output flood/timeout, RPC traversal/symlink escape |

---

## 4. `unibus` Teardown Warning Evidence (`PytestUnraisableExceptionWarning`)

Observed during `uniforge test` in `packages/unibus`:
```text
File ".../asyncio/selector_events.py", line 878, in __del__
  self._server._detach(self)
File ".../asyncio/base_events.py", line 308, in _wakeup
  for waiter in waiters:
TypeError: 'NoneType' object is not iterable
```
**Root Cause Classification:** Non-blocking teardown leak where an `asyncio` transport is garbage-collected after the event loop closes. Tracked as **DEF-03 (P1)**.

---

## 5. Hosted CI vs Local Target-Host Distinction

1. **Hosted GitHub Actions (`Run 47671792883`):** Runs `.github/workflows/uniexec-2.0.yml` on `ubuntu-latest` (Python 3.11) for `packages/uniexec` only. `ruff check src tests` and `pytest` pass, but **all live Linux tests requiring `UNIEXEC_LIVE_CGROUP_PARENT` are skipped**.
2. **Missing Root/Sibling CI:** The other 8 packages (`unigov`, `uniskill`, `unimemory`, `univerify`, `unibus`, `uniwatch`, `triad`, `deliberation`) and root `tests/` currently have **no GitHub Actions workflow** (tracked as **DEF-06, P2**).
3. **Rule Compliance:** Zero skipped assertions were counted as passes; local target-host execution ran all 436 tests with `0` skips.
