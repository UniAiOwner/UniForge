# UPIS Phase 7 Dependency Cycle Architecture Decision (`uniexec <-> univerify`)

**Protocol:** UADP v1.0  
**Status:** Founder Decision Package (ZERO edits applied to `packages/uniexec` or `packages/univerify`)  
**Detection Authority:** `src/uniforge/doctor.py` (`check_dependency_dag`, lines 161–216)

---

## 1. Exact Empirical Root Cause of the Cycle
Static AST analysis in `src/uniforge/doctor.py` (`check_dependency_dag()`) walks all non-test `.py` files across `packages/*/` and builds a package-level import graph. That check currently reports:
- **Failing Check:** `Monorepo Dependency DAG` (`passed: False`)
- **Reported Cycle:** `Circular dependency detected: uniexec -> univerify -> uniexec`
- **Root-Level Impact:** `tests/test_doctor.py` and `tests/test_autonomous_benchmark.py` assert `check_dependency_dag()["passed"] is True` (causing the 2 pre-existing failures in `pytest tests/`).

### Concrete Cross-Package Import Edges
1. **`uniexec -> univerify`:**
   - `packages/uniexec/pyproject.toml` (lines 18–23) declares `univerify>=2026.1.0` under optional extra `adapters` (`dependencies = []` at base).
   - `packages/uniexec/src/uniexec/adapters.py` (line 94) performs a lazy function-level import: `from univerify.gatekeeper import Gatekeeper` inside `_default_verify_code_gate(...)`.
2. **`univerify -> uniexec`:**
   - `packages/univerify/pyproject.toml` (lines 15–21) does NOT list `uniexec` in `dependencies` (only `typer`, `rich`, `pydantic`, `z3-solver`, `cryptography`).
   - `packages/univerify/src/univerify/test_runner.py` (line 13) imports `from univerify.execution.uniexec_adapter import UniExecAdapter`.
   - `packages/univerify/src/univerify/execution/uniexec_adapter.py` (lines 100–101, 223, 315) directly imports `uniexec.platforms.linux` (`LinuxBubblewrapBackend`, `LinuxSandboxConfig`) and `uniexec.models` (`ExecutionRequest`) to run sandboxed pytest/unittest targets (Level 4 `UVM-R2` fail-closed isolation).

---

## 2. Tradeoff Comparison Across Architectural Options

| Option | Design Approach | Cleanliness & Coupling | Ownership Preservation | Blast Radius | Reversible? |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Option A: Inversion of Control / Protocol Contract (`unicontracts` or pure Protocol Registry)** | Define minimal `SandboxTestRunnerProtocol` + `VerificationGateProtocol` in a leaf contracts package (`unicontracts` or `unibus` event contract), have `uniexec` implement sandbox execution without importing `univerify`, and inject `Gatekeeper` adapter at `src/uniforge/` CLI/runtime wiring layer. | Highest; zero runtime cross-imports in `packages/*`; strict acyclic DAG (`0` cycles). | Preserves `UniVerify` ownership of verification rules and `UniExec` ownership of Bubblewrap sandboxing. | Medium (touches `uniexec/adapters.py`, `univerify/execution/uniexec_adapter.py`, root `src/uniforge/` wiring, + tests). | Yes |
| **Option B: Remove `univerify` adapter from `uniexec/adapters.py` (`univerify -> uniexec` one-way)** | Remove `from univerify.gatekeeper import Gatekeeper` inside `packages/uniexec/src/uniexec/adapters.py` and register `_default_verify_code_gate` from top-level `src/uniforge/` / orchestrator (`UniExecAdapter` keeps importing `uniexec`). | High; establishes clear layering (`uniexec` at execution substrate layer below `univerify` verification layer). | `UniExec` stays purely execution runtime; `UniVerify` explicitly sits above `UniExec` for Level 4 test isolation. | Smallest refactor (moves 1 registration binding out of `uniexec/adapters.py` into root CLI/runtime). | Very High |
| **Option C: Shared Bridge Package (`packages/unibridge` or root `src/uniforge/bridges/`)** | Keep both `uniexec` and `univerify` completely ignorant of each other; move cross-module adapters (`_default_verify_code_gate` and `UniExecAdapter` sandbox binding) to top-level `src/uniforge/`. | Clean at `packages/*` level, though requires injecting a runner callback into `univerify.TestRunner` (`HOST_FALLBACK_DENIED` unless wired). | Preserves both cleanly, slightly increases wiring ceremony for standalone `univerify` CLI usage. | Medium (requires wiring `TestRunner` in standalone `univerify` + `uniforge` entrypoints). | Yes |
| **Option D: Document-Only Exception in `check_dependency_dag()`** | Exempt optional extras (`extras_require` / lazy imports) or allowlisted cycles in `doctor.py`. | Weak; masks architectural bidirectional dependency instead of fixing AST coupling. | Preserves existing files with zero code change, but fails `UVM` strict acyclic package invariant. | Zero refactor risk, leaves architectural debt permanent. | Yes |

---

## 3. Recommended Resolution & Safe Migration Plan (Awaiting Founder Approval)
- **Recommended Choice:** **Option B (Make `univerify -> uniexec` strictly acyclic by lifting `_default_verify_code_gate` binding out of `packages/uniexec/src/uniexec/adapters.py` into top-level `src/uniforge/` / `UniCortex` orchestrator)**.
  - *Why Option B wins:* Execution sandboxing (`uniexec`) is naturally a lower-level primitive than verification (`univerify` Level 4 `UVM-R2`). `univerify` MUST depend on `uniexec` for Bubblewrap test isolation (never falling back to host `subprocess.run`). Meanwhile, `uniexec` has no core need to import `univerify` directly — its default tool registry (`_default_verify_code_gate`) can accept injected/lazy capability hooks bound at the `uniforge` application layer, breaking `uniexec -> univerify` cleanly with minimal blast radius and zero regression to `UVM-R2` fail-closed guarantees. (Also synchronize `packages/univerify/pyproject.toml` optional/runtime declaration cleanly if adopted.)
- **Pre-Implementation Requirements (When Approved in a Future Phase):**
  1. Explicitly audit all callers of `uniexec.adapters._default_verify_code_gate`.
  2. Move default gatekeeper binding into root `src/uniforge/` runtime registration while failing closed (`RuntimeError("Verifier hook not wired")`) if `univerify` gate is invoked directly without binding.
  3. Run `univerify` (92+ tests), `uniexec` (178+ tests), `unimemory`, and root `pytest tests/` (`test_doctor.py` + `test_autonomous_benchmark.py`) sequentially to verify `Monorepo Dependency DAG: PASSED (0 cycles)`.
