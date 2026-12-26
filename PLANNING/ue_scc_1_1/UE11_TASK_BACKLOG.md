# UE11 Engineering Task Backlog (`UE11-T01` – `UE11-T18`)

Every task specifies: ID, Title, Objective, Diagnosis, Exact Files, Owner, Dependencies, Implementation Requirements, Security Invariants, Acceptance Criteria, Tests, Reviewer, and Rollback.

---

### `UE11-T01` — Baseline & Provenance Lock
- **Objective:** Capture exact `master` SHA, PR #6 state, and test counts before implementation.
- **Files:** `PLANNING/ue_scc_1_1/UE11_BASELINE_AND_FORENSIC_REPORT.md` | **Owner:** Forensic Auditor | **Deps:** None.
- **Acceptance:** Exact SHA and portable/privileged counts reconciled.

### `UE11-T02` — ADR-01: RPC Containment & Session Lock Architecture Decision
- **Objective:** Ratify Option B (bounded global worker semaphore + lock-free handler execution + `CLOSING` state) vs subprocess worker pool.
- **Files:** `PLANNING/ue_scc_1_1/UE11_ARCHITECTURE_DESIGN.md` | **Owner:** Principal Security Architect | **Deps:** `UE11-T01`.
- **Acceptance:** Human/Architect sign-off recorded; trade-offs documented.

### `UE11-T03` — ADR-02: Cgroup `io.max` Support Contract Decision
- **Objective:** Ratify Option B (document `io.max` as unsupported in `LinuxSandboxConfig`, fix `README.md` allowlist/test count drift) vs Option A (end-to-end `io.max` wiring).
- **Files:** `PLANNING/ue_scc_1_1/UE11_ARCHITECTURE_DESIGN.md` | **Owner:** Principal Security Architect | **Deps:** `UE11-T01`.
- **Acceptance:** Human/Architect sign-off recorded.

### `UE11-T04` — Session `CLOSING` / `FAILED` Lifecycle & Lock-Free Dispatch (`UE11-002`, `UE11-001`)
- **Objective:** Add `CLOSING` (and `FAILED` if needed) to `ExecutionSessionState`; release `self._lock` before calling `self._broker.dispatch(...)`; deny all `dispatch()` once `CLOSING` starts.
- **Files:** `packages/uniexec/src/uniexec/session.py` | **Owner:** Session & Capability Engineer | **Deps:** `UE11-T02` | **Reviewer:** Security Architect.
- **Acceptance:** `dispatch()` denied immediately upon `CLOSING`; `close()` retry is idempotent; `CLOSED` unreachable on failed revocation.
- **Tests:** `UE11-T10` (`test_ue11_rpc_and_session.py` [PROPOSED]) | **Rollback:** `git revert` single-file change.

### `UE11-T05` — Bounded Host RPC Worker Containment (`UE11-001`)
- **Objective:** Bound concurrent host-action workers via `BoundedSemaphore` in `HostRPCTransport`; prevent unbounded thread growth on repeated timeouts; ensure `engine.py`/`linux.py` teardown never hangs on blocked handlers.
- **Files:** `packages/uniexec/src/uniexec/rpc.py`, `engine.py`, `platforms/linux.py` | **Owner:** RPC Security Engineer | **Deps:** `UE11-T02`, `UE11-T04` | **Reviewer:** Session Engineer.
- **Acceptance:** Host worker count bounded by `BoundedSemaphore`; repeated timeouts do not leak threads; `session.close()` completes in `<1s` even with blocked handlers.
- **Tests:** `UE11-T10` | **Rollback:** Feature-branch revert.

### `UE11-T06` — Atomic Signing-Key Publication & Validation (`UE11-003`)
- **Objective:** Lock key initialization with `fcntl.flock`, write to `0o600` temp file (`O_EXCL | O_NOFOLLOW`), `fsync`, `os.replace`, and validate existing key permissions/length/non-symlink.
- **Files:** `packages/uniexec/src/uniexec/runtime.py` | **Owner:** Runtime Reliability Engineer | **Deps:** `UE11-T01` | **Reviewer:** Security Architect.
- **Acceptance:** Concurrent initializers converge on identical 32-byte key; symlinks/truncated/wrong-perm keys fail closed.
- **Tests:** `UE11-T11` (`test_ue11_key_and_workspace.py` [PROPOSED]).

