# BRANCH RECONCILIATION — `master` vs `feature/uniexec-2.0-rewrite`

| Metric | Observed Value |
| :--- | :--- |
| **Inspection Date** | 2026-12-06 |
| **Inspection Commands** | `git show-ref`, `git rev-list --count master..HEAD`, `git diff --stat master..HEAD`, `git status --short` |
| **Local `master`** | `8c3760cd1b170154898fde704e75efb527ec6a42` |
| **Remote `origin/master`** | `99db5842566a06076f5d377a4b157b26bb4ea4d5` (local `master` is 1 commit behind) |
| **Feature Branch (`HEAD`)** | `6ba8c063de250d51a486cb4dc1485e0098fd5b6c` (`origin/feature/uniexec-2.0-rewrite` synced) |
| **Backup Branch** | `948bccde3300646be348162481ea3d16a9f8faf3` (`refs/heads/backup/linux-pre-merge`) |
| **Commit Divergence** | **243 commits** ahead of local `master` |
| **Diff Footprint** | **60 files changed**, **+7,514 insertions**, **-1,228 deletions** |

---

## 1. Branch Topology Diagram

```text
origin/master (99db584)
       ^
       | (1 commit ahead of local master)
local master (8c3760c)
       |
       +---[243 commits, 60 files: +7514 / -1228]---> feature/uniexec-2.0-rewrite (6ba8c06)
                                                       (synced with origin/feature/uniexec-2.0-rewrite)
```

```mermaid
flowchart TD
    M["origin/master (99db584)"] --> LM["local master (8c3760c)"]
    LM -->|"243 commits (+7514/-1228)"| F["feature/uniexec-2.0-rewrite (6ba8c06)"]
    F --> C1["Canonical packages/uniexec v2.0.0"]
    F --> C2["Caller switch: unigov/triad/delib"]
    F --> C3["CI workflow + Handoff docs"]
```

---

## 2. Working Tree State Observed (`git status --short`)

The following local workspace items were present prior to Phase 0 and preserved untouched:
- `M PLANNING/cognitive_brain_state.json`
- `M PLANNING/gsie_task_reviews.json`
- `?? PLANNING/ChatGPT-Check GitHub Access-20261205-2349.md`
- `?? PLANNING/phase_0_audit/` (Phase 0 deliverables only)

---

## 3. Complete File-by-File Reconciliation (`master..HEAD`)

### 3.1 Root & Documentation Files (6 files)
| File | Delta | Purpose on Feature Branch |
| :--- | :---: | :--- |
| `.github/workflows/uniexec-2.0.yml` | `+32` | CI workflow targeting `packages/uniexec` (tests + Ruff) |
| `ANTIGRAVITY_HANDOFF.md` | `+233` | Master handoff specification |
| `PLANNING/ANTIGRAVITY_EXECUTION_BACKLOG_2026-12-06.md` | `+412` | P0–P2 execution backlog |
| `README.md` | `+2/-2` | Updated test badge (`434/434`) and suite comment |
| `dev_logs.txt` | `+30` | Logged 2026-12-06 UniExec v2.0 completion & promotion |
| `walkthrough.md` | `+11/-10` | Updated 9-package + root test totals (`434/434`) |

### 3.2 Migrated External Callers & Root Engine Delta (5 files)
| File | Delta | Exact Change |
| :--- | :---: | :--- |
| `packages/unigov/src/unigov/doctor.py` | `+10/-?` | `check_uniexec_runtime()` switched to `build_default_compat_engine(allow_unverified_for_testing=True)` |
| `packages/triad/sovereign_triad/triad_orchestrator.py` | `+1/-1` | Switched import from `UniExecEngine` to `build_default_compat_engine` |
| `packages/triad/sovereign_triad/python_specialist.py` | `+2/-2` | Switched instantiation to `build_default_compat_engine(allow_unverified_for_testing=True)` |
| `packages/deliberation/mcts_planner.py` | `+8/-?` | Switched `self.sandbox` to `build_default_compat_engine(allow_unverified_for_testing=True)` |
| `src/uniforge/design_engine.py` | `+5` | Minor update carried on branch |

