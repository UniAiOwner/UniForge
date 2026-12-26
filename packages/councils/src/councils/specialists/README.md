# `councils.specialists`

Multi-language static/AST auditors, security & Z3 SMT checkers, external SOTA tool adapters, and unified workspace orchestration.

## Files

- [`__init__.py`](__init__.py) — Exports `SovereignTriadOrchestrator`, `PythonSpecialist`, `KotlinSpecialist`, `SecuritySpecialist`, `ExternalAnalyzerRunner`, `OpengrepTaintAdapter`, `probe_external_tools`.
- [`orchestrator.py`](orchestrator.py) — Implements `SovereignTriadOrchestrator` (`audit_target`, `verify_workspace`).
- [`python_ast.py`](python_ast.py) — Implements `PythonAsyncVisitor` and `PythonSpecialist`.
- [`kotlin_ast.py`](kotlin_ast.py) — Implements `_check_delimiter_balance` and `KotlinSpecialist`.
- [`security_audit.py`](security_audit.py) — Implements `SecuritySpecialist` (Shannon entropy secret scanning, weak crypto/cleartext detection, Z3 SMT bounds).
- [`external_adapters.py`](external_adapters.py) — Implements `probe_external_tools` and `ExternalAnalyzerRunner`.
- [`taint_opengrep.py`](taint_opengrep.py) — Implements `OpengrepTaintAdapter`.

## Specialist Capabilities & Invariants

- **`PythonSpecialist` ([`python_ast.py`](python_ast.py))**: Uses `ast.NodeVisitor` (`PythonAsyncVisitor`) to flag blocking `time.sleep()` or `requests.*` calls inside `async def` (`PY-ASYNC-BLOCKING-001`), plus Law-000 `# type: ignore` / silent exception suppression checks and optional `UniExec` sandbox execution.
- **`KotlinSpecialist` ([`kotlin_ast.py`](kotlin_ast.py))**: Validates balanced `()`, `[]`, `{}` delimiters outside string literals/comments (`_check_delimiter_balance`), enforces Law-000 (`@Suppress`), Law ACC-001 (integer paise vs `Float`/`Double` currency), and Material 3 `48.dp` touch bounds.
- **`SecuritySpecialist` ([`security_audit.py`](security_audit.py))**: Detects known API key prefixes (`AIza...`, `ghp_...`), high-entropy secret assignments via Shannon entropy, weak crypto (`DES`, `RC4`, `MD5`, `SHA1`), `android:usesCleartextTraffic="true"`, and proves formal bounds with `z3` (`Z3SecurityBoundResult`) when `z3-solver` is available.
- **`ExternalAnalyzerRunner` ([`external_adapters.py`](external_adapters.py))**: Probes and invokes `ast-grep` (verifying `--version` to avoid Linux `sg` / `newgrp` shadowing), `semgrep`, `gitleaks`, and `osv-scanner`.
- **`OpengrepTaintAdapter` ([`taint_opengrep.py`](taint_opengrep.py))**: Runs `opengrep --enable-interfile --json` for zero-JVM cross-file taint analysis.
- **`SovereignTriadOrchestrator` ([`orchestrator.py`](orchestrator.py))**: Walks workspaces (skipping `.git`, `.venv`, `build`, `dist`, `__pycache__`, `.gradle`, `node_modules`), dispatches `.py`, `.kt`/`.kts`, and `AndroidManifest.xml` to specialists, optionally runs `OpengrepTaintAdapter`, and uses `UniBus` lease locking (`council.workspace_audit_mutex`) when available.

## Honest Limitations

- External tools (`ast-grep`, `semgrep`, `gitleaks`, `osv-scanner`, `opengrep`) are optional system binaries; when absent from `PATH`, adapters return `AdapterState.UNAVAILABLE` in `ToolProbeResult` and fall back to built-in AST/regex/entropy checks rather than failing silently or faking results.
- `KotlinSpecialist` uses lexical/delimiter scanning rather than a full `kotlinc` PSI parser.
