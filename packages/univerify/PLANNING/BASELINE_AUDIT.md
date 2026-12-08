# UniVerify — Baseline Forensic Audit (`UVM-R0`)

**Repository:** `UniAiOwner/UniForge-2.0`  
**Inspected Commit SHA:** `69afa94f1d4b22d1d81840ff334a9d6893af7791` (`master`)  
**Audit Date:** 2026-12-08  
**Package:** `packages/univerify/`

---

## 1. Complete File Inventory (15 Source/Test/Doc Files + 6 Egg-Info Files)

| Path (relative to `packages/univerify/`) | Lines | Role |
|---|---:|---|
| `pyproject.toml` | 25 | Package metadata & dependencies |
| `README.md` | 38 | Usage documentation & CLI examples |
| `src/univerify/__init__.py` | 39 | Public exports & `__version__` (`"0.1.0"`) |
| `src/univerify/models.py` | 102 | Pydantic v2 models (`GateResult`, `Z3ProofResult`, etc.) |
| `src/univerify/invariants.py` | 183 | Level 1 regex/line-based invariant & security guard |
| `src/univerify/z3_prover.py` | 345 | Level 2 Z3 SMT prover |
| `src/univerify/artifact_scorer.py` | 187 | Level 3 deterministic heuristic artifact scorer |
| `src/univerify/test_runner.py` | 107 | Level 4 host `subprocess.run` test runner |
| `src/univerify/gatekeeper.py` | 175 | 4-level orchestration facade |
| `src/univerify/cli.py` | 294 | Typer CLI (`univerify`) with 11 commands |
| `tests/test_artifact_scorer.py` | 73 | Unit tests for `DeterministicArtifactScorer` |
| `tests/test_cli.py` | 39 | Unit tests for 5 of 11 CLI commands |
| `tests/test_gatekeeper.py` | 108 | Unit tests for `Gatekeeper` |
| `tests/test_invariants.py` | 132 | Unit tests for `InvariantGuard` |
| `tests/test_z3_prover.py` | 138 | Unit tests for `FormalZ3Prover` |
| `src/univerify.egg-info/*` (6 files) | 77 | Generated package metadata |

---

## 2. Confirmed Audit Findings (`UVM-01` through `UVM-10`)

| ID | File & Lines | Confirmed Defect | Verification Status |
|---|---|---|---|
| **UVM-01** | `z3_prover.py:23-72` (esp. L54-64) | `prove_loop_termination()` creates unconstrained `i = z3.Int('iteration')`, adds `solver.add(i >= limit)`, and returns `PROVEN` when `solver.check() == z3.sat`. `decrement_step` is unused; `break_condition_guaranteed` is a Python `bool` short-circuit; invalid `<= 0` inputs return `proof_status="UNSAT"`, inverting convention. | **VERIFIED** (reproduced) |
| **UVM-02** | `gatekeeper.py:64-83` (esp. L70-80) | `verify_code()` triggers on comments containing `while`/`for`/`retry`, runs `ast.walk(node)` on `while True:` (so a `return` inside a nested `def inner(): return 1` or unreachable `if False: break` passes), defaults `break_guaranteed=True` for non-Python or `SyntaxError` files, and hardcodes `max_iterations=100`. | **VERIFIED** (reproduced) |
| **UVM-03** | `test_runner.py:32` | `TestRunner.run_command()` executes `subprocess.run(cmd, ...)` directly on the host without `UniExec` sandboxing, network restrictions, cgroups, or workspace confinement. | **VERIFIED** |
| **UVM-04** | `cli.py:192-234` | `scan_project()` only executes Level 1 (`guard.check_code()`); skips Z3, ArtifactScorer, and TestRunner, and silently swallows file read/scan exceptions (`except Exception: pass` at L225-226). | **VERIFIED** |
| **UVM-05** | `artifact_scorer.py:69-121` | `score_code_artifact()` scores surface heuristics (`has_functions`, `has_typing`, `has_docs`, `has_asserts_or_returns`, `has_error_handling`, `has_todo_stub`, `has_pass_only`); a meaningless stub scores `0.93` (`is_sound=True`). | **VERIFIED** (reproduced) |
| **UVM-06** | `test_runner.py:48-59, 96-105` | `output_summary` keeps only `combined[-1000:]`; `run_pytest()` parses counts via regex `r'(\d+)\s+passed'` / `r'(\d+)\s+failed'` on that truncated summary, ignores pytest collection/fixture `errors`, and returns `passed=True` when `exit_code == 0` and `total_tests == 0`. | **VERIFIED** (reproduced) |
| **UVM-07** | `invariants.py:13-65, 109-177` | Regex-only detection and naive `strip_code_comments()` corrupts string literals containing `//` or `#`, flags `@Suppress` inside docstrings and `eval(`/`rm -rf` inside string literals, misses Kotlin `@file:Suppress` / Java `@SuppressWarnings` / Python `-> float`, and scans unified diff `-` lines identically to `+` lines. | **VERIFIED** (reproduced) |
| **UVM-08** | `cli.py:236-287` | `doctor()` runs 3 synthetic micro-checks (bounds `100, 0, 99`, `fun compute(): Int = 42`, small `add` sample) and declares `"100% healthy"` without checking `TestRunner` / `pytest` or real gate workflows. | **VERIFIED** |
| **UVM-09** | `models.py:55-64` | `GateResult` has no artifact SHA-256, commit SHA, policy/verifier/solver versions, timestamp, or cryptographic signature/attestation fields. | **VERIFIED** |
| **UVM-10** | `artifact_scorer.py:113-120` | `score_code_artifact()` assigns `discipline_score` into `ArtifactScoreResult.literature_score`. | **VERIFIED** |

