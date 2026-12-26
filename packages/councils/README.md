# Councils (`packages/councils`)

Unified Sovereign Councils Pillar for UniForge 2.0, consolidating multi-language static/AST specialists, external structural/taint analyzer adapters, the 5 Living Councils deliberative engine, MCTS trajectory planning, and Bubblewrap sandbox PoC verification.

**Package metadata**: [pyproject.toml](pyproject.toml) · **Source overview**: [src/councils/README.md](src/councils/README.md) · **Test suite**: [tests/](tests/)

---

## Architecture

Councils is organized into four cohesive sub-packages:

1. **Contracts ([`src/councils/contracts/`](src/councils/contracts/README.md))** — Pydantic v2 domain models and enums (`CodeFinding`, `CodeAuditReport`, `TriadVerificationCertificate`, `CouncilVote`, `PlenaryDecision`, `TrajectoryPlan`, `PocVerificationResult`, `ToolProbeResult`, `UnifiedAuditReport`).
2. **Specialists ([`src/councils/specialists/`](src/councils/specialists/README.md))** — `SovereignTriadOrchestrator` coordinating `PythonSpecialist`, `KotlinSpecialist`, `SecuritySpecialist` (Shannon entropy secret scanning + Z3 SMT invariants), `ExternalAnalyzerRunner` (`ast-grep`, `semgrep`, `gitleaks`, `osv-scanner`), and `OpengrepTaintAdapter` (OCaml cross-file taint, zero JVM).
3. **Deliberation ([`src/councils/deliberation/`](src/councils/deliberation/README.md))** — `SovereignCouncilsEngine` (the 5 Living Councils), `MCTSPlanner` (UCT tree search with `UniExec` simulation), and `UniCortexFrontalLobe` executive coordinator (plenary consensus + `UniVerify` Gatekeeper + optional `UniBus` mutex/events + optional `memory_engine` recall/fact storage).
4. **Verifier ([`src/councils/verifier/`](src/councils/verifier/README.md))** — `SandboxPocVerifier`, which runs Python Proof-of-Concept reproduction scripts inside `UniExec` Bubblewrap to separate empirically reproducible findings from theoretical false positives.

---

## CLI Entrypoints

Defined in [pyproject.toml](pyproject.toml) and implemented in [src/councils/cli.py](src/councils/cli.py) (`councils`, `triad`, `deliberate` aliases):

- `councils probes` — Probes `PATH` for `ast-grep`, `semgrep`, `gitleaks`, and `osv-scanner` via `probe_external_tools()`.
- `councils verify [TARGET_DIR] [--deep-taint]` — Runs `SovereignTriadOrchestrator.verify_workspace()` across Python, Kotlin, and `AndroidManifest.xml` files.
- `councils deliberate <TOPIC> [--file PATH]` — Runs `UniCortexFrontalLobe.deliberate()` across all 5 Councils and `Gatekeeper`.

---

## Key Invariants & Honest Limitations

- **Plenary Ratification Invariant (`UniCortexFrontalLobe.deliberate`)**: A proposal is ratified (`is_ratified=True`) only when at least **4 of 5** councils ratify (`score >= 0.75` per council), `UniVerify` artifact soundness is `>= 0.75` (when `univerify` is installed), and `z3_proved` is `True`.
- **Fail-Closed Sandbox Verification**: `SandboxPocVerifier` and `MCTSPlanner` rely on `uniexec.runtime.build_default_compat_engine(..., trust_mode="VERIFIED_LOCAL")`. When `uniexec` is unavailable, `SandboxPocVerifier.verify_poc` **fails closed** (`reproducible=False`, `sandbox_used=False`).
- **Honest External Tool Degradation**: `probe_external_tools()`, `ExternalAnalyzerRunner`, and `OpengrepTaintAdapter` report explicit `AdapterState` (`AVAILABLE`, `UNAVAILABLE`, `DEGRADED`) in `ToolProbeResult` rather than fabricating passes. Note that `SovereignCouncilsEngine` evaluates proposals using deterministic regex/lexical heuristics (not an LLM), so semantic architectural flaws outside those patterns are not caught by the 5 Councils alone.
- **Cross-Pillar Import Budget**: `orchestrator.py` and `frontal_lobe.py` restrict cross-pillar imports to `unibus`, `univerify`, and `uniexec` (via `MCTSPlanner`/`SandboxPocVerifier`), using optional dependency injection for `memory_engine`.

---

## Standalone Verification

```bash
PYTHONPATH=packages/councils/src pytest packages/councils/tests -q
ruff check --select E9,F63,F7,F82 packages/councils/src packages/councils/tests
```

Test modules in [tests/](tests/):
- [tests/test_councils_comprehensive.py](tests/test_councils_comprehensive.py)
- [tests/test_councils_deliberation.py](tests/test_councils_deliberation.py)
- [tests/test_poc_verifier.py](tests/test_poc_verifier.py)
- [tests/test_specialists_ast.py](tests/test_specialists_ast.py)
