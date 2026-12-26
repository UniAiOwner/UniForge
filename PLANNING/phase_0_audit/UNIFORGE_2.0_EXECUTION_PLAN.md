# UNIFORGE 2.0 EXECUTION PLAN (Post-Phase 0 Roadmap)

**Current Gate:** Phase 0 Reality Check **COMPLETE** (Awaiting Founder Approval to Start Phase 1)

---

## 1. Staged Stabilization & Promotion Pipeline

```text
  [Phase 0: Reality Check]  <-- COMPLETE (436/436 local, CI 47671792883, 8 reports)
             |
             v  (Founder Approval Gate)
  [Phase 1: Packaging, DAG & Merge Gate]
     - Fix DEF-01 (pyproject sibling deps + clean-env install)
     - Fix DEF-02 (break unigov <-> uniskill cycle at uniskill/cli.py:301)
     - Fix DEF-03 (unibus asyncio __del__ teardown warning)
     - Reconcile master (99db584) & merge feature/uniexec-2.0-rewrite (6ba8c06)
             |
             v
  [Phase 2: Staged Doctor & Monorepo CI]
     - Fix DEF-04 (doctor.py staged behavioral contracts)
     - Fix DEF-06 (monorepo CI across root + all 9 packages)
             |
             v
  [Phase 3: Security Promotion & Hardening]
     - Fix DEF-05 / SEC-01,02,03,08,09 (seccomp allowlist, dir_fd, adapter bounds)
             |
             v
  [Phase 4 & 5: Control Plane & Real-Project Validation]
     - UniIdentity / UniObserve / UniRecover consolidation + E2E synthetic build
```

```mermaid
flowchart TD
    P0["Phase 0: Reality Check (DONE)"] --> G1{"Founder Approval"}
    G1 --> P1["Phase 1: Deps + Cycle + Merge"]
    P1 --> P2["Phase 2: Staged Doctor + CI"]
    P2 --> P3["Phase 3: Seccomp Allowlist + IO"]
    P3 --> P4["Phase 4-5: Control Plane + E2E"]
```

---

## 2. Detailed Phase Specifications & Exit Criteria

### Phase 1 — Packaging Hygiene, Cycle Removal & Controlled Merge (Immediate Next)
- **Targets:** `DEF-01`, `DEF-02`, `DEF-03`, `DEF-07`
- **Concrete Changes:**
  1. Remove `from unigov.doctor` in `packages/uniskill/src/uniskill/cli.py:301` so `unigov <-> uniskill` cycle becomes `0` cycles.
  2. Declare internal sibling dependencies in `pyproject.toml` (root + `unigov`, `triad`, `deliberation`) and verify clean-venv installation.
  3. Fix `asyncio` transport close in `packages/unibus` so `PytestUnraisableExceptionWarning` disappears.
  4. Sync local `master` with `origin/master` (`99db584`) and merge `feature/uniexec-2.0-rewrite` via PR after all 436+ tests pass cleanly.
- **Exit Gate:** `0` import cycles, clean-venv install passes, `0` warnings in `unibus`, `436/436` tests green.

### Phase 2 — Operational Health Contracts & Monorepo CI
- **Targets:** `DEF-04`, `DEF-06`
- **Concrete Changes:**
  1. Upgrade `unigov/doctor.py` package health check to verify `DISCOVERED -> INSTALLED -> IMPORTABLE -> FUNCTIONALLY_VERIFIED` per pillar.
  2. Add `.github/workflows/uniforge-monorepo.yml` executing root `pytest tests/` + unit suites across all 9 packages.
- **Exit Gate:** GitHub Actions runs full monorepo unit regression; `uniforge doctor --json` catches simulated broken package imports.

### Phase 3 — Linux Security Promotion & Hardening
- **Targets:** `DEF-05`, `DEF-08`, `DEF-09`
- **Concrete Changes:**
  1. Evaluate & benchmark a strict `libseccomp` syscall allowlist for Python + Bubblewrap workloads.
  2. Pin `dir_fd` (`O_DIRECTORY | O_NOFOLLOW`) in `WorkspaceIOGateway` and add argument range bounds in `adapters.py`.
  3. Graduate `LinuxBubblewrapBackend` out of `allow_unverified_for_testing=True` in `unigov/doctor.py`, `triad`, and `deliberation`.
- **Exit Gate:** All adversarial tests pass without testing-only bypass flags.

### Phase 4 & 5 — Sovereign Control Plane & End-to-End Autonomous Validation
- Consolidate `UniIdentity`, `UniObserve`, and `UniRecover` into existing `unigov`/`unibus`/`unimemory` contracts without fragmenting the 9 pillars, then validate the full `Genesis -> SpecArchitect -> TaskEngine -> UniExec -> UniVerify -> UniMemory` loop on an isolated synthetic workspace.

---

## 3. Immediate Next Step (Waiting for Founder Approval)
Phase 0 is **complete and frozen**. No Phase 1 edits will begin until Founder Shoeb Ahmad approves starting **Phase 1 (`DEF-01`, `DEF-02`, `DEF-03`, `DEF-07`)**.
