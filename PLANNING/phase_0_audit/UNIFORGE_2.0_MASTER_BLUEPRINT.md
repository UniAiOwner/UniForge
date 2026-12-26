# UNIFORGE 2.0 — MASTER PLANNING & ENGINEERING READINESS BLUEPRINT (PHASE 0.5)

| Blueprint Metadata | Observed Value |
| :--- | :--- |
| **Phase** | Phase 0.5 — Master Planning & Engineering Readiness Audit |
| **Repository** | `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge` (`UniAiOwner/UniForge`) |
| **Audited Branch / Commit** | `feature/uniexec-2.0-rewrite` (`6ba8c063de250d51a486cb4dc1485e0098fd5b6c`) |
| **Baseline `master`** | `8c3760cd1b170154898fde704e75efb527ec6a42` (`origin/master`: `99db5842566a06076f5d377a4b157b26bb4ea4d5`) |
| **Mutation Policy** | Zero code/config/branch/Phase-0-report mutation (`UNIFORGE_2.0_MASTER_BLUEPRINT.md` only) |
| **Planning Status** | **Draft Ready for Founder & Independent Challenge Review** (`UNKNOWN` is never `PASS`) |

---

## 1. Master 5-Layer Architecture (WS-02, WS-04)

```text
+=============================================================================+
| L5: EVOLUTION & AUTONOMOUS ENGINEERING                                      |
|   Self-Upgrade Locks | Autonomous Benchmark | Compatibility & Rollback      |
+-----------------------------------------------------------------------------+
| L4: ENGINEERING & OPERATIONAL DELIVERY                                      |
|   TaskEngine | Triad | Deliberation | Monorepo CI | Packaging | Recovery    |
+-----------------------------------------------------------------------------+
| L3: TRUST, SAFETY & GOVERNANCE                                              |
|   Human Approval | UniGov Constitutions | Threat Model | UniVerify | Audit  |
+-----------------------------------------------------------------------------+
| L2: SYSTEM & ARCHITECTURE DESIGN                                            |
|   Control Plane (UniGov/Policy) | Data Plane (UniMemory/UniBus/IOGateway)   |
+-----------------------------------------------------------------------------+
| L1: PRODUCT & CAPABILITY FOUNDATION                                         |
|   Vision | Target Operating Model | Non-Goals | M0-M5 Capability Map        |
+=============================================================================+
```

```mermaid
flowchart TD
    L1["L1: Product & Boundaries"] --> L2["L2: Control & Data Planes"]
    L2 --> L3["L3: Trust, Safety & Auth"]
    L3 --> L4["L4: Delivery, CI & Runtime"]
    L4 --> L5["L5: Autonomous Evolution"]
    L5 -. "Traceability & Evidence" .-> L1
```

### 1.1 Product Constitution & Non-Goals (`L1`, `WS-02`)
- **Mission:** Local-first, policy-governed autonomous engineering workbench that converts Founder vision into verified, auditable software changes under explicit human authority.
- **Target Operating Model:** `Vision/Spec -> UniGov Task DAG -> Capability-Bounded Execution (UniExec V2) -> Formal/Empirical Verification (UniVerify) -> Tamper-Evident Audit + UniMemory Learning -> Human Merge Gate`.
- **Explicit Non-Goals for UniForge 2.0:**
  - Not a zero-oversight autonomous cloud SaaS.
  - Not VM/hypervisor-grade isolation (Linux namespace + cgroup v2 + seccomp container boundary only).
  - Windows untrusted-execution backend is **NOT** in scope for v2.0 initial release (intentionally fails closed `BLOCKED`).
  - No automatic self-modification of constitutional invariants (`Law-000`, `Law ACC-001`, audit chains).

---

## 2. Reconciled Reality Baseline (`WS-01`)

