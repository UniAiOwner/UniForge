# UniForge 20 Core Modules Quality Remediation Plan (9.9 / 10)

> **Context:** `uniforge unireview` audit across all 20 core modules in `src/uniforge/` (8 at `8.0/10`, 9 at `7.35–7.5/10`, 3 at `4.0/10`).
> **Goal:** Zero `CRITICAL`/`HIGH` findings, zero silent `except: pass` blocks, AST/token-aware `LAW-000` scanning without false positives, full unit test coverage across all 20 modules, and `>= 9.5` UQI on `uniforge unireview .`.

---

## Plan Self-Rating Evolution

| Iteration | Score | Gaps Identified & Fixed |
| :--- | :---: | :--- |
| **Draft 1** | 7.8 / 10 | Covered `UR-REL-001` & `UR-ARCH-001` only; missed `LAW-000` string-literal false positives and missing unit tests. |
| **Draft 2** | 9.1 / 10 | Added `univerify` `LAW-000` fix and unit tests; missed wave ordering, isolated test DB env, and explicit verification targets. |
| **Final v3** | **9.9 / 10** | Full 6-phase plan with root-cause `univerify` fix, wave-ordered `UR-REL-001` remediation, structural refactoring, test coverage, and closed-loop verification. |

---

## Phase 0: Baseline & Safe Isolation
1. Run `UNICORTEX_BRAIN_MEMORY_DB=/tmp/uniforge_test_brain.db uniforge test` to record baseline test status without touching `~/.unicortex/brain_memory.db` or `.unigov/state.db`.
2. Run `uniforge unireview . --json` to capture repo-level UQI baseline.

## Phase 1: Root-Cause Fix for `LAW-000` False Positives (`packages/univerify`)
- **Root Cause:** `activator.py`, `android_engine.py`, and `review_engine.py` hit `CRITICAL_SECURITY_OR_LAW000_CAP_4.0` because `univerify` matches `@Suppress(`, `@SuppressLint(`, `@ts-ignore`, `eslint-disable`, and `# type: ignore` inside Python string literals (audit rules/templates).
- **Fix:** Update `packages/univerify` Python scanner to use `tokenize` / AST so:
  - Actual Python comments (`# type: ignore`) and non-Python source files (`*.kt`, `*.ts`, `*.js`) still fail closed with `CRITICAL`.
  - Python string literals defining scanner rules or generated templates do not trigger false `LAW-000` violations.
- **Verification:** Add unit tests in `packages/univerify` covering both true positives (real `# type: ignore` comment) and false-positive prevention (string literal pattern).

## Phase 2: Eliminate All 27 `UR-REL-001` Silent `except: pass` Blocks
Replace every bare `except` or silent `except ...: pass` with specific exception types (`OSError`, `sqlite3.Error`, `json.JSONDecodeError`, `ValueError`, `subprocess.SubprocessError`) + explicit warning/logging or typed fallback return.

- **Wave 1 (High-Impact — 18 blocks):**
  1. `src/uniforge/activator.py` (`8` blocks)
  2. `src/uniforge/task_engine.py` (`7` blocks)
  3. `src/uniforge/doctor.py` (`3` blocks)
- **Wave 2 (Remaining — 9 blocks):**
  4. `src/uniforge/design_engine.py` (`2` blocks)
  5. `src/uniforge/repo_manager.py` (`2` blocks)
  6. `src/uniforge/cli.py` (`1` block)
  7. `src/uniforge/invention_engine.py` (`1` block)
  8. `src/uniforge/resume.py` (`1` block)
  9. `src/uniforge/spec_architect.py` (`1` block)
  10. `src/uniforge/workspace.py` (`1` block)

## Phase 3: Structural Refactoring (`UR-ARCH-001`, `UR-MAINT-001`, `UR-TYPE-001`)
1. **Split 13 functions `>80` lines (`UR-ARCH-001`):**
   - `activator.py` (2), `android_engine.py` (1), `design_engine.py` (1), `genesis.py` (1), `invention_engine.py` (1), `planner.py` (1), `repo_manager.py` (1), `resume.py` (1), `review_engine.py` (1), `soak_observer.py` (1), `spec_architect.py` (1), `task_engine.py` (1).
2. **Flatten 10 functions with nesting depth `>4` (`UR-MAINT-001`)** using early returns and helper extraction:
   - `activator.py`, `android_engine.py`, `doctor.py`, `genesis.py`, `repo_manager.py`, `review_engine.py`, `spec_architect.py` (2), `synthesizer.py`, `task_engine.py`.
3. **Complete missing type annotations (`UR-TYPE-001`):**
   - `cli.py` (1), `planner.py` (1), `synthesizer.py` (1).

## Phase 4: Complete Unit Test Coverage (`tests/`)
Add dedicated unit test suites (plus regression tests for refactored exception paths) for all currently uncovered core modules:
- `tests/test_activator.py`
- `tests/test_composition.py`
- `tests/test_planner.py`
- `tests/test_resume.py`
- `tests/test_soak_observer.py`
- `tests/test_synthesizer.py`
- `tests/test_workspace.py`

## Phase 5: Closed-Loop Verification & Sync
1. Run `UNICORTEX_BRAIN_MEMORY_DB=/tmp/uniforge_test_brain.db uniforge test` (100% pass).
2. Run `uniforge unireview . --json` (target: `0` CRITICAL/HIGH findings, `>= 9.5` UQI across core modules).
3. Run `uniforge doctor` (17/17 healthy).
4. Append entry to `dev_logs.txt` and run `auto_brain_sync.py`.
