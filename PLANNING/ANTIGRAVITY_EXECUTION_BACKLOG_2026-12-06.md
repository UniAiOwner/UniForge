# UniForge — Antigravity Execution Backlog

**Prepared:** 2026-12-06  
**Applies to:** UniAiOwner/UniForge  
**Execution branch for current UniExec 2.0 work:** feature/uniexec-2.0-rewrite  
**Status vocabulary:** TODO / IN_PROGRESS / PASS / FAIL / BLOCKED / DEFERRED  
**Rule:** status changes require evidence. Do not mark a task PASS from code inspection alone.

---

## Operating rules

- Read the root ANTIGRAVITY_HANDOFF.md before execution.
- Inspect local git state before pulling, switching branches or writing files.
- Preserve user changes and all existing security/test protections.
- Never force-push or directly merge to master.
- Use small commits and record their SHAs.
- Existing UniExec 1.x remains available; UniExec 2.0 is a parallel implementation.
- No untrusted production execution until security promotion gates pass on the target host.

---

## P0 — Restore trustworthy baseline

### UF-P0-01 — Local and remote baseline audit
**Status:** TODO  
**Goal:** Establish exactly what Antigravity is operating on before touching code.

Actions:
1. Record pwd, git status --short, git branch --show-current, git rev-parse HEAD, git log -8 --oneline and git remote -v.
2. Confirm the repository root and whether the local path matches /media/uniai/UniAi/PROJECTS_MIGRATED/UniForge.
3. Fetch remote refs without changing the worktree.
4. Compare local HEAD with origin/master and origin/feature/uniexec-2.0-rewrite.
5. Inspect submodules, untracked files, ignored files and any local-only commits.
6. Record Python version, pytest, Ruff, Bubblewrap version, kernel and cgroup v2 availability.

Acceptance:
- A baseline report exists with branch, SHA, dirty state, runtime versions and remote divergence.
- No user work was discarded.
- No branch switch or destructive Git operation occurred without preserving local changes.

### UF-P0-02 — Fix current UniExec 2.0 Ruff failure
**Status:** TODO  
**Priority:** P0 / immediate  
**Evidence:** GitHub Actions run #206 failed at FLY002 in packages/uniexec-2.0/src/uniexec2/adapters.py around line 230. The pytest step passed.

Actions:
1. Inspect build_prelude_rpc_stubs() and its generated string contract.
2. Replace the literal-list join with a clear lint-compliant construction, preferably a single multiline literal or another explicit equivalent.
3. Preserve the exact generated helper names, signatures, defaults, action IDs and returned behavior.
4. Add or retain a deterministic test asserting the generated prelude contains all expected stubs and remains syntactically valid.
5. Do not accept Ruff's unsafe auto-fix blindly.

Acceptance:
- Ruff reports no FLY002 or new lint findings.
- Adapter/compat tests pass.
- Generated prelude behavior is byte/semantically checked by tests.
- Commit SHA is recorded.

### UF-P0-03 — Re-run UniExec 2.0 CI test suite
**Status:** TODO  
**Depends on:** UF-P0-02

Actions:
1. Run from packages/uniexec-2.0 using the package's Python 3.11 environment.
2. Run python -m pytest.
3. Run ruff check src tests.
4. Run mypy if feasible; report existing and new errors separately because CI currently does not run mypy.
5. Push the scoped commit to feature/uniexec-2.0-rewrite and inspect the resulting Actions run.

Acceptance:
- Test suite has no unexpected failures.
- Every skip is explained and classified as opt-in/environmental or an actual missing test.
- Ruff passes.
- CI run is green; URL and commit SHA are recorded.
- A green CI result is not represented as target-host isolation proof.

### UF-P0-04 — Re-run target-host Bubblewrap/cgroup live verification
**Status:** TODO  
**Priority:** P0 / security-critical  
**Depends on:** UF-P0-03  
**Evidence:** Current CI skips six live Linux integration tests because UNIEXEC_LIVE_CGROUP_PARENT is not configured. A prior local transcript showed Bubblewrap 0.11.0 rejecting --preserve-fds; commit 7fb66919 removed that unsupported option.

