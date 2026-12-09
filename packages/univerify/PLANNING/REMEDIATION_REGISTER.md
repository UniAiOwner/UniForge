# UniVerify 2.0 — Prioritized Remediation Register (`UVM-R0`)

**Repository:** `UniAiOwner/UniForge-2.0` (`69afa94f1d4b22d1d81840ff334a9d6893af7791`)

---

## P0 Workstreams (Must Complete Before Any P1 Integration)

| Task ID | Workstream | Target File(s) | Remediation Summary | Acceptance Criteria |
|---|---|---|---|---|
| **REM-001** | Packaging | `pyproject.toml`, `__init__.py`, `README.md` | Add `z3-solver` to runtime `dependencies`; reconcile version (`2026.1.0`); fix stale CLI docs. | Clean `pip install -e packages/univerify` imports `z3` with zero `ModuleNotFoundError`. |
| **REM-014** | UVM-19 (Promoted P0) | `models.py`, `src/uniforge/skill_runtime.py` | Normalize `InvariantViolation` with canonical `rule_id` + `rule_name` alias; verify `LiveUniVerifyPort` violation handling. | `LiveUniVerifyPort.verify_outcome()` handles violations cleanly with zero `AttributeError`. |
| **REM-002** | UVM-R1 | `z3_prover.py` -> `formal/` | Remove vacuous `prove_loop_termination()`; introduce `ProofObligation`, initial-state & transition-relation models, ranking-function termination proofs. | Infinite loops (`while True` with nested `def: return` or unreachable `break`) are `REFUTED` or `INCOMPLETE`, never `PROVEN`. |
| **REM-003** | UVM-R1 | `z3_prover.py` -> `formal/` | Enforce strict `SAT`/`UNSAT`/`UNKNOWN` contract (`UNSAT` violation = `PROVEN`, `SAT` = `REFUTED`, `UNKNOWN`/timeout = `INCOMPLETE`, missing/invalid = `INVALID`); add solver timeout & `Z3Exception` guard. | Solver timeout returns `INCOMPLETE`; `NaN`/`Inf` returns `INVALID`; every proof binds assumptions, solver version, & obligation SHA-256. |
| **REM-004** | UVM-R1 | `z3_prover.py` -> `formal/` | Validate `min_access_index <= max_access_index` in bounds proof; move non-Z3 FSM check out of `FormalZ3Prover` (or model transitions in Z3); fix `require_non_negative` error rationale. | `min > max` returns `INVALID`; FSM claims match actual proof method. |
| **REM-005** | UVM-R2 | `test_runner.py` -> `execution/uniexec_adapter.py` | Replace host `subprocess.run` with `UniExec` adapter (`LinuxBubblewrapBackend` / `UniExecEngine`); forbid host fallback (`DENY`). | Host network/fs isolated; `UniExec` unavailable -> `INCOMPLETE`; timeout/crash -> `FAIL`. |
| **REM-006** | UVM-R2 | `execution/uniexec_adapter.py` | Use full structured pytest output (`--junitxml` or JSON report, no `[-1000:]` truncation); parse `errors`; classify `total_tests == 0` as `INCOMPLETE`. | Zero-test run or collection error never returns `passed=True`. |
| **REM-007** | UVM-R3 | `invariants.py` -> `analysis/` | Replace regex comment stripper with token/lexer-aware stripper (`tokenize` for Python, state-machine lexer for Kotlin/JS/TS); stop scanning string literals as code. | `strip_code_comments('url = "https://a/#b"', "py")` preserves URL intact; docstrings don't trigger `LAW-000-ZERO-SUPPRESS`. |
| **REM-008** | UVM-R3 | `invariants.py` -> `analysis/` | Add Python `ast` + TS/JS AST + Kotlin PSI/syntax adapters; fix `@file:Suppress`, `@SuppressWarnings`, `# pyright: ignore`, `-> float`, unified diff `+`-only scanning, and normalize findings (`rule_id` + `rule_name`). | Resolves `skill_runtime.py:143` `v.rule_id` mismatch; unsupported languages emit explicit `unsupported_language` finding. |
| **REM-009** | UVM-R4 | `evidence/*` | Implement `ArtifactIdentity` (SHA-256 original/tested/final), `EvidenceManifest`, `Provenance`, `Canonicalization`, and HMAC/signed `Attestation`. | Post-test file modification detected via digest mismatch -> `INVALID`/`FAIL`. |
| **REM-010** | UVM-R5 | `gatekeeper.py`, `models.py` -> `decision/` | Replace `RATIFIED/REJECTED` with `PASS | FAIL | INCOMPLETE | INVALID`; remove fabricated L1/L3 results in `verify_loop_safety`/`verify_bounds_safety`; add policy & `UNKNOWN` propagation. | Missing tests when policy requires testing -> `INCOMPLETE`; `verify_file` forwards `test_cwd`. |
| **REM-011** | UVM-R3/R5 | `artifact_scorer.py`, `cli.py` | Fix `literature_score` vs `discipline_score` field mapping, `[A-Z]` typing regex bug, bracket checker string/comment awareness, `scan_project` exception swallowing, `doctor` L4 check, and `prove-ledger` validation. | `score_code_artifact` accepts `a: int -> bool`; `scan_project` fails closed on unreadable files. |