---

## 3. Additional Defects Discovered During `UVM-R0`

| ID | File & Lines | Defect | Severity |
|---|---|---|---|
| **UVM-11** | `pyproject.toml:15-19`, `__init__.py:19`, `z3_prover.py:12` | `z3-solver` is imported unconditionally at package import time but omitted from `pyproject.toml` `dependencies`. | **HIGH (P0)** |
| **UVM-12** | `pyproject.toml:7` vs `__init__.py:39` | Version mismatch: `pyproject.toml` declares `"2026.1.0"`, `__init__.py` hardcodes `"0.1.0"`. | **LOW (P2)** |
| **UVM-13** | `README.md:28,31` vs `cli.py:145-189` | `README.md` CLI examples for `prove-paise` and `prove-khata` (actual command is `prove-ledger`) do not match actual CLI signatures. | **LOW (P2)** |
| **UVM-14** | `z3_prover.py:122-166` | `prove_state_machine_transition()` performs a plain Python `in`/`dict.get` lookup without invoking Z3, despite claiming formal Z3 verification. | **MEDIUM (P1)** |
| **UVM-15** | `z3_prover.py:75-119, 227-228, 315-345` | `prove_buffer_index_bounds()` discards `solver.model()` and omits `min_access_index > max_access_index` validation; `prove_touch_target_bounds()` raises unhandled `Z3Exception` on `NaN`/`Inf`; `prove_ledger_net_balance()` emits a false inequality rationale when `require_non_negative=True` fails. | **MEDIUM (P1)** |
| **UVM-16** | `artifact_scorer.py:48-70, 99, 132-137` | Non-Python bracket checker counts brackets inside strings/comments; `has_typing` regex requires `[A-Z]` and rejects Python `int`/`str`/`bool`/`None`; `has_pass_only` misses `async def`, `-> T`, multiline signatures, and `...` stubs. | **MEDIUM (P1)** |
| **UVM-17** | `gatekeeper.py:122-175` | `verify_file()` drops `test_cwd`; `verify_loop_safety()` and `verify_bounds_safety()` fabricate `InvariantCheckResult(passed=True)` and `ArtifactScoreResult(total_score=1.0, is_sound=True)`. | **HIGH (P0)** |
| **UVM-18** | `cli.py:176-189` | `prove-ledger` crashes with unhandled `ValueError` on non-integer input and returns `PROVEN` on empty strings. | **LOW (P2)** |
| **UVM-19** | `src/uniforge/skill_runtime.py:143` vs `models.py:12` | **Live cross-package contract mismatch:** `LiveUniVerifyPort.verify_outcome()` reads `v.rule_id` on `InvariantViolation`, but `models.py` only defines `rule_name` (would raise `AttributeError` on violation). | **HIGH (P0)** |
| **UVM-20** | `packages/unigov/src/unigov/executor.py:866-940` | `UniGov` task verification bypasses `UniVerify` completely and invokes `LinuxBubblewrapBackend` directly. | **MEDIUM (P1)** |