| Evidence Source | Exact Observed Result | Classification |
| :--- | :--- | :---: |
| **Local Target Host (`uniforge test` + `pytest tests/`)** | `436 passed, 0 failed, 0 skipped` (`32` root + `404` across 9 packages; `uniexec` = `153` incl. `17` live Pop!_OS tests) | `PASS` (Target Host) |
| **`packages/unibus` Warning** | `29/29 passed`, emits `PytestUnraisableExceptionWarning` (`_SelectorTransport.__del__` -> `TypeError`) | `WARN` (`DEF-03`) |
| **GitHub Actions CI (`Run 47671792883`, `6ba8c06`)** | `packages/uniexec` only: **`136 passed, 17 skipped`** (`153` collected; `8` adversarial + `6` live sandbox + `1` compat + `2` runtime/cli skipped due to no runner cgroup) + Ruff `PASS` | `PASS` (Unit+Lint) / `SKIP` (Live) |
| **Monorepo CI (Other 8 Packages + Root)** | No GitHub Actions workflow exists | `UNKNOWN` (`DEF-06`) |
| **Fresh Online Clean-Venv (`packages/uniexec`)** | `uv pip install packages/uniexec` -> `install_rc=0`, `import_rc=0` (`ONLINE_UNIEXEC_OK`) | `PASS` (Standalone `uniexec`) |
| **Fresh Offline Clean-Venv (`uniexec`, `uniwatch`, `root`)** | `uv pip install --offline --no-build-isolation` -> `install_rc=1` (missing `hatchling` & sibling/PyPI wheels) | `FAIL` (`DEF-01`) |
| **Dependency Graph (AST)** | `unigov <-> uniskill` cycle (`26` `unigov->uniskill` imports across `6` files / `12` modules; `1` reverse import `packages/uniskill/src/uniskill/cli.py:301`) | `FAIL` (`DEF-02`) |
| **Runtime Diagnostics (`uniforge doctor --json`)** | `15/15` checks passing (`unigov-watcher.service` PID `2301`, `136,772` watches, `7,260` facts, `20,404` symbols); shallow package presence check | `PASS` (Shallow) / `DEF-04` |

---

## 3. Capability Inventory & Maturity Matrix (`WS-03`: `M0`–`M5`)

| Pillar / Engine | Current Maturity | Target (2.0) | Evidence / Gap Blocking Higher Maturity |
| :--- | :---: | :---: | :--- |
| **`unigov`** (Governance & DAG) | **M3** | **M4** | `92/92` tests pass; blocked from M4 by `unigov <-> uniskill` cycle (`DEF-02`) & shallow `doctor` check (`DEF-04`) |
| **`uniskill`** (Skills & Parity) | **M3** | **M4** | `26/26` tests + `212/212` SHA-256 parity; blocked by `cli.py:301` cycle (`DEF-02`) |
| **`unimemory`** (5-Tier Memory) | **M3** | **M4** | `23/23` tests + `7,260` facts/`20,404` symbols; retrieval precision benchmarks `UNKNOWN` |
| **`univerify`** (Z3 & Law-000) | **M3** | **M4** | `40/40` tests pass; live Bubblewrap `verify.code_gate` RPC E2E `UNKNOWN` |
| **`uniexec` v2.0** (Sandbox Runtime) | **M3** | **M4** | `153/153` local live tests pass; blocked from M4/M5 by `SEC-01` (seccomp denylist), `SEC-02` (`io.max`), `SEC-03` (3 callers opt-in) |
| **`unibus`** (UDS IPC & Leases) | **M3** | **M4** | `29/29` tests pass; blocked by `PytestUnraisableExceptionWarning` (`DEF-03`) |
| **`uniwatch`** (Inotify & AST) | **M3** | **M4** | `24/24` tests + PID `2301` daemon running; cross-platform non-Linux parity `UNKNOWN` |
| **`triad`** (Python/Kotlin/Sec) | **M3** | **M4** | `9/9` tests pass; uses `allow_unverified_for_testing=True` (`DEF-05`) |
| **`deliberation`** (Councils/MCTS) | **M3** | **M4** | `8/8` tests pass; uses `allow_unverified_for_testing=True` (`DEF-05`) |
| **Root `src/uniforge/` (14 Engines)** | **M2–M3** | **M4** | `32/32` root tests pass; undeclared deps in `pyproject.toml` (`DEF-01`), no monorepo CI (`DEF-06`) |
| **Autonomous E2E Benchmark** | **M1** | **M4** | Designed in Phase 0.5; isolated repo benchmark dataset & independent evaluator `UNKNOWN` |

---

## 4. Requirements Classification & Traceability Matrix (`WS-06`)

