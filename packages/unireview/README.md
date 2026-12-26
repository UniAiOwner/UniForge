# UniReview

Multi-dimensional code quality review, AST blast-radius analysis, approval-gated remediation, and bounded auto-fix loop engine for UniForge.

**Package metadata**: [pyproject.toml](pyproject.toml) · **Source overview**: [src/unireview/README.md](src/unireview/README.md) · **Test suite**: [tests/](tests/)

---

## Architecture & Separation of Concerns

UniReview enforces a strict separation between **Correctness** (owned by `univerify`) and **Engineering Quality** (owned by `unireview`):

1. **Static & AST Quality Scoring (`UniReviewEngine`)** — Scores source files from `1.0` to `10.0` across 10 weighted dimensions (`DIMENSION_WEIGHTS` in [models.py](src/unireview/models.py)) by combining findings from `univerify.analysis.orchestrator.LayeredStaticAnalyzer`, `univerify.artifact_scorer.DeterministicArtifactScorer`, and language-specific AST/lexical checks in [ast_auditors.py](src/unireview/ast_auditors.py).
2. **AST Blast-Radius & Unsoundness Analysis (`compute_blast_radius`)** — Builds a Python module/symbol dependency graph from `git status --porcelain` (or explicit `changed_files`), computes transitive downstream dependents and affected test files, and flags dynamic dispatch (`getattr`, `eval`, `exec`, `__import__`, `importlib.import_module`) as `UnsoundnessWarning` ([diff_blast.py](src/unireview/diff_blast.py)).
3. **Unified PR Actions (`/review` & `/improve`)** — `run_review_action` chains blast-radius scoping, `ruff` syntax/name pre-filtering (`E9,F63,F7,F82`), `SovereignTriadOrchestrator` audits (from `councils`), and `uniexec` Bubblewrap sandbox proof execution. `run_improve_action` generates a `RemediationPlan` and delegates to `remediate_and_certify` ([pr_actions.py](src/unireview/pr_actions.py)).
4. **Approval-Gated Remediation & Rollback (`remediate_and_certify`)** — Enforces an explicit `approved` gate (`AWAITING_APPROVAL` when `False`), applies only deterministic Python fixes (`LAW-000` suppression removal and `UR-DOC-001` module docstring insertion), re-reviews independently, and rolls back file contents if score regresses or optional `test_cmd` fails ([remediate.py](src/unireview/remediate.py)).
5. **Bounded Quality Loop (`QualityReviewEngine`)** — Scans repositories and runs a bounded auto-fix loop targeting a configurable `target_score` (default `9.5`), with optional hooks for `AndroidAuditor`, `RepoAuditor`, and `RepoHardener` ([quality_review.py](src/unireview/quality_review.py)).

---

## Key Invariants & Anti-Score-Gaming Caps

In `engine.py` (`_finalize_score`), overall quality scores are bounded by hard caps so high scores in minor dimensions cannot mask critical defects:

- **Syntax Failure Cap (`4.5`)**: Triggered (`SYNTAX_FAILURE_CAP_4.5`) when `parse_ok` is `False`; `correctness_logic` is also capped at `2.0`.
- **Critical Security / Law-000 Cap (`4.0`)**: Triggered (`CRITICAL_SECURITY_OR_LAW000_CAP_4.0`) on any `CRITICAL` security finding or `LAW-000` / `LAW-*` shortcut suppression (`@Suppress(`, `@SuppressLint(`, `# type: ignore`, `@ts-ignore`, `eslint-disable`).
- **High Severity Cap (`7.5`)**: Triggered (`HIGH_SEVERITY_CAP_7.5`) when any `HIGH` severity finding exists.
- **Missing Tests Cap (`8.0`)**: Applied when `effective_has_tests` is `False`.
- **Stop Recommendation**: `stop_recommended` is `True` only when `overall >= 9.5` and zero `CRITICAL` or `HIGH` findings remain.

---

## Supported Languages & Honest Limitations

- **Supported extensions (`SUPPORTED_EXTENSIONS`)**: `.py`, `.kt`, `.java`, `.ts`, `.tsx`, `.js`, `.rs`, `.rt`, `.antt`. Unsupported extensions return a `5.0` baseline report with `UNSUPPORTED_LANGUAGE`, `evidence_coverage=0.0`, and `review_confidence=0.2`.
- **AST Depth vs. Lexical Fallback**: Full AST inspection (`inspect_python_ast`) is implemented for Python (`.py`). Kotlin/Java (`.kt`, `.java`), TypeScript/JS, Rust (`.rs`), and proof/systems files (`.rt`, `.antt`) use lexical/heuristic inspection (`inspect_kotlin_source`, `inspect_systems_or_proof_source`).
- **Blast-Radius Scope**: `compute_blast_radius` only parses `.py` files and cannot statically resolve dynamic dispatch (`UnsoundnessWarning`).
- **Optional Runtime Dependencies**: In `pr_actions.py`, if `uniexec` is unavailable, `run_review_action` **fails closed** on sandbox proof (`passed=False`, `"FAIL-CLOSED: UniExec Bubblewrap sandbox unavailable."`) when `run_sandbox_proof=True`. If `ruff` is not on `PATH`, the `ruff` pre-filter returns no findings without raising. If `councils` is not importable, `councils_ok` remains `True` and `councils_certificate` is `None`.

---

## Module Map

| File | Responsibility |
| :--- | :--- |
| [src/unireview/\_\_init\_\_.py](src/unireview/__init__.py) | Public API exports |
| [src/unireview/models.py](src/unireview/models.py) | `DIMENSION_WEIGHTS`, `SUPPORTED_EXTENSIONS`, `IGNORE_DIRS`, Pydantic report models, `clamp_score` |
| [src/unireview/engine.py](src/unireview/engine.py) | `UniReviewEngine`, `_finalize_score`, `_map_univerify_findings`, repo-level `PackageUQI` aggregation |
| [src/unireview/ast_auditors.py](src/unireview/ast_auditors.py) | `extract_boundary_axioms`, `max_nesting_depth`, `collect_shortcut_findings`, `inspect_python_ast`, `inspect_kotlin_source`, `inspect_systems_or_proof_source` |
| [src/unireview/diff_blast.py](src/unireview/diff_blast.py) | `get_git_changed_files`, `compute_blast_radius`, `BlastRadiusReport`, `UnsoundnessWarning` |
| [src/unireview/pr_actions.py](src/unireview/pr_actions.py) | `run_review_action`, `run_improve_action`, `PRReviewResult`, `DeterministicFinding`, `SandboxTestProof` |
| [src/unireview/remediate.py](src/unireview/remediate.py) | `build_remediation_plan`, `remediate_and_certify`, `RemediationPlan`, `UniReviewCertificationReport` |
| [src/unireview/quality_review.py](src/unireview/quality_review.py) | `QualityReviewEngine`, `QualityReviewReport`, `ReviewLoopResult`, `ReviewIssue` |

---

## Tests

Run the package test suite from `packages/unireview`:

```bash
pytest tests/
```

Test modules in [tests/](tests/):
- [tests/test_unireview_standalone.py](tests/test_unireview_standalone.py)
- [tests/test_unireview_comprehensive.py](tests/test_unireview_comprehensive.py)
- [tests/test_unireview_v2_blast_and_actions.py](tests/test_unireview_v2_blast_and_actions.py)
- [tests/test_modular_submodules.py](tests/test_modular_submodules.py)
