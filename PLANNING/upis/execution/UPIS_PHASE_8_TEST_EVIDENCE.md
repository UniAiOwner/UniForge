# UPIS Phase 8 Test & Regression Evidence

**Date:** 2026-12-09  
**Isolation Environment:** `UNICORTEX_BRAIN_MEMORY_DB=/tmp/uniforge_phase8_disposable.db`

---

## 1. Lint Verification
- **Command:** `ruff check --select E,F,W --ignore E501 packages/unimemory packages/uniexec/src/uniexec/adapters.py src/uniforge/composition.py src/uniforge/resume.py tests/test_phase8_option_b_and_resume.py`
- **Outcome:** **`All checks passed!`** (`0` errors)

## 2. Sequential Monorepo Regression Matrix

| Suite | Phase 7 Baseline | Phase 8 Result | Status |
| :--- | :--- | :--- | :--- |
| `unimemory` (`packages/unimemory/tests`) | `81 passed` | **`82 passed` (`10.41s`)** | **PASS** (+1 Phase 8 Pilot E2E suite) |
| `unibus` (`packages/unibus/tests`) | `29 passed` | **`29 passed` (`3.63s`)** | **PASS** |
| `uniskill` (`packages/uniskill/tests`) | `53 passed` | **`53 passed` (`1.51s`)** | **PASS** |
| `uniwatch` (`packages/uniwatch/tests`) | `27 passed` | **`27 passed` (`2.59s`)** | **PASS** |
| `univerify` (`packages/univerify/tests`) | `92 passed` | **`92 passed` (`2.95s`)** | **PASS** |
| `uniexec` (`packages/uniexec/tests`) | `178 passed, 18 skipped` | **`178 passed, 18 skipped` (`2.84s`)** | **PASS** (18 env-gated `UNIEXEC_LIVE_CGROUP_PARENT`) |
| `unigov` (`packages/unigov/tests`) | `244 passed` | **`244 passed` (`37.82s`)** | **PASS** |
| Root `tests/` (`tests/`) | `44 passed, 2 failed` (DAG cycle) | **`50 passed` (`15.75s`)** | **PASS** (Both DAG tests green + 4 Option B/Resume tests) |

## 3. Protected Database SHA-256 Verification
- `/home/uniai/.unicortex/brain_memory.db`: `d61a04016e8ba68fe44370e196edf70b376dafcd8d40b3868adabd5f516acc7a` (**UNCHANGED**)
- `.unigov/state.db`: `60cce227d7f363cb55deb14e00f31afa290be219114ff22d69873702cdeb6f52` (**UNCHANGED**)