### `UE11-T07` — Cross-Process Quota Lock & Special-File Rejection (`UE11-004`, `UE11-006`)
- **Objective:** Guard `write_text`/`delete_file` quota with `fcntl.flock` on a lockfile; enforce `O_NONBLOCK` + `stat.S_ISREG()` in `read_text()` to reject FIFOs/sockets/devices.
- **Files:** `packages/uniexec/src/uniexec/io_gateway.py` | **Owner:** Workspace I/O Engineer | **Deps:** `UE11-T01` | **Reviewer:** Security Architect.
- **Acceptance:** Aggregate bytes strictly `<= max_total_bytes` across gateways/processes; FIFOs/sockets/devices rejected non-blockingly via `O_NONBLOCK` + `S_ISREG()`.
- **Tests:** `UE11-T11`.

### `UE11-T08` — Normalized Recursive Audit Redaction & Runtime Checkpoints (`UE11-005`, `UE11-007`)
- **Objective:** Normalize key separators/casing (`privateKey` == `private_key`) and redact recursively in `dict`/`list`; wire optional external `audit.checkpoint` save/verify into `build_default_compat_engine()`.
- **Files:** `packages/uniexec/src/uniexec/audit.py`, `packages/uniexec/src/uniexec/runtime.py` | **Owner:** Audit Integrity Engineer | **Deps:** `UE11-T06` | **Reviewer:** Runtime Engineer.
- **Acceptance:** `privateKey`/`PrivateKey`/`private-key`/nested values redacted; missing/corrupt checkpoint raises `AuditIntegrityError`.
- **Tests:** `UE11-T12` (`test_ue11_audit_and_io.py` [PROPOSED]).

### `UE11-T09` — Documentation & Compatibility Contract Alignment (`UE11-008`, `UE11-009`)
- **Objective:** Update `packages/uniexec/README.md` (`169/18` portable, `187` privileged, `SCMP_ACT_ERRNO(EPERM)` allowlist, explicit `io.max` unsupported status) and align `UE-SCC 1.0` manifest/report provenance.
- **Files:** `packages/uniexec/README.md`, `packages/uniexec/ARCHITECTURE.md` | **Owner:** Linux Sandbox & Resource Engineer | **Deps:** `UE11-T03` | **Reviewer:** Campaign Director.
- **Acceptance:** `README.md` accurately states `169/18` portable / `187` privileged counts, `SCMP_ACT_ERRNO(EPERM)` allowlist, and explicit `io.max` contract.
- **Tests:** `UE11-T12` (`test_ue11_audit_and_io.py` [PROPOSED]).

### `UE11-T10`..`UE11-T12` — Unit & Regression Suites (`PROPOSED`)
- **Owner:** Adversarial Test Engineer | **Deps:** `T04`+`T05` -> `T10`; `T06`+`T07` -> `T11`; `T08`+`T09` -> `T12`.

### `UE11-T13` — Adversarial Security Suite (`tests/integration/test_ue11_adversarial.py` [PROPOSED])
- **Owner:** Adversarial Test Engineer | **Deps:** `UE11-T10`, `UE11-T11`, `UE11-T12`.

### `UE11-T14` — Cross-Module Integration Verification
- **Objective:** Verify `UniGov`, `UniBus`, `UniMemory`, `UniSkill`, `UniWatch`, `UniVerify`, `Triad` integration with hardened `UniExec`.
- **Owner:** Integration Engineer | **Deps:** `UE11-T10`, `UE11-T11`, `UE11-T12`.

### `UE11-T15` — Independent Security Code Review
- **Owner:** Independent Reviewer (non-author) | **Deps:** `UE11-T13`, `UE11-T14`.

### `UE11-T16` — Independent `UniVerify` Re-Certification & Evidence Package
- **Owner:** Independent `UniVerify` Agent | **Deps:** `UE11-T15`.

### `UE11-T17` — Release Governance & Branch Protection Checklist
- **Owner:** Campaign Director | **Deps:** `UE11-T16`.

### `UE11-T18` — Final Human Approval & Merge Gate
- **Owner:** Final Human Approver (Founder Shoeb Ahmad) | **Deps:** `UE11-T17`.
