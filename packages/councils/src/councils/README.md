# `councils` Source Package

Root Python package for Sovereign Councils. See [../../README.md](../../README.md) for architecture, CLI commands, and test instructions.

## Public Exports ([`__init__.py`](__init__.py))

- **Contracts**: `AdapterState`, `CodeAuditReport`, `CodeFinding`, `CouncilRole`, `CouncilVote`, `FindingSeverity`, `MCTSAction`, `PlenaryDecision`, `PocVerificationResult`, `SecretFinding`, `SecretScanResult`, `TaintTrace`, `ToolProbeResult`, `TrajectoryPlan`, `TrajectoryStep`, `TriadExecutionResult`, `TriadLanguage`, `TriadVerificationCertificate`, `UnifiedAuditReport`, `Z3SecurityBoundResult`
- **Deliberation**: `MCTSPlanner`, `SovereignCouncilsEngine`, `UniCortexFrontalLobe`
- **Specialists**: `ExternalAnalyzerRunner`, `OpengrepTaintAdapter`, `KotlinSpecialist`, `PythonSpecialist`, `SecuritySpecialist`, `SovereignTriadOrchestrator`, `probe_external_tools`
- **Verifier**: `SandboxPocVerifier`

## Sub-Modules

- [`contracts/`](contracts/README.md) — Shared Pydantic v2 models and enums ([`contracts/models.py`](contracts/models.py))
- [`deliberation/`](deliberation/README.md) — 5 Living Councils, MCTS UCT planner, and `UniCortexFrontalLobe`
- [`specialists/`](specialists/README.md) — Python AST, Kotlin structural, Security/Z3, Opengrep taint, and external analyzer adapters
- [`verifier/`](verifier/README.md) — `SandboxPocVerifier` backed by `UniExec` Bubblewrap
- [`cli.py`](cli.py) — Typer CLI (`probes`, `verify`, `deliberate`) exposed as `councils`, `triad`, and `deliberate`
