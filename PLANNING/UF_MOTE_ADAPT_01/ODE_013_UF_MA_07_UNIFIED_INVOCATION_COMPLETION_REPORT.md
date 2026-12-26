# ODE-013 — UF-MA-07 Unified Invocation Contract Completion Report

**Execution ID:** ODE-013  
**Workstream:** `UF-MA-07` — Unified Governed Invocation Contract  
**Repository:** `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge`  
**Branch:** `feat/uf-mote-adapt-01-phase1`  
**Implementation Status:** `ODE_013_COMPLETED_WITH_CARRIED_CONDITIONS`  
**Governance Status:** `UF-MA-07 = COMPLETED` (`TaskEngine.complete_task("UF-MA-07")`, `GOV_TASK_CLOSED` log_id `34`)  
**UF-MOTE-ADAPT-01 Progress:** `7 / 7 COMPLETED` (`UF-MA-01` through `UF-MA-07`)

---

## 1. Deliverables Implemented

1. **Core Unified Invocation Engine:**
   - [unified_invocation.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/packages/unigov/src/unigov/unified_invocation.py)
   - Defines `INVOCATION_CONTRACT_VERSION = "1.0"`, `MAX_JSON_INPUT_BYTES = 131072`, `InvocationOrigin` (`CLI`, `JSON`, `MCP`), `PrincipalType`, `InvocationStatus`, `InvocationIdentity`, `InvocationRequest` (`extra="forbid"`), `InvocationError`, `InvocationResult`, `CapabilitySpec`, `CapabilityRegistry`, `UnifiedInvocationDispatcher`, `CLIInvocationAdapter`, `JSONInvocationAdapter`, `MCPInvocationAdapter`, and `build_default_dispatcher()`.
   - Converges CLI, JSON, and MCP onto the single governed lifecycle:
     `Receive -> Parse -> Validate -> Authenticate -> Resolve Capability -> Evaluate Policy -> Authorize -> Execute -> Verify -> Record -> Return`.
   - Integrates MA-05 (`ProgressiveContextBuilder` / `ProgressiveContextContract`) as non-authoritative context and MA-06 (`AgentTurnLedger`) for hash-chained observability.
2. **CLI Wiring:**
   - [cli.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/packages/unigov/src/unigov/cli.py) (`@app.command("invoke")`) routes `unigov invoke <capability_id>` through `CLIInvocationAdapter` and `build_default_dispatcher()`.
3. **MCP Wiring:**
   - [mcp.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/packages/unigov/src/unigov/mcp.py) exposes `unigov_invoke` in `TOOLS_MANIFEST` and `TOOL_HANDLERS` via `MCPInvocationAdapter` and `build_default_dispatcher()`.
4. **Adversarial & Cross-Adapter Test Suite:**
   - [test_uf_ma_07_unified_invocation.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/tests/test_uf_ma_07_unified_invocation.py) (30 test cases).

## 2. Empirical Verification Results

Executed command:
```bash
UNICORTEX_BRAIN_MEMORY_DB=/tmp/ode013_brain_memory.db \
PYTHONPATH=packages/unigov/src:packages/uniskill/src:packages/unimemory/src:packages/univerify/src:. \
/home/uniai/.local/venv314/bin/pytest \
  tests/test_uf_ma_07_unified_invocation.py \
  tests/test_uf_ma_05_progressive_context.py \
  tests/test_uf_ma_06_turn_ledger.py \
  tests/test_h6a_operator_cli.py \
  tests/test_risk01_human_auth.py \
  tests/test_uf_ma_01_governance_approval.py \
  packages/unigov/tests/test_u3_antigravity_mcp_lifecycle.py -q
```
- **Observed Result (Post-Closure):** `113 passed in 13.84s` (0 failed, 0 skipped; 30/30 in `test_uf_ma_07_unified_invocation.py` + 83 regression tests across MA-01, MA-05, MA-06, RISK-01, H6-A, and U3 MCP lifecycle).

## 3. Governance Closure Verification & Final Verdict

- **Approval Request:** `apr-24ffa621102842` (`HUMAN_APPROVED`)
- **Operation ID:** `task.close:UF-MA-07` (`TASK_CLOSURE`)
- **Scope Hash:** `fcdd7dea21ae27f55290d849bf0d7a9b2705b235ff2259bfd6c89c2594a5d382`
- **Credential ID:** `cred-540505b34f4e47b1`
- **Founder Key ID:** `founder-ed25519-2026-01` (`shoeb_ahmad`, `founder`, `ed25519_tty_pkcs8`)
- **Nonce Consumed:** `a86ec383d44081c31b378cbb46cd03d3db578d24606f9720480d8dae01d01411` (`2026-12-12T18:10:45.376846+00:00`)
- **`evaluate_governance_approval()`:** `approved=True`, `human_approved=True`
- **`verify_governance_decision_in_db()`:** `ok=True`, `reason="HUMAN_RECORD_VALID"`
- **`TaskEngine.complete_task("UF-MA-07")`:** `True` (`completed_at: 2026-12-12T18:16:52Z`)
- **Audit Log:** `GOV_TASK_CLOSED` recorded (`log_id: 34`, `passed: 1`, `checked_at: 2026-12-12 18:16:53`)
- **Workstream States (`UF-MA-01` .. `UF-MA-07`):** All 7 (`UF-MA-01`, `UF-MA-02`, `UF-MA-03`, `UF-MA-04`, `UF-MA-05`, `UF-MA-06`, `UF-MA-07`) are `COMPLETED`.

### Carried Conditions (Unresolved / Disclosed)
- **`RISK-02` (`OPEN`):** Same-UID filesystem write access to `.unigov/state.db` remains unmitigated until a future OS-isolation workstream.
- **Idempotency Cache:** Per-dispatcher-instance in memory (not persisted across process restarts).
- **Secret Redaction:** `redact_secrets()` covers sensitive keys and configured value patterns (`sk-...`, `Bearer ...`), not arbitrary unlabeled token formats.

**Final Verdict:** `ODE_013_COMPLETED_WITH_CARRIED_CONDITIONS`
