# UPIS Phase 8 Architecture Specification (`Phase 8.0`)

**Protocol:** UADP v1.0  
**Scope:** Option B Dependency Cycle Resolution (`uniexec <-> univerify`) + Controlled Single-Host Pilot + Durable Auto-Resume Checkpoint Engine  
**Roadmap Cap:** Phase 10 (`UPIS v1.0 Final Certification & Architecture Freeze`)

---

## 1. Option B Composition Architecture
```
Before:
[UniExec] <======> [UniVerify]   (Circular AST dependency)

After:
[UniExec] <------- [UniVerify]   (UniVerify Level 4 UVM-R2 -> UniExec sandbox)
   ^                    ^
   |                    |
   +--- [UniForge Composition Layer: src/uniforge/composition.py] ---+
```
- **`UniExec` (`packages/uniexec/`):** Pure policy-gated execution runtime. Exposes `register_verify_code_gate_handler()` and `get_verify_code_gate_handler()` in `uniexec.adapters`; fails closed (`RuntimeError: VERIFY_GATE_NOT_WIRED`) if `verify.code_gate` is called without composition wiring or explicit override. Zero imports of `univerify`.
- **`UniVerify` (`packages/univerify/`):** Verification & formal proof authority. Retains one-way `UniExecAdapter` dependency on `uniexec` for Bubblewrap Level 4 `UVM-R2` test isolation.
- **`UniForge` Composition Root (`src/uniforge/composition.py`):** Owns cross-module `verify_code_gate_with_univerify` bridge and `wire_execution_verification_bridge()`.

## 2. UniForge Durable Auto-Resume Checkpoint Engine (`src/uniforge/resume.py`)
- Persists active task/step cursor atomically to `.uniforge/checkpoints/active_session.json` without mutating `.unigov/state.db` or `~/.unicortex/brain_memory.db`.
- `uniforge resume --json` inspects saved cursor + live workspace files + `git status --short` and returns a structured Resume Packet pointing directly to the interrupted step.

## 3. Controlled Single-Host Pilot Architecture
- Isolated pilot storage (`.uniforge/phase8_pilot/`), local `0o700` keys directory + `0o600` pilot-only keys (`LocalFileKeyProvider`), `ExternalKmsKeyProvider` unprovisioned, Global Intelligence sharing disabled (`authorized=False`), online SQLite WAL backup + isolated disposable restore, and strictly read-only `upis doctor --verbose --json`.
