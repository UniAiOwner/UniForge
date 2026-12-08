# UPIS Phase 8 Dependency Cycle Resolution (`uniexec <-> univerify` — Option B)

**Protocol:** UADP v1.0  
**Status:** **RESOLVED (0 Cycles Verified by `check_dependency_dag()`)**

---

## 1. Before vs. After Dependency Architecture
- **Before:**
  - `packages/uniexec/pyproject.toml` listed `"univerify>=2026.1.0"` under `[project.optional-dependencies] adapters`.
  - `packages/uniexec/src/uniexec/adapters.py` imported `from univerify.gatekeeper import Gatekeeper` inside `_default_verify_code_gate()`.
  - `packages/univerify/src/univerify/execution/uniexec_adapter.py` imported `uniexec.platforms.linux` and `uniexec.models`.
  - Result: `check_dependency_dag()` failed with `Circular dependency detected: uniexec -> univerify -> uniexec`.
- **After (Option B):**
  - `packages/uniexec/src/uniexec/adapters.py`: Removed `univerify` import; introduced `register_verify_code_gate_handler(handler)` + fail-closed `VERIFY_GATE_NOT_WIRED` guard.
  - `packages/uniexec/pyproject.toml`: Removed `"univerify>=2026.1.0"` from optional extras.
  - `src/uniforge/composition.py`: Added `verify_code_gate_with_univerify()`, `wire_execution_verification_bridge()`, and `build_composed_host_actions()`.
  - `src/uniforge/cli.py`: Wired `wire_execution_verification_bridge()` at CLI startup.
  - `packages/univerify/`: Unchanged; one-way `univerify -> uniexec` preserved for `UVM-R2` Bubblewrap isolation.

## 2. Package Ownership & Public API Compatibility
- `UniExec` retains execution ownership; `UniVerify` retains verification ownership; `src/uniforge/` owns integration wiring.
- `build_uniforge_host_actions(overrides=...)` and `build_prelude_rpc_stubs()` remain 100% backward compatible.

## 3. Rollback Strategy
- Revert edits to `packages/uniexec/src/uniexec/adapters.py`, `packages/uniexec/pyproject.toml`, `src/uniforge/cli.py`, and remove `src/uniforge/composition.py` if ever needed (note: doing so would re-introduce the `uniexec <-> univerify` cycle).