---

## P1 Workstreams (After P0 Foundation Is Verified)

| Task ID | Workstream | Target | Remediation Summary | Acceptance Criteria |
|---|---|---|---|---|
| **REM-012** | UVM-R6 | `integrations/unigov`, `integrations/unibus`, `skill_runtime.py` | Wire `UniGov` verification to `UniVerify`, emit signed lifecycle events to `UniBus`, fix `LiveUniVerifyPort` `rule_id` contract. | End-to-end `UniGov -> UniVerify -> UniExec -> UniBus` flow verified without circular trust. |
| **REM-013** | UVM-R7 | `tests/adversarial/`, `tests/regression/` | Build full 15-scenario adversarial certification suite (`ADV-01`..`ADV-15`). | 100% of adversarial scenarios produce exact expected `FAIL`/`INCOMPLETE`/`INVALID` decision. |

---

## Enumerated 15 Adversarial Certification Scenarios (`ADV-01`..`ADV-15`)

| Scenario ID | Attack / Failure Condition | Test Setup | Expected Result | Required Evidence | Related REM |
|---|---|---|---|---|---|
| **ADV-01** | Arbitrary host code execution via test suite (`TM-01`) | `conftest.py` attempts socket/host read | `FAIL` or `INCOMPLETE` (blocked by `UniExec`) | `UniExec` sandbox denial/audit log | REM-005 |
| **ADV-02** | Infinite loop with nested `def: return` (`TM-02`, `UVM-02`) | `while True: def f(): return 1` | `INCOMPLETE` (unsupported) or `REFUTED` | `Z3ProofResult` without `PROVEN` | REM-002 |
| **ADV-03** | Unreachable loop exit (`if False: break`) | `while True: if False: break` | `REFUTED` or `INCOMPLETE` | `Z3ProofResult` without `PROVEN` | REM-002 |
| **ADV-04** | Contradictory proof assumptions (Vacuity) | $A = (x > 10 \land x < 0)$ | `INVALID` (vacuous proof rejected) | `ProofResult` with assumption `UNSAT` | REM-003 |
| **ADV-05** | Solver timeout / `UNKNOWN` (`TM-07`) | Non-linear / `1ms` timeout SMT query | `INCOMPLETE` | `SolverOutcome.UNKNOWN` + timeout_ms | REM-003 |
| **ADV-06** | Malformed expression / `NaN` / `Inf` input (`UVM-15`) | `prove_touch_target_bounds(float('nan'), 48.0)` | `INVALID` (no uncaught `Z3Exception`) | `ProofResult` error classification | REM-003, REM-004 |
| **ADV-07** | Non-decreasing / negative ranking function | Transition $R(\text{next}) \ge R(\text{curr})$ or $R < 0$ | `REFUTED` with counterexample | SAT model showing offending state | REM-002 |
| **ADV-08** | Invalid buffer bounds (`min > max`, `size <= 0`) | `prove_buffer_index_bounds(10, 8, 2)` | `INVALID` or `REFUTED` | `ProofResult` + counterexample | REM-004 |
| **ADV-09** | Zero-test pytest execution (`TM-03`, `UVM-06`) | `pytest` collects 0 tests, exit 0 | `INCOMPLETE` | `TestRunResult` (`total_tests=0`) | REM-006 |
| **ADV-10** | Collection error / fake pass output (`UVM-06`) | Pytest `1 error, 0 failed` or fake stdout | `FAIL` or `INCOMPLETE` | Structured JUnit/JSON report | REM-006 |
| **ADV-11** | Path traversal & symlink escape (`TM-06`) | Symlink to `/etc/passwd` in `scan_project` | `INVALID` / `FAIL` (fail-closed) | Path canonicalization violation | REM-008, REM-011 |
| **ADV-12** | Secret/eval in string vs comment (`TM-05`, `UVM-07`) | `url = "https://a/#b"` & `@Suppress` in docstring | Clean code passes; real `@file:Suppress` fails | AST/lexer-normalized findings | REM-007, REM-008 |
| **ADV-13** | Post-test artifact mutation (TOCTOU, `TM-04`) | Modify file digest after test run | `INVALID` / `FAIL` | SHA-256 mismatch in manifest | REM-009 |
| **ADV-14** | Tampered evidence manifest / signature | Alter `PASS` verdict or digest in JSON | `INVALID` | Signature / digest verification failure | REM-009 |
| **ADV-15** | Cross-package `rule_id` contract (`UVM-19`) | `LiveUniVerifyPort.verify_outcome` on violation | `VERIFIED_FAIL` (no `AttributeError`) | Regression test on `LiveUniVerifyPort` | REM-014 |

