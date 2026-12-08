# UniVerify — Empirical Test Baseline (`UVM-R0`)

**Repository:** `UniAiOwner/UniForge-2.0` (`69afa94f1d4b22d1d81840ff334a9d6893af7791`)  
**Execution Date:** 2026-12-08  
**Environment:** Linux, Python `3.14.10`, `pytest-9.2.0` (`/home/uniai/.local/venv314/bin/python`)

---

## 1. Baseline Pytest Execution

**Command:**
```bash
pytest packages/univerify/tests -v --tb=short
```

**Result:** **40 passed in 0.46s** (0 failed, 0 skipped).

| Test Module | Collected & Passed | Scope Covered |
|---|---:|---|
| `tests/test_artifact_scorer.py` | 5 | Empty artifact, Python syntax error, unbalanced brackets, structured code soundness, proposal soundness |
| `tests/test_cli.py` | 5 | `version`, `doctor`, `prove-loop`, `prove-bounds` (valid & invalid) |
| `tests/test_gatekeeper.py` | 8 | `@Suppress`, sound code, loop safety, bounds safety, overflow, unbounded/bounded `while True`, Python Law-000 + ACC-001 |
| `tests/test_invariants.py` | 9 | `@Suppress`, fake pass, TODO throw, Google API key, `eval`/`exec`, clean code, KDoc no-false-positive, `LAW-TEST-001` |
| `tests/test_z3_prover.py` | 13 | Loop termination, buffer bounds, FSM transitions, paise overflow, touch bounds, double-entry balance, net balance |

---

## 2. Empirical Defect Reproductions Executed During `UVM-R0`

All reproductions were run read-only via `python3 -c` against commit `69afa94f1d4b22d1d81840ff334a9d6893af7791`:

1. **`UVM-01` (`FormalZ3Prover.prove_loop_termination`)**:
   - `prove_loop_termination(max_iterations=10**9, break_condition_guaranteed=True)` returned `proof_status='PROVEN'`, `is_satisfied=True` without analyzing any loop body or step transition.
2. **`UVM-02` (`Gatekeeper.verify_code`)**:
   - `while True:` containing `def inner() -> int: return 1` returned `overall_verdict='RATIFIED'`, `is_passed=True`, `proof_status='PROVEN'`, `blockers=[]`.
3. **`UVM-05` / `UVM-10` (`DeterministicArtifactScorer.score_code_artifact`)**:
   - A meaningless stub with docstring + `x: int -> int` + `assert x == x` + `try/except` scored `total_score=0.93`, `is_sound=True`, with `discipline_score=0.2` stored in `literature_score`.
4. **`UVM-07` (`InvariantGuard.check_code` & `strip_code_comments`)**:
   - `msg = "do not use eval(x) or rm -rf / here"` triggered `UNSAFE-DYNAMIC-EXEC` inside a string literal.
   - `doc = """\n@Suppress("all")\n"""` triggered `LAW-000-ZERO-SUPPRESS` inside a docstring.
   - `strip_code_comments('url = "https://example.com/#section"\n', ext='py')` truncated the URL to `'url = "https://example.com/\n'`.
5. **`UVM-06` (`TestRunner.run_pytest`)**:
   - `TestRunner.run_pytest('--version')` exited with `exit_code=0`, `passed=True`, `total_tests=0`.
   - `TestRunner.run_pytest('packages/univerify/tests/test_z3_prover.py')` truncated `output_summary` to `1000` chars.

---

## 3. Baseline Test Coverage Gaps

- **`test_runner.py`:** **0 dedicated unit tests** (`test_test_runner.py` does not exist).
- **`cli.py`:** 7 of 11 commands untested (`gate`, `scan-code`, `score`, `prove-paise`, `prove-touch`, `prove-ledger`, `scan-project`).
- **`gatekeeper.py`:** `verify_file()` and `verify_code(..., test_path=...)` untested.
- **No adversarial suite** exists yet for nested breaks, solver timeouts, symlink escapes, TOCTOU post-test mutations, or manifest tampering.
