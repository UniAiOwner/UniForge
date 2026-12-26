# `ui_designer.visual_qa`

P5 Visual QA baseline management, deterministic pixel-level regression comparison, and Android (Roborazzi) / Web (Playwright + axe-core) runner adapters.

## Modules & Key Symbols

- [`baseline.py`](baseline.py): `VisualBaselineManager` — separates baseline capture from explicit baseline approval.
- [`comparison.py`](comparison.py): `VisualComparisonEngine` — deterministic pixel-level PNG comparison with configurable warn/fail diff ratio thresholds and optional diff image emission.
- [`runner_adapters.py`](runner_adapters.py): `RunnerState`, `VisualQARunnerProbe`, `VisualQARunResult`, `probe_roborazzi_runner()`, `probe_playwright_axe_runner()`, `generate_roborazzi_compose_test()`, `generate_playwright_axe_spec()`, `generate_composable_preview_scanner_test()`, `run_roborazzi_verify()`.

## Invariants & Honest Limitations

- **Capture vs. Approval Separation**: Newly captured screenshots are never auto-promoted to approved baselines without `VisualBaselineManager` approval.
- **Fail-Closed Runner Probes**: `probe_roborazzi_runner()` and `probe_playwright_axe_runner()` return `RunnerState.UNAVAILABLE` when `./gradlew` + Roborazzi or Playwright + axe-core are absent from the workspace/host.