Actions:
1. Inspect the current live integration tests and the exact FD handoff implementation.
2. Run the read-only Linux preflight and record Bubblewrap version, kernel, cgroup v2 controllers and delegated parent.
3. Confirm the test host has an explicitly delegated cgroup v2 parent with cpu, memory and pids child controllers enabled.
4. Run the live integration suite using UNIEXEC_LIVE_CGROUP_PARENT.
5. Verify RPC socket access, FD inheritance, host environment secrecy, filesystem boundaries, cgroup attachment, process cleanup and seccomp negative checks.
6. If delegation is unavailable, mark BLOCKED and report the exact missing prerequisite. Do not modify systemd or host cgroup configuration without explicit approval.
7. Do not reintroduce --preserve-fds on Bubblewrap 0.11.0.

Acceptance:
- Every live test is either PASS with captured evidence or BLOCKED with an exact host prerequisite.
- No unexplained skip remains in the target-host report.
- Any failure has a reproducible test and root-cause analysis.
- No production-readiness claim is made from partial results.

### UF-P0-05 — Reconcile UniExec 2.0 implementation documentation
**Status:** TODO  
**Depends on:** UF-P0-01, UF-P0-03

Problem:
- README.md describes socketpair creation, workload FD transfer, Linux backend RPC wiring and host session integration as implemented.
- ARCHITECTURE.md still describes these as pending.
- tests/README.md reports an older count and says Ruff is clean, contrary to the latest run.

Actions:
1. Trace each claimed feature to source code and tests.
2. Mark every item IMPLEMENTED + UNIT-TESTED, LIVE-VERIFIED, PLANNED, or BLOCKED.
3. Update ARCHITECTURE.md, README.md and tests/README.md to match the code.
4. Clearly distinguish CI tests from target-host live tests.
5. Keep the experimental/not-production-ready warning until all promotion gates pass.

Acceptance:
- All three docs agree on the implementation boundary and test evidence.
- No unsupported security claims remain.
- Test counts and dates match reproducible output.

---

## P1 — Close UniExec 2.0 security and integration gaps

### UF-P1-01 — Audit Phase 4 V1 compatibility adapters
**Status:** TODO  
**Depends on:** UF-P0-03

Actions:
- Review adapters.py and compat.py against the existing UniExec 1.x prelude/API.
- Verify every mapped action ID, argument schema, default and return contract.
- Confirm adapters cannot create capabilities or expand scope.
- Verify actor/task/session identity is host-derived, never accepted from workload arguments.
- Test unknown actions, malformed arguments, denied grants, expired/revoked grants and oversized payloads.
- Test that a failed or unavailable adapter fails closed.

Acceptance:
- A documented V1-to-V2 compatibility matrix exists.
- Positive and negative tests cover every registered adapter.
- No ambient or self-granted permission path exists.
- Existing UniExec 1.x behavior remains unchanged.

### UF-P1-02 — Prove engine/session/RPC end-to-end lifecycle
**Status:** TODO  
**Depends on:** UF-P0-04, UF-P1-01

Actions:
- Audit the actual path from engine request through policy decision, capability grant, session creation, Linux launch, RPC dispatch, bounded response, audit record and session close.
- Verify session states CREATED → ACTIVE → CLOSED.
- Verify the host broker obtains actor/task/session identity from trusted session state.
- Verify close blocks further actions and revokes grants.
- Verify supervisor failure, timeout and cancellation close the session and terminate the workload.
- Verify audit records contain task/session/policy/outcome identifiers.

Acceptance:
- One real live integration test exercises the complete path.
- Negative tests prove dispatch is impossible after close or revocation.
- Audit records are emitted for allow, deny, failure and termination paths.
- Documentation reflects the proven path only.

