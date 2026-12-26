# UniVerify: Sovereign Verification & Proof Gate

`univerify` (`version 2026.1.0`) is the fail-closed verification, formal proof, and cryptographic attestation gatekeeper of UniForge / UniCortex.

## Architecture Overview

Verification is structured as a layered pipeline orchestrated by [`Gatekeeper`](src/univerify/gatekeeper.py) and adjudicated by [`DecisionEvaluator`](src/univerify/decision/evaluator.py) using precedence **`INVALID > FAIL > INCOMPLETE > PASS`**:

1. **Level 1 — Layered Static Analysis & Constitutional Guard** ([`analysis/`](src/univerify/analysis/README.md), [`invariants.py`](src/univerify/invariants.py)):
   - **Layer A (Lexical)**: Comment/string-aware comment stripping (`strip_code_comments_safe`) and secret scanning (Google API keys, GitHub tokens, OpenAI keys, AWS keys, private key blocks).
   - **Layer B (Parser)**: Python stdlib `ast` + `tokenize`, JavaScript `node --check`, and isolated Bubblewrap parsers for Kotlin PSI (`uniexec-kotlin-psi`) and TypeScript Compiler API (`uniexec-typescript-ast`).
   - **Layer C (Semantic)**: Law-000 zero-shortcuts (`@Suppress`, `# type: ignore`, `# noqa`, fake mock passes, tautological tests `LAW-TEST-001`), Law ACC-001 zero-float currency (`Double`/`Float` in financial identifiers), and unsafe execution (`eval`, `exec`, `shell=True`).
2. **Level 2 — Formal Z3 SMT Prover** ([`formal/`](src/univerify/formal/README.md), [`z3_prover.py`](src/univerify/z3_prover.py)):
   - Typed `ProofObligation` ASTs compiled into `z3-solver` (`>=4.13.0`) with explicit assumption-consistency checks (contradictory assumptions -> `INVALID`, never vacuous `PROVEN`) and bounded timeouts.
   - Domain provers for integer paise 64-bit overflow safety, double-entry balance (`Sum(Debit) == Sum(Credit)`), buffer index bounds, WCAG/Material 3 `48x48dp` touch targets, and conservative ranking-function loop termination.
3. **Level 3 — Deterministic Physical Artifact Scorer** ([`artifact_scorer.py`](src/univerify/artifact_scorer.py), [`artifact_verifier.py`](src/univerify/artifact_verifier.py)):
   - Grounded in `arXiv:2611.21407`. Scores code artifacts (`0.0`–`1.0`) across syntax/AST parseability (`0.30`), structural discipline/typing (`0.25`), testability/error handling (`0.25`), and zero-shortcut discipline (`0.20`). Gate threshold: `>= 0.75` (`is_sound`).
   - [`verify_execution_artifacts`](src/univerify/artifact_verifier.py) inspects on-disk workspace artifacts, protected paths, and test evidence against `TrustedExecutionContext` and `TrustedTaskExpectationSpec`.
4. **Level 4 — Isolated Test Harness Runner** ([`execution/`](src/univerify/execution/README.md), [`test_runner.py`](src/univerify/test_runner.py)):
   - Routes `pytest`, `unittest`, and Python targets strictly through [`UniExecAdapter`](src/univerify/execution/uniexec_adapter.py) into `uniexec` Bubblewrap + delegated `cgroup v2`. Direct host `subprocess.run()` fallback is unconditionally denied (`HOST_FALLBACK_DENIED`).
5. **Evidence, Attestation & Ecosystem Integrations** ([`evidence/`](src/univerify/evidence/README.md), [`integrations/`](src/univerify/integrations/README.md)):
   - Canonical SHA-256 `EvidenceManifest` (`schema_version="2.0"`), asymmetric Ed25519 `AttestationEnvelope`, POSIX-restricted `RestrictedFileKeyProvider`, `TrustKeyRegistry`, `SqliteReplayStore`, and private-key-free `IndependentAttestationVerifier`.
   - Ecosystem bridges for `unigov`, `unibus`, and `uniwatch`.

## Sub-Modules

- [`src/univerify/`](src/univerify/README.md) — Core facade, models, CLI, artifact scoring, and top-level gates
- [`src/univerify/analysis/`](src/univerify/analysis/README.md) — Four-layer lexical, parser, and semantic static analysis
- [`src/univerify/decision/`](src/univerify/decision/README.md) — Centralized `VerificationPolicy` and `DecisionEvaluator`
- [`src/univerify/evidence/`](src/univerify/evidence/README.md) — Canonical manifests, Ed25519 attestation, trust registry, and replay store
- [`src/univerify/execution/`](src/univerify/execution/README.md) — Fail-closed `UniExecAdapter` for sandboxed test execution
- [`src/univerify/formal/`](src/univerify/formal/README.md) — Typed `ProofObligation` ASTs, `Z3SolverAdapter`, and ranking termination
- [`src/univerify/integrations/`](src/univerify/integrations/README.md) — `UniGovVerificationAdapter`, `UniBusLifecyclePublisher`, `UniWatchReverificationAdapter`

## CLI Commands

Entry point `univerify = "univerify.cli:app"` ([`cli.py`](src/univerify/cli.py)):

```bash
univerify version
univerify gate <file_path> [--test <test_path>]
univerify scan-code <file_path>
univerify scan-project [project_path]
univerify score <file_path>
univerify prove-loop <max_iterations> [--step 1]
univerify prove-bounds <buffer_size> <min_index> <max_index>
univerify prove-paise <base> [--multiplier 1] [--addition 0]
univerify prove-touch <width_dp> <height_dp>
univerify prove-ledger <debits> <credits>
univerify doctor
```

## Dependencies & Verification Status

- **Runtime dependencies** ([`pyproject.toml`](pyproject.toml)): `typer>=0.12.0`, `rich>=13.7.0`, `pydantic>=2.7.0`, `z3-solver>=4.13.0`, `cryptography>=42.0.0`.
- **Test suite**: `143 passed` across [`tests/`](tests) (`pytest packages/univerify/tests`).
- **UV-C4 Production Attestation**: `15/15` acceptance criteria (`C4-AC-01`..`C4-AC-15`) verified, including `C4-AC-03` production Ed25519 key provisioning (`~/.local/share/univerify/keys/univerify_prod_ed25519.pem`, `0o700`/`0o600`, `key_id="univerify-prod-ed25519-v1"`) and `IndependentAttestationVerifier` + `SqliteReplayStore` round-trip.

## Honest Limitations

- **Kotlin/TypeScript/Java parsers**: Isolated Kotlin PSI and TypeScript AST parsing require `uniexec` Bubblewrap and provisioned `kotlin-psi` / `typescript-ast` runtimes; when unavailable, `LayeredStaticAnalyzer` marks `parser_available=False` (or returns `INCOMPLETE` if `require_parser=True`). Java has no external compiler/AST adapter wired and uses lexical rules only.
- **Loop termination**: `RankingTerminationProver` proves termination only for linear counter transition models (`R(state) >= 0`, `R(next) < R(curr)`); arbitrary Python loops that cannot be extracted return `INCOMPLETE` (never `PROVEN`).
- **Sandboxed execution**: Level 4 test execution requires Linux Bubblewrap (`bwrap`), a delegated `cgroup v2` parent, and a verified `python-pytest` runtime when running `pytest`; otherwise `TestRunner` fails closed (`INCOMPLETE`/`INVALID`) with no host fallback.
