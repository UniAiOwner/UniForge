# PRIORITIZED DEFECT BACKLOG — UniForge 2.0

All defects below were **empirically observed** during Phase 0 (`2026-12-06`) on branch `feature/uniexec-2.0-rewrite` (`6ba8c06`).

---

## 1. Defect Distribution

```text
  P0 (Critical / Blocking) : 1  [DEF-01]
  P1 (High / Stabilization): 5  [DEF-02, DEF-03, DEF-04, DEF-05, SEC-01/02/03]
  P2 (Medium / Maturity)   : 4  [DEF-06, DEF-07, SEC-04/05/06]
```

---

## 2. Prioritized Defect Register

| ID | Priority | Title | Observed Evidence (`path:line` / command) | Impact | Recommended Fix | Acceptance Criteria |
| :--- | :---: | :--- | :--- | :--- | :--- | :--- |
| **DEF-01** | **P0** | Undeclared Sibling Dependencies & Clean-Env Install Failure | `pyproject.toml` + `packages/{unigov,triad,deliberation}/pyproject.toml`; `uv pip install --offline` failed (`rc=1`) on `uniexec`, `uniwatch`, `root` | Fresh machine install fails without pre-populated dev venv (`venv314`) or network/build tools | Declare internal dependencies (`[project.optional-dependencies]` / workspace deps), add lockfile & offline bootstrap wheelhouse script | Clean isolated `venv` installs root + all 9 packages and all CLI imports succeed |
| **DEF-02** | **P1** | Circular Dependency (`unigov <-> uniskill`) | `packages/uniskill/src/uniskill/cli.py:301` (`from unigov.doctor`); 31 `uniskill.*` imports in `unigov` | Breaks clean layered packaging, complicates independent installs and topological builds | Remove `unigov.doctor` import from `uniskill/cli.py:301` (inline parity check or inject callback) | AST cross-package import graph across all 9 packages has **0 cycles** (strict DAG) |
| **DEF-03** | **P1** | `unibus` Asyncio Transport Teardown Warning | `uniforge test` -> `packages/unibus`: `PytestUnraisableExceptionWarning` (`_SelectorTransport.__del__` -> `TypeError`) | Indicates unclosed socket/transport resource after loop shutdown; masks real cleanup bugs | Explicitly close asyncio server/transport and await `wait_closed()` before loop teardown | `pytest packages/unibus` runs `29/29` with **0** `PytestUnraisableExceptionWarning` |
| **DEF-04** | **P1** | Shallow Package Check in `uniforge doctor` | `packages/unigov/src/unigov/doctor.py` Check #1 counts directories/files instead of behavioral readiness | Reports `15/15 PASS` even if a package lacks dependencies or fails behavioral smoke test | Implement staged check per package: `DISCOVERED -> INSTALLED -> IMPORTABLE -> FUNCTIONALLY_VERIFIED` | `uniforge doctor --json` outputs per-package stage & catches simulated broken import |
| **DEF-05** | **P1** | Seccomp Denylist & Experimental Opt-In in Callers | `linux.py:291` (denylist), `cgroups.py:39` (no `io.max`); `doctor.py:318`, `python_specialist.py:195`, `mcts_planner.py:60` pass `allow_unverified_for_testing=True` | Novel syscalls outside 34-item list aren't blocked; callers rely on testing flag | Evaluate strict syscall allowlist & `io.max`; promote backend after Phase 3 sign-off | Live adversarial suite passes with seccomp allowlist & without testing-only flag |
| **DEF-06** | **P2** | Missing Monorepo CI Workflow | `.github/workflows/uniexec-2.0.yml` covers `packages/uniexec` only; 8 other packages + root `tests/` have no CI | Regressions in `unigov`, `unimemory`, `univerify`, `unibus`, `uniwatch`, `triad`, `deliberation`, or `src/uniforge` go undetected on GitHub | Add `.github/workflows/uniforge-monorepo.yml` running root `pytest tests/` + all 9 unit suites | GitHub Actions runs root + 9 packages cleanly on every PR |
| **DEF-07** | **P2** | Branch Divergence & Local `master` Lag | `master` (`8c3760c`) is 1 behind `origin/master` (`99db584`); `feature/uniexec-2.0-rewrite` (`6ba8c06`) is 243 ahead | Local `master` cannot fast-forward cleanly without syncing `origin/master` | Reconcile `master` with `origin/master` (`99db584`) before Phase 1 PR merge | Clean PR diff reviewed & merged after Phase 1 gates pass |
| **DEF-08** | **P2** | `adapters.py` Per-Action Argument Bounds | `packages/uniexec/src/uniexec/adapters.py:23-188` | `top_k`, `confidence`, `ttl_seconds` lack strict min/max schema validation in adapters | Add explicit range/type validators per `HostAction` | Negative boundary tests verify out-of-range RPC args are rejected |
| **DEF-09** | **P2** | `WorkspaceIOGateway` Directory-FD Hardening | `packages/uniexec/src/uniexec/io_gateway.py:100-142` | `write_text` checks parent symlinks by path rather than pinned `dir_fd` | Use `os.open(..., O_DIRECTORY | O_NOFOLLOW)` `dir_fd` pinning | Concurrent write/symlink race test passes |
| **DEF-10** | **P2** | Windows Execution Backend Missing | `packages/uniexec/src/uniexec/platforms/linux.py:446` | Windows callers receive `BLOCKED` (fail-closed) | Document as Linux-only v2.0; plan Windows AppContainer/Job Object in Phase 4 | Cross-platform test matrix explicitly verifies fail-closed on `win32` |