### UF-P1-03 — Implement workload-wide resource enforcement gaps
**Status:** TODO  
**Depends on:** UF-P1-02

Known gaps in current docs:
- Aggregate writable-storage quota.
- I/O bandwidth/IOPS quota.
- Strictly defined aggregate budgets across the entire process tree.
- Clear accounting for input/output and temporary storage.

Actions:
- Define resource policy contracts and defaults.
- Implement only the controls supported by the platform.
- Fail closed when a requested mandatory limit cannot be enforced.
- Add adversarial tests for CPU, memory, PID, file descriptor, storage, output and I/O exhaustion.
- Ensure per-process rlimits are not presented as aggregate enforcement.

Acceptance:
- Every advertised resource budget has a direct enforcement test.
- Unsupported budgets are explicitly reported as unsupported.
- Workload cleanup occurs after quota exhaustion.

### UF-P1-04 — Complete missing adversarial verification suites
**Status:** TODO

Add focused suites without weakening existing tests:
- Network isolation and constrained egress.
- Environment inheritance and secret non-disclosure.
- Filesystem allowlist and write boundaries.
- Aggregate resource exhaustion.
- Process-tree supervision, timeout, cancellation and cleanup.
- Platform capability detection and fail-closed behavior.
- Malformed RPC, fuzzed frames, duplicate keys, nesting and payload bounds.
- Runtime/bootstrap/dependency integrity.

Acceptance:
- Every security property has a direct positive and negative test.
- AST checks are treated only as defense in depth, never as the security boundary.
- Tests execute on the target OS/kernel where the property depends on kernel behavior.

### UF-P1-05 — Audit seccomp and Linux isolation profile
**Status:** TODO  
**Priority:** Security review

Actions:
- Review the current high-risk syscall denylist and its required syscall set.
- Identify residual syscall surface and threat model.
- Decide whether a stricter allowlist is required for the intended workload.
- Review namespace setup, mounts, environment, identity, cgroup gate, FD transfer, writable paths and process supervision.
- Record kernel/Bubblewrap/libseccomp compatibility.
- Do not claim VM-grade isolation.

Acceptance:
- Threat model and residual risks are documented.
- Security reviewer signs off on the policy boundary.
- Required enforcement tests pass on target host.
- Any unsupported guarantee is clearly stated.

### UF-P1-06 — Harden audit durability and tamper evidence
**Status:** TODO

Actions:
- Verify SQLite WAL ledger chain and HMAC behavior.
- Add externally stored checkpoint strategy to detect tail truncation.
- Decide whether durable revocation state is required for the supported lifecycle.
- Verify crash recovery, partial writes, concurrent writers and ledger corruption.
- Ensure secrets/signing keys never enter workload memory or exported diagnostics.

Acceptance:
- Tamper, deletion, reordering and truncation tests exist.
- Recovery behavior is deterministic.
- Key custody and checkpoint ownership are documented.

### UF-P1-07 — Preserve UniExec 1.x and define migration gate
**Status:** TODO

Actions:
- Keep packages/uniexec intact.
- Compare V1 and V2 API contracts and representative execution corpus.
- Document behavioral differences and unsupported features.
- Define compatibility, rollback and migration strategy.
- Do not switch root CLI defaults or delete V1 as part of this milestone.

Acceptance:
- Side-by-side compatibility report exists.
- V1 tests remain green.
- V2 promotion is separately approved by the Founder.

---

## P1 — Root UniForge system integrity

### UF-ROOT-01 — Re-run the complete root verification baseline
**Status:** TODO

Run and record:
- uniforge test
- pytest tests/
- uniforge doctor --json
- unigov audit-self
- unigov drift --skip-llm --unstaged

Acceptance:
- Exact package-by-package counts are recorded.
- Root tests are reported separately from package tests.
- Doctor and self-audit results are captured.
- No test count is copied from README or historical logs.

