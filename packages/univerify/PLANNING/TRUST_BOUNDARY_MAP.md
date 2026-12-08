# UniVerify 2.0 — Trust Boundary Map (`UVM-R0`)

**Repository:** `UniAiOwner/UniForge-2.0` (`69afa94f1d4b22d1d81840ff334a9d6893af7791`)

---

## 1. Trust Boundaries

```
[Untrusted Input Zone]
  - Submitted Source Code / Patches / Test Suites / CLI Paths
        │
        ▼  TB-1: Input & Scope Validation Boundary
[UniVerify Orchestrator & Static/Formal Engines] (Trusted Verifier Process)
  - Lexical + AST/PSI Static Analysis (no code execution)
  - Z3 SMT Solver (bounded timeout, no eval of target code)
        │
        ▼  TB-2: Execution Boundary (UniVerify -> UniExec)
[UniExec Sandbox Runtime] (Isolated Process / Linux bwrap + cgroups + no-net)
  - Untrusted Test Execution + Stdout/Stderr/JUnit Capture
        │
        ▼  TB-3: Evidence & Attestation Boundary
[Evidence & Decision Engine]
  - SHA-256 Artifact Identity + Canonical Manifest + Attestation
  - Deterministic Policy Evaluation -> PASS | FAIL | INCOMPLETE | INVALID
        │
        ├──▶ TB-4: Governance Boundary (UniVerify -> UniGov)
        ├──▶ TB-5: Skill Lifecycle Boundary (UniVerify -> UniSkill / uniforge)
        └──▶ TB-6: Event Bus Boundary (UniVerify -> UniBus UDS/SQLite)
```

---

## 2. Boundary Specifications & Invariants

### TB-1: Untrusted Input -> UniVerify Orchestrator
- **Crossing data:** Source text, file paths, patch diffs, test paths, policy selection.
- **Invariants:**
  - Never `eval`/`exec`/`import` target source code inside the UniVerify process.
  - Reject path traversal and symlinks escaping the declared workspace root.
  - Record exact SHA-256 of all input artifacts before any processing.

### TB-2: UniVerify -> UniExec Execution Boundary
- **Crossing data:** `ExecutionRequest` (test command / harness invocation, workspace read-only/scratch mount, timeout, memory/CPU limits).
- **Invariants:**
  - UniVerify must **never** fall back to host `subprocess.run` if UniExec is unavailable (`DENY` -> `INCOMPLETE`).
  - Capability grants (if any) stay in UniExec's `CapabilityAuthority`; test workloads never receive host tokens.
  - Execution outputs (stdout, stderr, exit code, structured test report) are treated as **untrusted data** when parsed by UniVerify.

### TB-3: Sub-Engines -> Evidence & Decision Engine
- **Crossing data:** Normalized static findings, Z3 `Z3ProofResult`s (with obligation digest & assumptions), `UniExec` execution evidence.
- **Invariants:**
  - No sub-engine can emit `PASS` or fabricate passing results for skipped levels.
  - Re-verify artifact SHA-256 after test execution to detect TOCTOU workspace modifications.

### TB-4: UniVerify -> UniGov Governance Boundary
- **Crossing data:** Signed / integrity-protected verification report (`GateResult` v2 + `EvidenceManifest`) and policy requirements (`UniGov` -> `UniVerify`).
- **Invariants:**
  - `UniGov` remains the governance authority (task state transitions, DAG unlocking).
  - `UniVerify` remains the technical verification authority; no circular dependency where `UniVerify` mutates `UniGov` state directly.

### TB-5: UniVerify -> UniSkill / `uniforge` Runtime
- **Crossing data:** `UniVerifyPort.verify_outcome(...)` -> `VerificationResultContract` (`independent=True`, `evidence_id`, `status`).
- **Invariants:**
  - Align `InvariantViolation` field names (`rule_id` vs `rule_name`) so `LiveUniVerifyPort` never crashes with `AttributeError`.

### TB-6: UniVerify -> UniBus Event Boundary
- **Crossing data:** Verification lifecycle events (`univerify.gate.started`, `univerify.gate.completed`, `univerify.gate.failed`).
- **Invariants:**
  - Because `UniBus.publish_event()` does not sign payloads automatically, UniVerify must attach HMAC/digest attestation (`sign_ipc_payload` / `EvidenceManifest` digest) to critical verification events.