| Req ID | Layer | Requirement Summary | Priority Class | Linked Defect / Control | Verification Evidence / Target | Current Status |
| :--- | :---: | :--- | :---: | :--- | :--- | :---: |
| **REQ-01** | L2 | Strict package dependency DAG (`0` cycles) & explicit manifests | `MANDATORY` | `DEF-01`, `DEF-02` | AST cycle scan (`0` cycles) + 4 install profiles | **FAIL** |
| **REQ-02** | L4 | Zero unraisable/resource warnings in IPC transport teardown | `MANDATORY` | `DEF-03` | `pytest packages/unibus` (`0` warnings) | **WARN** |
| **REQ-03** | L3 | Default-deny capability & fail-closed runtime (`allow_unverified=False`) | `MANDATORY` | `runtime.py:92` | `test_runtime_default_disables_unverified_backend` | **PASS** |
| **REQ-04** | L3 | Host-side sandbox isolation (`--unshare-all`, `--clearenv`, cgroups, seccomp) | `MANDATORY` | `DEF-05` (`SEC-01..03`) | `153/153` local (`17` live); `SEC-01/02/03` dispositioned | **PARTIAL** |
| **REQ-05** | L3 | Tamper-evident SQLite WAL audit + external checkpoint + durable revocation | `MANDATORY` | `audit.py`, `capabilities.py` | `test_step_a_hardening.py`, `test_audit.py` | **PASS** |
| **REQ-06** | L4 | Behavioral staged health verification in `uniforge doctor` | `MANDATORY` | `DEF-04` | Staged check (`DISCOVERED -> FUNCTIONALLY_VERIFIED`) | **FAIL** |
| **REQ-07** | L4 | Full monorepo CI across root + all 9 packages | `MANDATORY` | `DEF-06` | `.github/workflows/uniforge-monorepo.yml` | **UNKNOWN** |
| **REQ-08** | L3 | Scoped workspace I/O with `dir_fd` pinning & adapter arg validation | `OPTIONAL` | `DEF-08` (`SEC-04`), `DEF-09` (`SEC-06`) | `test_step_a_hardening.py` + Phase 3 concurrency tests | **PARTIAL** |
| **REQ-09** | L4 | Windows OS isolation backend | `DEFERRED` | `DEF-10` (`SEC-05`) | Windows fail-closed `BLOCKED` verified (`win32`) | **DEFERRED** |
| **REQ-10** | L5 | Autonomous engineering benchmark on isolated synthetic repo | `MANDATORY` (v2.0 Gate) | Phase 6 | End-to-end 10-step benchmark without human code edits | **UNKNOWN** |

---

## 5. Canonical Defect & Security Disposition Register (`WS-05`, `WS-10`)

Single permanent IDs (`DEF-01`..`DEF-10`), with security tags tracked as a classification column:

| Canonical ID | Security Tag | Severity | Phase Target | Disposition / Owner | Exact Verification & Rollback |
| :--- | :---: | :---: | :---: | :--- | :--- |
| **DEF-01** | Supply-Chain | **P0** | Phase 1 | **BLOCKING** — Fix manifests + 4 install profiles | Fresh online + offline wheelhouse venv tests pass; revert `pyproject.toml` on break |
| **DEF-02** | Architecture | **P1** | Phase 1 | **BLOCKING** — Break `uniskill/cli.py:301` cycle | AST cross-package graph = `0` cycles; revert single import move on break |
| **DEF-03** | Reliability | **P1** | Phase 1 | **BLOCKING** — Close `unibus` asyncio transports | `pytest packages/unibus` `29/29` with `0` warnings |
| **DEF-04** | Observability | **P1** | Phase 2 | **BLOCKING** — Staged `doctor.py` health checks | `uniforge doctor --json` catches simulated broken package |
| **DEF-05** | `SEC-01/02/03` | **P1** | Phase 3 | **CONDITIONAL (Merge requires risk acceptance)** — Seccomp denylist, missing `io.max`, 3 callers passing `allow_unverified_for_testing=True` | Explicit Founder risk acceptance for dev-mode flag OR graduate `LinuxBubblewrapBackend` after seccomp allowlist review |
| **DEF-06** | Assurance | **P2** | Phase 2 | **BLOCKING (Pre-Merge)** — Monorepo CI missing | GitHub Actions passes root + all 9 unit suites |
| **DEF-07** | Release | **P2** | Phase 4 | **BLOCKING (Merge)** — Local `master` behind `origin/master` | Sync `master` (`99db584`) before controlled PR merge; `backup/linux-pre-merge` (`948bccd`) rollback |
| **DEF-08** | `SEC-04` | **P2** | Phase 3 | **ACCEPTED-WITH-RESTRICTION** — `adapters.py` arg bounds | Add strict min/max validators + negative boundary tests |
| **DEF-09** | `SEC-06` | **P2** | Phase 3 | **ACCEPTED-WITH-RESTRICTION** — `WorkspaceIOGateway` `dir_fd` | Pin `O_DIRECTORY | O_NOFOLLOW` fds in `io_gateway.py` |
| **DEF-10** | `SEC-05` | **P2** | Deferred | **DEFERRED** — Windows backend absent (fails closed) | Keep `BLOCKED` on `win32`; document Linux-only v2.0 |