### UF-ROOT-02 — Audit all nine packages
**Status:** TODO

For each package:
- Read README, pyproject, source modules and tests.
- Verify public CLI/API and package discovery.
- Check dependency direction and portability.
- Check test coverage for negative/error paths.
- Inspect security boundaries, persistence and cleanup.
- Verify package claims against implementation.
- Preserve standalone executables and backward compatibility.

Acceptance:
- Package-by-package status ledger exists with evidence and open defects.
- No package is marked complete solely because old logs say so.

### UF-ROOT-03 — Audit all src/uniforge engineering engines
**Status:** TODO

Inspect activator, CLI, doctor, workspace, Genesis, planner, TaskEngine, SpecArchitect, RepoManager, ReviewEngine, AndroidEngine, DesignEngine, InventionEngine and Synthesizer.

Priorities:
- Verify dynamic package/engine discovery.
- Verify WAVE-FINAL gates and rollback checkpoints.
- Verify spec-to-task wiring and dependency integrity.
- Verify repository operations are scoped and non-destructive.
- Verify Android build/heal and screenshot QA are rollback-safe.
- Verify design generation enforces contrast, 48dp targets and all five UI states.
- Verify invention proposals pass feasibility and Law-000 gates.
- Verify no tool silently mutates external repositories.

Acceptance:
- Each engine has a source-backed status, tests and known gaps.
- End-to-end pipeline tests cover real interactions among the engines.

### UF-ROOT-04 — Reconcile historical plans, brain state and docs
**Status:** TODO

Known discrepancies:
- Root README test badge says 241/241 while quick-start text reports 236.
- Development logs report later test totals (including 273 package tests and 32 root tests in different milestones).
- walkthrough.md reports older totals.
- uniforge_monorepo_plan.md contains older diagnostic/package information.
- unigov_self_upgrade_plan.md lists gaps that later dev_logs report as completed.
- cognitive_brain_state.json reports one :app subproject and zero entities/composables; verify whether this is current or stale.
- UI_DESIGN_100_SOURCES.md title suggests 100 sources while its visible numbering extends beyond 100.

Actions:
- Reconcile every statement against current source and reproducible output.
- Mark historical plans as archived/completed or update them.
- Regenerate cognitive state only through the supported UniGov workflow, not by hand-editing guessed metrics.
- Keep development logs chronological and factual.

Acceptance:
- README, walkthrough, planning docs, cognitive state and test docs agree.
- No unsupported 100%/production-ready claim remains.

---

## P2 — Cross-platform, release and operational maturity

### UF-P2-01 — Windows/Linux parity verification
**Status:** TODO  
**Historical next step:** Windows 10 Pro pull and verification were still pending in the 2026-12-04 log.

Actions:
- Verify package tests, root tests, CLI installation and path handling on Windows 10 Pro.
- Verify Linux behavior remains unchanged.
- Exercise filesystem watcher, IPC, sandbox environment, Git hooks and Android tooling on supported platforms.
- Record unsupported features honestly.

Acceptance:
- Cross-platform matrix with PASS/FAIL/SKIP/BLOCKED and environment details.
- No OS-specific regressions.

### UF-P2-02 — Packaging and fresh-machine bootstrap
**Status:** TODO

Actions:
- Verify installation from a clean clone and fresh Python environment.
- Verify pyproject dependencies and package discovery.
- Verify CLI entry points and optional tools.
- Ensure no hidden symlinks or local machine state are required.
- Test offline bootstrap where applicable.

Acceptance:
- A new developer can clone, install, run doctor and execute tests using documented steps.
- No hardcoded local paths or credentials are required.

### UF-P2-03 — Release/PR readiness
**Status:** TODO  
**Depends on:** all P0 and required P1 tasks

Actions:
- Review all diffs and commit history.
- Run repository secret scan and repository audit.
- Update changelog/dev_logs/README.
- Create a draft PR from feature/uniexec-2.0-rewrite to master only when the Founder approves promotion.
- Include security limitations and target-host evidence.
- Do not auto-merge.

