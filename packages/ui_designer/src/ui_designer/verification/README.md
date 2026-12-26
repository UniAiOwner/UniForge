# `ui_designer.verification`

Static 14-layer audit (`P2`), static accessibility analysis, Konsist Kotlin architecture test generation, and P5 runtime verification planning, orchestration, and reporting.

## Modules & Key Symbols

- [`layer_audit.py`](layer_audit.py), [`layer_audit_corpus.py`](layer_audit_corpus.py), [`layer_audit_evaluators.py`](layer_audit_evaluators.py): `LayerAuditEngine` (inherits `LayerEvaluatorsMixin`), `_SourceCorpus` — deterministic `L01`–`L14` static audit over supported source files with SHA-256 tree hashing.
- [`accessibility.py`](accessibility.py): `AccessibilityStaticAnalyzer` — static WCAG 2.2 contrast, Compose `semantics`, `48dp` touch target, RTL, and typography checks.
- [`konsist_gen.py`](konsist_gen.py): `generate_konsist_architecture_test()` — generates Kotlin Konsist architecture test suites.
- [`models.py`](models.py): P5 contracts (`BuildGateStatus`, `VisualComparisonStatus`, `AccessibilityRuntimeStatus`, `AndroidDeviceInfo`, `RuntimeEnvironmentReport`, `BuildGateResult`, `RuntimeTestCase`, `RuntimeTestResult`, `ScreenshotArtifact`, `VisualComparisonResult`, `LayerEvidence`, `RuntimeVerificationPlan`, `P5VerificationReport`).
- [`plan.py`](plan.py): `RuntimeVerificationPlanner` — builds machine-readable `RuntimeVerificationPlan` instances.
- [`orchestrator.py`](orchestrator.py): `P5RuntimeOrchestrator` — integrates `RuntimeEnvironmentInspector`, `AndroidBuildGate`, `PrivacyAndPermissionVerifier`, `ScreenshotCaptureEngine`, `VisualComparisonEngine`, `LayerAuditEngine`, and `RuntimeVerificationPlanner`.
- [`report.py`](report.py): `format_p5_json()`, `format_p5_markdown()`.

## Invariants & Honest Limitations

- **Strict Static/Runtime Separation**: `LayerAuditEngine` and `AccessibilityStaticAnalyzer` evaluate source code statically and leave runtime status as `UNVERIFIED` until P5 runtime evidence is collected.
- **Host-Dependent Runtime Gates**: `P5RuntimeOrchestrator` reports `BLOCKED` or `UNVERIFIED` when Gradle, Android SDK, or an authorized ADB device is missing.