### 3.3 Retired V1 Files Deleted in `packages/uniexec/` (9 files)
| Deleted V1 File | Lines Removed | Replacement in V2 |
| :--- | :---: | :--- |
| `packages/uniexec/src/uniexec/ast_guard.py` | `-129` | Kernel isolation (`linux.py`, `cgroups.py`) + `policy.py` |
| `packages/uniexec/src/uniexec/config.py` | `-51` | `LinuxSandboxConfig`, `CgroupV2Config`, `ExecutionPolicy` |
| `packages/uniexec/src/uniexec/prelude.py` | `-175` | `adapters.py` (13 capability-gated `HostAction` RPC adapters) |
| `packages/uniexec/src/uniexec/sandbox.py` | `-270` | `backend.py`, `platforms/linux.py`, `platforms/cgroups.py`, `rpc.py` |
| `packages/uniexec/tests/test_ast_guard.py` | `-80` | Replaced by `test_policy.py` & `test_adversarial_security.py` |
| `packages/uniexec/tests/test_cli.py` | `-35` | Replaced by `test_runtime_and_cli.py` |
| `packages/uniexec/tests/test_prelude_integration.py` | `-63` | Replaced by `test_adapters_and_compat.py` |
| `packages/uniexec/tests/test_sandbox_isolation.py` | `-68` | Replaced by `test_linux_backend.py` & `test_linux_sandbox_live.py` |
| `packages/uniexec/tests/test_timeout_limit.py` | `-20` | Replaced by `test_cgroups.py` & `test_adversarial_security.py` |

### 3.4 Canonical V2 Files Added/Updated in `packages/uniexec/` (40 files)
- **Docs & Config:** `ARCHITECTURE.md` (`+56`), `README.md` (`~67`), `docs/workload-host-rpc-flow.mmd` (`+15`), `pyproject.toml` (`~49`), `tests/README.md` (`+26`).
- **Source (`src/uniexec/`):** `__init__.py`, `models.py`, `policy.py` (`+150`), `capabilities.py` (`+338`), `session.py` (`+209`), `broker.py` (`+190`), `rpc.py` (`+421`), `io_gateway.py` (`+214`), `adapters.py` (`+259`), `compat.py` (`+182`), `runtime.py` (`+150`), `cli.py`, `engine.py`, `audit.py` (`+337`), `backend.py` (`+24`), `platforms/__init__.py` (`+21`), `platforms/cgroups.py` (`+153`), `platforms/linux.py` (`+592`).
- **Tests (`tests/`):** 17 test files covering 153 test cases (unit + live Pop!_OS + adversarial).

---

## 4. Breaking API Changes (V1 -> V2) & Compatibility Layer

| Symbol | V1 (`master`) | V2 (`feature/uniexec-2.0-rewrite`) | Migration Path |
| :--- | :--- | :--- | :--- |
| `UniExecEngine()` | Zero-arg constructor; `execute(script_code, timeout_seconds)` | Requires `(policy_broker, backend, audit_sink, session_manager)`; `execute(ExecutionRequest, PolicyContext)` | Use `uniexec.runtime.build_default_compat_engine(...)` or `uniexec.compat.CompatUniExecEngine` |
| `get_engine()` | `uniexec.engine.get_engine()` singleton | Removed from `engine.py`; replaced by `build_default_compat_engine()` / `get_compat_engine()` | All repo callers updated; external scripts must use `uniexec.runtime.build_default_compat_engine()` |
| `UniExecPrelude` | In-sandbox direct imports of host DBs (`prelude.py`) | Host-only `build_uniforge_host_actions()` + in-sandbox `build_prelude_rpc_stubs()` (`adapters.py`) | Route through `CompatUniExecEngine` + `ExecutionSessionManager` |
| `ExecutionResult` | Mutable Pydantic model with `token_savings_percent=98.0` | Frozen dataclass (`models.py`) + `LegacyExecutionResult` (`compat.py`) | Use `LegacyExecutionResult` for V1 field compatibility |
| `ASTSafetyGuard` | `ast_guard.py` syntax denylist | Removed (kernel + policy enforcement) | No replacement; intentional security upgrade |

---

## 5. Callers Verified Across Monorepo

A repository-wide search confirmed **zero remaining unmigrated V1 callers** inside `UniForge`:
- `packages/unigov/src/unigov/doctor.py:318` -> migrated (`build_default_compat_engine`)
- `packages/triad/sovereign_triad/triad_orchestrator.py:45` -> migrated (`build_default_compat_engine`)
- `packages/triad/sovereign_triad/python_specialist.py:29,195` -> migrated (`build_default_compat_engine`)
- `packages/deliberation/mcts_planner.py:19,60` -> migrated (`build_default_compat_engine`)
- `src/uniforge/cli.py:264` -> targets `"uniexec"`, which now maps to canonical V2 `packages/uniexec`.

---

## 6. Recommended Canonical Branch Strategy

1. **Hold Merge During Phase 1 Stabilization:** Do **not** merge `feature/uniexec-2.0-rewrite` into `master` until packaging declarations (`DEF-01`), the `unigov <-> uniskill` circular import (`DEF-02`), and `unibus` cleanup warnings (`DEF-03`) are resolved.
2. **Reconcile Local `master` Before PR:** Fast-forward local `master` (`8c3760c`) to `origin/master` (`99db584`) before opening a reviewable PR.
3. **Preserve `backup/linux-pre-merge` (`948bccd`):** Keep intact as an emergency rollback anchor until post-merge verification passes.
