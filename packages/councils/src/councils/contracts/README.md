# `councils.contracts`

Shared Pydantic v2 domain models and enumerations used across `specialists`, `deliberation`, and `verifier`.

## Files

- [`__init__.py`](__init__.py) — Re-exports all contract enums and models.
- [`models.py`](models.py) — Canonical schema definitions.

## Key Types ([`models.py`](models.py))

### Enums
- `TriadLanguage`: `python`, `kotlin`, `security`, `rust`, `unknown`
- `FindingSeverity`: `CRITICAL`, `WARNING`, `INFO`
- `AdapterState`: `AVAILABLE`, `UNAVAILABLE`, `DEGRADED`
- `CouncilRole`: `ARCHITECTURE_AND_DOMAIN`, `SURFACES_AND_INTERACTION`, `DATA_AND_HARDWARE`, `SECURITY_AND_APPSEC`, `DEVILS_ADVOCATE_AND_RISK`

### Audit & Verification Models
- `ToolProbeResult`: Records external analyzer binary availability (`tool_name`, `state`, `executable_path`, `reason`).
- `CodeFinding` / `CodeAuditReport`: Per-file/target findings with `critical_count` and `warning_count` properties.
- `SecretFinding` / `SecretScanResult`: High-entropy/pattern secret detection with `masked_preview` and `shannon_entropy`.
- `Z3SecurityBoundResult`: SMT satisfiability and `invariant_proved` / `counterexample` output.
- `TaintTrace`: Cross-file or intra-procedural source-to-sink trace (`engine`: `semgrep | joern | builtin`, plus `opengrep` in `OpengrepTaintAdapter`).
- `PocVerificationResult`: Sandbox PoC reproduction outcome (`reproducible`, `sandbox_used`, `exit_code`, `evidence`).
- `TriadExecutionResult` & `TriadVerificationCertificate`: Workspace/file verification certificate (`overall_passed`, `syntax_valid`, `security_valid`, `invariants_valid`, `artifact_soundness_score`).
- `UnifiedAuditReport`: Aggregates `TriadVerificationCertificate`, `TaintTrace`, `PocVerificationResult`, `ToolProbeResult`, and optional `PlenaryDecision`.

### Deliberation & MCTS Models
- `MCTSAction`, `TrajectoryStep`, `TrajectoryPlan`: Multi-step MCTS reasoning plan (`is_sound` and `overall_value`).
- `CouncilVote`, `PlenaryDecision`: Per-council votes and aggregated plenary ratification verdict.
