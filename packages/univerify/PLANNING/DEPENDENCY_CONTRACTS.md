# UniVerify 2.0 — Dependency & Integration Contracts (`UVM-R0`)

**Repository:** `UniAiOwner/UniForge-2.0` (`69afa94f1d4b22d1d81840ff334a9d6893af7791`)

---

## 1. Package Dependencies (`packages/univerify/pyproject.toml`)

| Dependency | Current Status | Required Action (UVM-R1+) |
|---|---|---|
| `typer>=0.12.0` | Declared | Keep |
| `rich>=13.7.0` | Declared | Keep |
| `pydantic>=2.7.0` | Declared | Keep |
| `z3-solver` | **Missing from `pyproject.toml`** (imported at top level in `z3_prover.py:12`) | **Add `z3-solver>=4.13.0` to `dependencies`** |
| `uniexec` | Not yet wired | Add explicit adapter dependency/optional integration for UVM-R2 |
| `pytest` (dev/test) | Not declared | Add `[project.optional-dependencies] dev = ["pytest>=8.0"]` |

---

## 2. Downstream Callers Relying on `UniVerify` (Backward Compatibility)

Any UniVerify 2.0 refactor **must** preserve or cleanly migrate these active callers:

| Caller File | Symbol Used | Compatibility Contract |
|---|---|---|
| `packages/uniexec/src/uniexec/adapters.py:84-101, 259, 299-300` | `Gatekeeper().verify_code(code_text, filename, test_path)` & `res.to_readable_summary()` | Keep `Gatekeeper.verify_code` and `GateResult.to_readable_summary()` working without breaking signature. |
| `packages/unigov/src/unigov/doctor.py:288-312, 409` | `Gatekeeper().verify_code(...)`, reads `res.is_passed`, `res.latency_ms`, `res.blockers` | Keep `is_passed`, `latency_ms`, `blockers` properties/fields on `GateResult`. |
| `src/uniforge/skill_runtime.py:115-154` | `InvariantGuard.check_code(...)`, reads `v.rule_id` (bug: currently `v.rule_name` in `models.py:12`) | Expose `rule_id` (with `rule_name` alias/property) on normalized finding / `InvariantViolation` model. |
| `packages/uniwatch/src/uniwatch/sentinel.py:47-55` | `InvariantGuard.check_code(code_text, filename=file_path.name)` | Preserve `InvariantGuard.check_code` return shape (`passed`, `violations`). |
| `packages/triad/sovereign_triad/triad_orchestrator.py:32-34` | `Gatekeeper`, `DeterministicArtifactScorer` | Preserve exports in `univerify` until migrated to v2 orchestrator. |
| `packages/deliberation/frontal_lobe.py:31-33` | `Gatekeeper`, `DeterministicArtifactScorer` | Same as above. |
| `src/uniforge/activator.py:208` | `Gatekeeper` | Same as above. |
| `src/uniforge/review_engine.py:11`, `android_engine.py:327` | `strip_code_comments` | Preserve signature `strip_code_comments(text, ext="")` (upgrade implementation to lexer-safe). |

---

## 3. Upstream System Integration Contracts

### 3.1 `UniVerify <-> UniExec` (`packages/uniexec/src/uniexec/`)
- **Current UniExec API:**
  - `build_default_compat_engine(...) -> CompatUniExecEngine` (`runtime.py:127-203`)
  - `UniExecEngine.execute(request: ExecutionRequest, context: PolicyContext, *, scope_by_capability=None) -> ExecutionResult` (`engine.py:34-164`)
  - `LinuxBubblewrapBackend(LinuxSandboxConfig(...))` (`platforms/linux.py:61-100`)
- **Critical Architectural Finding (`UVM-R0` Risk):**
  - `UniExec`'s `LinuxBubblewrapBackend` executes Python `request.source` (`_classify_and_build_sandbox_source`). Moreover, `packages/unigov/src/unigov/executor.py:814-831` explicitly notes that `pytest` execution inside `bwrap` requires packaging/mounting the Python test environment and pytest runner explicitly.
  - **Contract Requirement for UVM-R2:** `uniexec_adapter.py` must define how `UniVerify` submits a scoped test harness invocation (e.g., `pytest --junitxml=...` or JSON report) inside `UniExec` with read-only workspace mount + scratch tmp + zero network + cgroup limits, and must return `INCOMPLETE` (never host fallback `DENY`) if `UniExec` preflight fails or `pytest` cannot be mounted into the sandbox.

### 3.2 `UniGov <-> UniVerify` (`packages/unigov/src/unigov/`)
- **Current State:** `unigov/executor.py:866-940` and `unigov/mcp_lifecycle.py:938-1075` bypass `UniVerify` and call `LinuxBubblewrapBackend` directly; `mcp_lifecycle.py:948` accepts `verify_fn: Callable[[Path, str], tuple[int, str]] | None`.
- **Target Contract (UVM-R6):**
  - `UniGov -> UniVerify`: Supplies verification policy (`VerificationPolicy` with mandatory levels, timeout, scope).
  - `UniVerify -> UniGov`: Returns integrity-protected `GateResult` / `EvidenceManifest` (or `verify_fn` adapter wrapping `Gatekeeper`).

### 3.3 `UniVerify -> UniBus` (`packages/unibus/src/unibus/`)
- **Current UniBus API:**
  - `UniBus.publish_event(topic: str, payload: Dict[str, Any], priority: EventPriority = EventPriority.NORMAL, event_id: Optional[str] = None) -> EventRecord` (`bus.py:384-423`)
  - `sign_ipc_payload(payload: Dict[str, Any], secret_token: str) -> Dict[str, Any]` (`uds.py:35-50`)
- **Target Contract (UVM-R6):**
  - Emit `univerify.gate.started`, `univerify.gate.passed`, `univerify.gate.failed`, `univerify.gate.incomplete` events with artifact SHA-256, policy version, and HMAC/digest signature (`sign_ipc_payload` / attestation envelope) since `publish_event` itself does not sign payloads.

### 3.4 `UniSkill <-> UniVerify` (`packages/uniskill/src/uniskill/`)
- `UniVerifyPort.verify_outcome(*, correlation_id, skill_id, skill_version, execution_response) -> VerificationResultContract` (`ecosystem.py:64-72`).
- Must return `independent=True`, `evidence_id`, and `VerificationStatus` (`ecosystem.py:208-226`).
