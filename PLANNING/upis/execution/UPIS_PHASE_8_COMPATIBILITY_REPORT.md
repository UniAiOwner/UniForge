# UPIS Phase 8 Compatibility Report

**Protocol:** UADP v1.0  
**Scope:** Cross-Package API Compatibility & Protected DB Boundaries

---

## 1. Compatibility Summary
- **`uniexec`:** `build_uniforge_host_actions(overrides=...)` and `build_prelude_rpc_stubs()` signatures preserved. Existing callers passing `overrides` continue unchanged; composition callers use `uniforge.composition.wire_execution_verification_bridge()` or `build_composed_host_actions()`.
- **`univerify`:** Zero code changes required; `Gatekeeper` and `TestRunner` preserve exact public contracts and Level 4 `UVM-R2` Bubblewrap isolation.
- **`unimemory` / `UPIS`:** Strictly read-only `upis doctor --verbose` extended to verify `--bus-db` with `mode=ro&immutable=1` when no live WAL exists (`0` bytes mutated across DB/WAL/SHM files).
- **Protected Databases:** `~/.unicortex/brain_memory.db` and `.unigov/state.db` remain strictly isolated and byte-for-byte unchanged.
