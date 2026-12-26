# `univerify` Core Package

Core package root for UniVerify (`__version__ = "2026.1.0"`). Re-exports the primary verification facade, models, and sub-engines in [`__init__.py`](__init__.py).

## Top-Level Modules

| Module | Purpose |
|---|---|
| [`__init__.py`](__init__.py) | Public API exports (`Gatekeeper`, `InvariantGuard`, `FormalZ3Prover`, `DeterministicArtifactScorer`, `TestRunner`, `ProofObligation`, `Z3SolverAdapter`, `RankingTerminationProver`, Pydantic result models) |
| [`models.py`](models.py) | Strict Pydantic models: `InvariantViolation`, `InvariantCheckResult`, `Z3ProofResult`, `ArtifactScoreResult`, `TestRunResult`, `GateResult` (with `to_readable_summary()`), `ProofStatus`, `SolverOutcome` |
| [`gatekeeper.py`](gatekeeper.py) | `Gatekeeper` orchestrator: runs Levels 1–4, builds `EvidenceManifest`, signs `AttestationEnvelope`, and delegates final status to `DecisionEvaluator` |
| [`invariants.py`](invariants.py) | `InvariantGuard` (`check_code`, `check_test_quality`) and `strip_code_comments` delegating to [`analysis/`](analysis/README.md) |
| [`z3_prover.py`](z3_prover.py) | `FormalZ3Prover` domain proofs (`prove_obligation`, `prove_loop_termination`, `prove_buffer_index_bounds`, `prove_paise_overflow_safety`, `prove_double_entry_balance`, `prove_touch_target_bounds`) |
| [`artifact_scorer.py`](artifact_scorer.py) | `DeterministicArtifactScorer` (`score_code_artifact`, threshold `>= 0.75`) |
| [`artifact_models.py`](artifact_models.py) | Models and trust constants (`TRUSTED_EXEC_PRODUCERS`, `TRUSTED_TASK_SPEC_SOURCES`, `TRUSTED_TEST_PRODUCERS`, `ArtifactVerificationBundle`, `TrustedExecutionContext`, `TrustedTaskExpectationSpec`) |
| [`artifact_checks.py`](artifact_checks.py) | Disk inspection helpers (`inspect_expected_artifacts`, `inspect_protected_paths`, `evaluate_test_evidence`) |
| [`artifact_verifier.py`](artifact_verifier.py) | `verify_execution_artifacts` and `recheck_artifact_bundle` for artifact-bound verification |
| [`test_runner.py`](test_runner.py) | `TestRunner` routing `pytest`, `unittest`, and Python scripts strictly through `UniExecAdapter` (`HOST_FALLBACK_DENIED` on arbitrary commands) |
| [`cli.py`](cli.py) | Typer + Rich CLI (`univerify`) |

## Sub-Packages

- [`analysis/`](analysis/README.md) — Layered lexical, parser, and semantic static analysis
- [`decision/`](decision/README.md) — Centralized policy and precedence evaluator
- [`evidence/`](evidence/README.md) — Canonical manifests, Ed25519 signing, trust registry, and replay protection
- [`execution/`](execution/README.md) — UniExec Bubblewrap test execution adapter
- [`formal/`](formal/README.md) — Typed proof obligations, Z3 adapter, and ranking termination
- [`integrations/`](integrations/README.md) — UniGov, UniBus, and UniWatch adapters

## Key Invariants

- **No silent host fallback**: `TestRunner.run_command` rejects arbitrary host commands with `status="INVALID"` and `failures=["HOST_FALLBACK_DENIED"]`.
- **Single decision authority**: `Gatekeeper.verify_code_with_evidence` binds artifact SHA-256 digests before and after checks and delegates terminal `PASS | FAIL | INCOMPLETE | INVALID` adjudication to `DecisionEvaluator`.
- **Required Z3 runtime**: Importing `z3_prover.py` fails immediately with `ImportError` if `z3-solver` is absent.
