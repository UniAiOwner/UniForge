# UniForge 2.0 — Integrated System Certification Specification (ISC-01 v1.0)

**Status:** Active Governance Baseline (P0 Completed on `v2/master` `8d8daab`)  
**Target Repository:** `UniAiOwner/UniForge-2.0` (`master`)  
**Principle:** Zero new modules or cognitive layers during ISC-01. Certify, integrate, and harden the existing 9 core packages + 16 root orchestration engines into one reproducible, auditable platform.

---

## 1. Certification Architecture & Non-Self-Certification Invariant

- **Governance Host:** `UniGov` tracks the `ISC-01` DAG (`ISC-P0` through `ISC-P5`).
- **Non-Self-Certification Rule:** `UniGov` MUST NEVER certify its own compliance. Every gate requires:
  1. Reproducible terminal/CI test execution (`pytest`, `ruff`, security probes),
  2. Cross-package adapter verification (no mocked-only E2E passes),
  3. Explicit Founder/Human sign-off before release promotion.

---

## 2. Nine Module Acceptance Contracts

| Module | Acceptance Contract |
| :--- | :--- |
| **UniGov 2.1** | Repeatable green CI on both capable Linux (`244 passed`) and restricted GitHub runners (`239 passed, 5 skipped`), fail-closed `SANDBOX_UNAVAILABLE`, atomic state transitions, and MCP lifecycle integrity. |
| **UniExec 2.0** | Verified `LinuxBubblewrapBackend` filesystem (`ro` workspace, scratch tmpfs bounds), network isolation, `cgroup v2` memory/PIDs/CPU limits, child cleanup, and explicit documentation/closure of syscall & I/O limits. |
| **UniMemory 2.0** | Reproducible backup/restore under active WAL, migration `v1–v5` rollback safety, 10k-edge bounded PPR latency benchmark, FTS5 retired-fact exclusion, and cryptographic HMAC human approval + append-only audit triggers. |
| **UniSkill 2.0** | Trust/provenance verification, malicious skill rejection, version conflict handling, and cross-environment SHA-256 parity (`211/211+`). |
| **UniBus** | Multi-client UDS IPC reliability, stale-lease recovery, contention concurrency, and clean resource teardown (zero warnings/leaks). |
| **UniVerify** | Directory-aware `gate` CLI, module-role scoring rubric (constants/exceptions vs functional code), calibrated Z3/invariant proof boundaries, and zero false-pass shortcuts. |
| **UniWatch** | Sustained inotify burst handling, watcher restart recovery, watch-limit exhaustion handling, and UniBus/UniVerify drift event delivery. |
| **Triad** | Measurable defect-detection benchmarks across Python/Kotlin/Security specialists and deterministic conflict resolution. |
| **Deliberation** | Reproducible MCTS/Council planning benchmarks with bounded search-space convergence. |

---

## 3. Cross-Module Dependency & Integration Matrix

- `UniGov <-> UniExec`: Governed verification commands execute strictly inside `LinuxBubblewrapBackend` with `SANDBOX_UNAVAILABLE` fail-closed contract.
- `UniGov <-> UniMemory`: Task/blueprint state and living memory/beacon stay synchronized without cross-package coupling leaks.
- `UniSkill <-> UniGov / UniExec`: Trusted skill execution adheres to capability grants and sandbox policy.
- `UniWatch <-> UniBus <-> UniVerify`: Filesystem drift triggers real bus events and invariant checks cleanly.
- `Master CLI (src/uniforge/)`: Orchestrates all 9 packages without stale version/path assumptions (`pyproject.toml`, `README.md`, `Makefile`).

---

## 4. Security Threat Model

1. **Sandbox Escape / Host Fallback:** Untrusted verify/skill commands attempting filesystem write, network egress, or host subprocess fallback -> Blocked by `LinuxBubblewrapBackend` + `CgroupV2Lease` + fail-closed `SandboxUnavailableError`.
2. **Procedural / Governance Spoofing:** Caller-supplied `approved_by` strings or replay tokens -> Blocked by HMAC-SHA256 / trusted authenticator + `nonce UNIQUE` + `procedural_revoked_approvers` + `BEGIN IMMEDIATE` serialization.
3. **Beacon / Path Traversal:** `../` or symlink escapes or production `--no-strict` bypass -> Blocked by `Path.resolve()` confinement and `PERMISSIVE_OVERRIDE_FORBIDDEN_IN_PROD`.
4. **Silent Data Loss / Fallback:** Silent SQLite `read_only` downgrade or truncated VFS pruning -> Blocked by explicit `ConnectionMode` and `vfs_scan_generations.truncated` guard.

---

## 5. CI/CD Certification Gates

- **PR & Master Gate (`.github/workflows/monorepo-ci.yml`):**
  1. Package installation across all 9 packages + root CLI
  2. Architecture & Dependency DAG Gate (`0` cycles)
  3. Root test suite
  4. All 9 package test suites (`0` failures; host-capability-specific kernel tests cleanly isolated)
  5. Ruff lint baseline (`--ignore EXE002` documented for mount permissions)

---

## 6. Test Evidence & Artifact Standards

- Every certification phase (`ISC-P0`..`ISC-P5`) MUST record exact commands, exit codes, pass/skip/fail counts, environment assumptions, and residual risks.
- Skipped tests are permitted ONLY for verified host-kernel capability constraints (e.g., missing writable `cgroup v2` on hosted CI) and MUST run and pass on a capable Linux host.

---

## 7. Failure, Rollback & Recovery Protocols

- Isolated feature branches (`fix/*`, `cert/*`) per workstream; never commit directly to `master`.
- Every PR requires green CI + independent review before merging to `v2/master`.
- Database schema changes require idempotent forward migrations + failure-rollback tests.

---

## 8. Final Release Approval Criteria (Definition of Done)

- All 9 packages have reproducible test evidence and green `v2/master` CI.
- `UniExec` security boundaries certified on Linux (with explicit residual limits closed or documented as release gates).
- `README.md`, `pyproject.toml`, `Makefile`, and CLI telemetry match live reality.
- Explicit Founder human sign-off recorded.

---

## 9. Execution Sequence & Git Branching Strategy

| Phase | Workstream | Branch Pattern | Current Status |
| :--- | :--- | :--- | :--- |
| **ISC-P0** | UniGov CI & Integration Remediation | `fix/unigov-ci-sandbox-portability` | **COMPLETED** (`PR #4`, `8d8daab`, CI `47895050541`) |
| **ISC-P1** | UniExec Security Certification | `cert/isc-p1-uniexec-security` | **READY** |
| **ISC-P2** | UniMemory 2.0 Certification | `cert/isc-p2-unimemory` | PENDING (depends on `ISC-P1`) |
| **ISC-P3** | UniSkill + UniBus + UniWatch Integration | `cert/isc-p3-integration` | PENDING (depends on `ISC-P1`, `ISC-P2`) |
| **ISC-P4** | UniVerify + Triad + Deliberation | `cert/isc-p4-verification-planning` | PENDING (depends on `ISC-P3`) |
| **ISC-P5** | Master System Certification & Release Hygiene | `cert/isc-p5-master-release` | PENDING (depends on `ISC-P4`) |