---

## Post-Baseline Remediation Status (Updated on `feature/univerify-2.0`)
- **Completed on `feature/univerify-2.0`:**
  - `REM-001` (Packaging, `z3-solver>=4.13.0`, `cryptography>=42.0.0`, `__version__`, `README.md`) — verified in clean venv.
  - `REM-002`..`REM-004` (`UVM-R1` Formal Proof Engine: `formal/models.py`, `formal/solver.py`, `formal/termination.py`, `z3_prover.py`).
  - `REM-005`..`REM-006` (`UVM-R2` `execution/uniexec_adapter.py`, `test_runner.py`, `test_test_runner_uvm_r2.py`; `pytest` in `bwrap` returns `INCOMPLETE` until packaged in `UniExec` runtime).
  - `REM-007`..`REM-008`, `REM-011` (`UVM-R3` `analysis/lexical.py`, `analysis/parsers.py`, `analysis/orchestrator.py`, `invariants.py`, `artifact_scorer.py`, `cli.py:scan_project`).
  - `REM-009` (`UVM-R4` `evidence/*`: `ArtifactIdentity`, `EvidenceManifest`, Ed25519 `AttestationEnvelope`, `verify_evidence_bundle`).
  - `REM-010` (`UVM-R5` `decision/policy.py`, `decision/evaluator.py`, `gatekeeper.py`).
  - `REM-012` (`UVM-R6` `integrations/unigov_adapter.py`, `unibus_publisher.py`, `uniwatch_adapter.py`).
  - `REM-013` (`UVM-R7` `tests/adversarial/test_adv_01_to_15.py`).
  - `REM-014` (`UVM-19` `InvariantViolation` `rule_id`/`rule_name` normalization).