---

## 6. Feasibility, Data Lifecycle & Operations Model (`WS-07`, `WS-09`)

- **Feasibility (`WS-07`):** Verified feasible on existing Pop!_OS laptop (Python 3.12 + 3.14, Bubblewrap 0.11.0, `libseccomp.so.2`, delegated user systemd cgroup v2 slice). Zero cloud/GPU spend required for Phases 1–4.
- **Installation Profiles Required (`DEF-01`):** (1) Development editable workspace, (2) Minimal standalone package (`uniexec` = `0` external deps, already passes online), (3) Complete UniForge distribution, (4) Offline deployment wheelhouse (`hatchling` + wheels).
- **Data Governance (`WS-09`):**
  - `brain_memory.db` (7,260 facts, 20,404 symbols), `state.db` (SQLite WAL), `audit.db` (`0o600`, HMAC hash-chain), `revocations.db`, `signing.key` (`0o600`).
  - Backup/Recovery target: atomic SQLite `.backup` + external `audit_head.json` checkpoint verification before migrations.

---

## 7. Corrected 7-Phase Implementation Roadmap (`WS-08`, `WS-10`)

```text
  [Phase 0.5: Blueprint] -> [Phase 1: Foundation (DEF-01,02,03)]
                                    |
                                    v
  [Phase 2: Verification Infra (DEF-04 Doctor, DEF-06 Monorepo CI)]
                                    |
                                    v
  [Phase 3: Security & Governance (SEC-01..06 Review & Hardening)]
                                    |
                                    v
  [Phase 4: Controlled Branch Merge (DEF-07 -> master, Rollback Ready)]
                                    |
                                    v
  [Phase 5: Runtime Maturity] -> [Phase 6: Autonomous Benchmark]
```

---

## 8. 11-Gate Planning Readiness Self-Check (`UNKNOWN` != `PASS`)

| # | Gate | Status | Evidence / Remaining Gap |
| :-: | :--- | :---: | :--- |
| 1 | **Product** | `PASS` | Mission, target operating model & non-goals defined in Section 1.1 |
| 2 | **Architecture** | `PASS` | L1–L5 planes, package DAG & M0–M5 maturity mapped in Sections 1 & 3 |
| 3 | **Security** | `PASS` (for audit) | `SEC-01..06` mapped to `DEF-05/08/09/10`; system-wide threat model scoped for Phase 3 |
| 4 | **Governance** | `PASS` | Human approval gate enforced in `PolicyBroker` + `UNIFORGE_2.0_MASTER_BLUEPRINT.md` |
| 5 | **Dependencies** | `PASS` (audited) | Cycle (`DEF-02`), undeclared deps (`DEF-01`), online (`PASS`) vs offline (`FAIL`) separated |
| 6 | **Traceability** | `PASS` | `REQ-01..REQ-10` linked to `DEF`s, tests & statuses in Section 4 |
| 7 | **Verification** | `PASS` | `436/436` local vs CI `136 pass / 17 skip` classified honestly |
| 8 | **Operations** | `PASS` | `uniforge doctor`, SQLite WAL files, recovery & shallow check (`DEF-04`) captured |
| 9 | **Feasibility** | `PASS` | Pop!_OS runtime, cgroup v2, Bubblewrap, and 4 install profiles validated |
| 10 | **Delivery** | `PASS` | Phase 1–6 sequence, exit gates & rollback anchors (`948bccd`) defined |
| 11 | **Independence** | `PENDING` | Awaits Founder Shoeb Ahmad + independent (ChatGPT) challenge review of this Blueprint |

**STOPPED AT PHASE 0.5 GATE — Zero code modified. Awaiting Founder review & approval before starting Phase 1 (`DEF-01`, `DEF-02`, `DEF-03`).**
