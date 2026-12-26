# `unireview` Source Package

Core implementation of the UniReview code quality, blast-radius, and remediation engine. See [../../README.md](../../README.md) for package-level overview and test commands.

## Public Exports ([`__init__.py`](__init__.py))

- **Engine & Models**: `UniReviewEngine`, `UniReviewFileReport`, `UniReviewRepoReport`, `UniReviewFinding`, `PackageUQI`, `DIMENSION_WEIGHTS`, `SUPPORTED_EXTENSIONS`, `IGNORE_DIRS`
- **Blast Radius**: `compute_blast_radius`, `get_git_changed_files`, `BlastRadiusReport`, `UnsoundnessWarning`
- **PR Actions**: `run_review_action`, `run_improve_action`, `PRReviewResult`, `DeterministicFinding`, `SandboxTestProof`
- **Remediation**: `build_remediation_plan`, `remediate_and_certify`, `RemediationAction`, `RemediationPlan`, `UniReviewCertificationReport`
- **Bounded Quality Loop**: `QualityReviewEngine`, `QualityReviewReport`, `ReviewLoopResult`, `ReviewIssue`, `AndroidAuditor`, `RepoAuditor`, `RepoHardener`

## Internal Module Breakdown

### [`models.py`](models.py)
Defines the 10-dimension weighting table (`DIMENSION_WEIGHTS`, summing to `1.0`), `SUPPORTED_EXTENSIONS`, `IGNORE_DIRS`, `clamp_score(score, low=1.0, high=10.0)`, and Pydantic v2 schemas (`UniReviewFinding`, `UniReviewFileReport`, `PackageUQI`, `UniReviewRepoReport`).

### [`engine.py`](engine.py)
`UniReviewEngine` orchestrates `univerify.analysis.orchestrator.LayeredStaticAnalyzer` and `univerify.artifact_scorer.DeterministicArtifactScorer`, applies `ast_auditors` checks, and computes capped scores via `_finalize_score`. Repository scans aggregate per-package `PackageUQI` metrics and `boundary_axioms`.

### [`ast_auditors.py`](ast_auditors.py)
- `extract_boundary_axioms`: Scans non-comment lines for unverified boundary primitives (`unsafe {`, `extern `, `ctypes.`, `subprocess.`, `shell=True`, `eval(`).
- `collect_shortcut_findings`: Detects `LAW-000` suppression markers across supported languages.
- `inspect_python_ast`: Computes `max_nesting_depth`, flags functions `> 80` lines (`UR-ARCH-001`) or nesting `> 4` (`UR-MAINT-001`), checks missing docstrings/annotations on public functions, and detects empty `except` / stub nodes.
- `inspect_kotlin_source` & `inspect_systems_or_proof_source`: Lexical/structural checks for `.kt`/`.java` and `.rs`/`.rt`/`.antt`.

### [`diff_blast.py`](diff_blast.py)
`compute_blast_radius` indexes `.py` files under `repo_root`, maps module stems and top-level public symbols, performs BFS over import/call edges to populate `affected_dependents` and `affected_tests`, and records `UnsoundnessWarning` items for dynamic dispatch (`getattr`, `eval`, `exec`, `__import__`, `importlib.import_module`).

### [`pr_actions.py`](pr_actions.py)
- `run_review_action`: Runs `compute_blast_radius`, `ruff check --select E9,F63,F7,F82`, `SovereignTriadOrchestrator.audit_target` (if `councils` is installed), and `uniexec` sandbox verification (`build_default_compat_engine`, failing closed if `uniexec` is missing).
- `run_improve_action`: Combines `UniReviewEngine.review_file`, `build_remediation_plan`, and `remediate_and_certify`.

### [`remediate.py`](remediate.py)
`build_remediation_plan` deduplicates findings into `RemediationAction` items, marking only Python `LAW-000` and `UR-DOC-001` findings as `auto_applicable=True`. `remediate_and_certify` requires `approved=True`, snapshots file SHA-256/bytes, applies `_apply_safe_python_fixes`, runs optional `test_cmd`, and rolls back on test failure or score regression.

### [`quality_review.py`](quality_review.py)
`QualityReviewEngine` scans `.py`, `.kt`, `.java`, `.ts`, `.tsx`, `.js` files, penalizes shortcut patterns, `NotImplementedError` stubs, and Python functions `> 80` lines (`CLEAN-001`), delegates optional `audit_with_triad` calls to `SovereignTriadOrchestrator`, and runs a bounded auto-fix loop until `target_score` (default `9.5`) is reached.