Acceptance:
- Reviewable PR with test evidence, migration notes, residual risks and rollback plan.
- Founder approval before merge.

---

## Task dependency order

1. UF-P0-01 baseline audit.
2. UF-P0-02 Ruff FLY002 fix.
3. UF-P0-03 UniExec 2.0 CI rerun.
4. UF-P0-04 target-host live verification.
5. UF-P0-05 UniExec 2.0 documentation reconciliation.
6. UF-P1-01 compatibility adapter audit.
7. UF-P1-02 end-to-end engine/session/RPC proof.
8. UF-P1-03 resource enforcement gaps.
9. UF-P1-04 adversarial verification suites.
10. UF-P1-05 Linux/seccomp security review.
11. UF-P1-06 audit durability.
12. UF-P1-07 V1/V2 migration gate.
13. UF-ROOT-01 through UF-ROOT-04.
14. UF-P2-01 through UF-P2-03.

Dependencies may be parallelized only when files and test environments do not conflict. Security-critical tasks must not be skipped to accelerate delivery.

---

## Required task completion report

For every task, append:

- Task ID and title.
- Status: PASS / FAIL / BLOCKED / DEFERRED.
- Branch and before/after commit SHA.
- Files changed.
- Root cause or implementation summary.
- Commands executed.
- Test totals: passed / failed / skipped.
- CI run URL, if applicable.
- Security impact and residual risks.
- Documentation/dev-log updates.
- Next dependent task.

**First execution target:** UF-P0-01, followed by UF-P0-02. Do not start unrelated feature development until the current CI failure and baseline are understood.

---

## UniGov 2.1 Deferred Backlog Items

### `UG-003-BL-PYTEST` — Approved Sandbox Pytest Runtime Packaging
- **Status:** OPEN (Deferred from UG-003)
- **Reason:** `/usr/bin/python3` lacks `pytest` in `/usr/lib/python3/dist-packages`, and mounting host `~/.local` is forbidden by filesystem isolation invariants.
- **Required Solution:** Provision an approved, read-only sandbox Python runtime/package profile (e.g. `python3-pytest` under `/usr` or a dedicated read-only runtime mount) so `pytest` / `python -m pytest` can execute inside Bubblewrap without weakening isolation.
- **Current Enforcement:** `pytest` and `python -m pytest` fail closed with `INVALID_COMMAND` (zero host fallback).

### `UG-004-BL-LINT` — Pre-Existing Ruff Lint Cleanup in `unigov` Core Modules
- **Status:** OPEN (Deferred from UG-004D)
- **Reason:** Pre-existing untouched lines in `executor.py`, `sentinel.py`, and `evolution.py` contain `E501`, `S110`, `BLE001`, `F401` (unused `os`/`sys`/`subprocess`/`FileModifiedEvent`/`FileCreatedEvent`), `E402` (post-`sys.path` imports), and `F841` (`sync_res` in `sentinel.py`).
- **Required Solution:** Clean up pre-existing lint issues in a dedicated lint-hygiene pass without mixing them into security-boundary diffs.

### `UG-003-BL-CGROUP-LIVE` — Live Delegated Cgroup v2 UniExec Certification
- **Status:** OPEN (Environment-dependent certification item for U4)
- **Reason:** 17 live cgroup v2 tests in `packages/uniexec/tests/` (`test_adversarial_security.py` [8], `test_linux_sandbox_live.py` [6], `test_adapters_and_compat.py` [1], `test_runtime_and_cli.py` [2]) are skipped when `UNIEXEC_LIVE_CGROUP_PARENT` is not set to an explicitly delegated cgroup v2 parent.
- **Required Solution:** Execute the 17 live cgroup v2 tests in an environment with an explicitly delegated cgroup v2 parent during U4 Adversarial & Release Certification. These 17 skipped tests are NOT counted as verified live sandbox coverage.
