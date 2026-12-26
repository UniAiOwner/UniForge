# ODE-015 — UniForge Orchestration & Automatic Context Integration Report

**Campaign:** `UF-MOTE-ADAPT-03` / `ODE-015`  
**Repository:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge` (`feat/uf-mote-adapt-01-phase1` @ `e28efcb6d29e8433dacf7aff35642a7f3e764b73`)  
**Final Verdict:** `ODE_015_COMPLETED_WITH_CARRIED_CONDITIONS`

---

## 1. Baseline Findings & Root Causes

1. **P0-A (`uniforge activate` hang & `Expecting value` baseline sync skip):**
   - `src/uniforge/activator.py`: `_sync_unigov_tasks()` used `json.loads(row[0] or "[]")`, which raised `JSONDecodeError: Expecting value` on whitespace-only `target_files_json` rows and caught the error to silently return `0`.
   - `_sync_unigov_tasks()` used `abs_root.rglob("*")` without pruning `.git/`, `build/`, `node_modules/`, `.gradle/`, etc.
   - `_scan_runtime_pillars()` ran `UniMemory.sync_project_knowledge()`, `change_tracker`, and `kotlin_wiring` synchronously with no timeout, causing 30s+ stalls on large repositories like `UniRetail`.
   - `src/uniforge/cli.py`: `activate_cmd` unconditionally printed `STATUS: 100% OPERATIONAL & READY TO ENGINEER.` even when baseline sync failed.
2. **P0-B (`uniskill` CLI missing from `uniforge`):**
   - `packages/uniskill/src/uniskill/cli.py` defined `app = typer.Typer(...)`, but `src/uniforge/cli.py` never mounted it via `app.add_typer(...)`.
3. **P0-C (`candidates_evaluated=0` in MA-05):**
   - `packages/unigov/src/unigov/unified_invocation.py` called `ProgressiveContextBuilder(...).build(contract, [])` with an empty list instead of calling `assemble_progressive_context()` with `uniskill.router.build_progressive_skill_candidates` and `UniMemoryEngine.retriever`.

## 2. Changes Implemented

| File | Change Summary |
| :--- | :--- |
| [activator.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/src/uniforge/activator.py) | Added daemon-thread `_run_with_timeout()` (prevents `atexit` process hangs), `_iter_code_files_pruned()` directory pruning, per-row malformed JSON resilience, fail-closed `ready`/`gov_status="FAILED"` on sync error/timeout, and bounded pillar scan timeouts. |
| [cli.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/src/uniforge/cli.py) | Mounted `uniskill.cli.app` as `uniforge uniskill`, added `--timeout` and `--json` + fail-closed exit code `1` to `uniforge activate`, and added `uniforge invoke` delegating to MA-07 `unigov.cli.invoke_cmd`. |
| [unified_invocation.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/packages/unigov/src/unigov/unified_invocation.py) | Replaced empty `[]` context build with `assemble_progressive_context()`, wiring `uniskill.registry.DEFAULT_DB_PATH` (or workspace `.uniskill/skills.db`) and `UniMemoryEngine().retriever` while preserving MA-05's non-authoritative boundary. |
| [test_ode015_orchestration_integration.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/tests/test_ode015_orchestration_integration.py) | Added 11 acceptance tests covering all 14 ODE-015 §6 requirements, including live bounded activation of `/media/uniai/UniAi/PROJECTS_MIGRATED/UniRetail`. |

## 3. Empirical Test Results

Command executed:
```bash
UNICORTEX_BRAIN_MEMORY_DB=/tmp/ode015_brain_memory7.db \
PYTHONPATH=src:packages/unigov/src:packages/uniskill/src:packages/unimemory/src:packages/univerify/src:. \
/home/uniai/.local/venv314/bin/pytest \
  tests/test_ode015_orchestration_integration.py \
  tests/test_uf_ma_07_unified_invocation.py \
  tests/test_uf_ma_05_progressive_context.py \
  tests/test_uf_ma_06_turn_ledger.py \
  tests/test_h6a_operator_cli.py \
  tests/test_risk01_human_auth.py \
  tests/test_uf_ma_01_governance_approval.py \
  packages/unigov/tests/test_u3_antigravity_mcp_lifecycle.py -q
```
- **Result:** `124 passed in 45.81s` (`0 failed`, `0 skipped`).
- **Live UniRetail Activation (`test_14`):** `uniforge activate /media/uniai/UniAi/PROJECTS_MIGRATED/UniRetail --timeout 3.0 --json` returned `exit_code=0`, `ready=True`, `gov_status="ACTIVE"`, within `< 15.0s` (zero hang).
- **MA-05 Context Feeding (`test_07_08_09`, `test_10`, `test_11`):** Non-zero `candidates_evaluated` and `selected_count` when candidates exist; `candidates_evaluated == 0` when none exist; `SECURITY_REJECTED` on out-of-workspace paths.
- **MA-07 & Ledger (`test_12_13`):** `uniforge invoke` enforces `AUTHORIZATION_PENDING` (`exit_code=2`) on governed capabilities regardless of `context_query`, and `AgentTurnLedger.verify_turn_integrity()` passes.

## 4. UniExec Boundary Status (For ODE-016)

- `packages/uniexec/src/uniexec/` provides `engine.py`, `runtime.py`, `backend.py`, `broker.py`, and `policy.py`, but `UnifiedInvocationDispatcher` (`packages/unigov/src/unigov/unified_invocation.py`) currently executes capability handlers in a host `ThreadPoolExecutor` rather than routing workloads through UniExec's Bubblewrap sandbox backend.
- Sandbox execution is **not** claimed validated in ODE-015 and remains the explicit target of **ODE-016**.

## 5. Open Risks & Carried Conditions

1. **`RISK-02` (`OPEN`):** Same-UID filesystem write access to `.unigov/state.db` remains unmitigated.
2. **Global Skill Path Confinement:** When `ProgressiveContextBuilder` runs with a project `workspace_root`, global skills stored outside that workspace (`~/.agents/skills/...`) are excluded with `SECURITY_REJECTED` unless workspace-local skills or memory items are present.
3. **UniExec / UniBus / UniWatch End-to-End Workload Execution:** Deferred to ODE-016 and ODE-017.

**Final Verdict:** `ODE_015_COMPLETED_WITH_CARRIED_CONDITIONS`
