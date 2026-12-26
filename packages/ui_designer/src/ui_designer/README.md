# `ui_designer` Package

Root Python package for **UniUiDesigner 1.0 (Pillar #10)**, exposing [`UniDesignContract`](core/contracts.py) and [`UniUiDesigner`](core/designer.py) from [`__init__.py`](__init__.py) and providing the Typer CLI in [`cli.py`](cli.py) and [`cli_ops.py`](cli_ops.py).

## CLI Entrypoints

- [`cli.py`](cli.py): Defines `ui_app` (`app`) and sub-groups `contract` and `design-system`:
  - `status` (`ui_status_cmd`)
  - `contract validate` (`contract_validate_cmd`)
  - `audit` (`ui_audit_cmd`)
  - `analyze` (`ui_analyze_cmd`)
  - `design-system generate` (`ds_generate_cmd`)
  - `learn` (`ui_learn_cmd`), `knowledge` (`ui_knowledge_cmd`), `generate` (`ui_generate_cmd`)
- [`cli_ops.py`](cli_ops.py): Defines `verify_app`, `integrations_app`, and `workflow_app` sub-groups:
  - `verify environment` (`verify_env_cmd`), `verify android` (`verify_android_cmd`), `verify visual` (`verify_visual_cmd`)
  - `integrations list|inspect|health|verify`
  - `workflow plan|execute|status|report`

## Sub-Modules

- [`android`](android/README.md) — Deterministic Kotlin/Jetpack Compose compiler, IR, templates, and safe source writer.
- [`android/runtime`](android/runtime/README.md) — Gradle build gate, ADB device selector, screenshot capture, and privacy verifier.
- [`architecture`](architecture/README.md) — Canonical 14-layer registry (`L01`–`L14`), adaptive layout, navigation, MVI states, and reversible actions.
- [`artifacts`](artifacts/README.md) — Deterministic JSON and Markdown audit report formatters.
- [`autonomous`](autonomous/README.md) — P12 autonomous application engineering orchestrator, DAG planner, and governance controller.
- [`core`](core/README.md) — `UniUiDesigner` facade, UDC v1.0 & `ApplicationContract` schemas, capability declarations, and registry.
- [`design_intelligence`](design_intelligence/README.md) — OKLCH palette generator, 15 industry profiles, 40 design directions, and OriginOS 7 specs.
- [`design_system`](design_system/README.md) — WCAG 2.2 / APCA color engine, W3C DTCG codec, 4-tier token engine, typography, components, and smoothness budgets.
- [`integrations`](integrations/README.md) — Cross-pillar contracts, error taxonomy, registry, and governed workflow orchestrator.
- [`integrations/adapters`](integrations/adapters/README.md) — 11 UniForge ecosystem pillar adapters.
- [`intelligence`](intelligence/README.md) — Plane A design intelligence engines (`E01`–`E06`).
- [`verification`](verification/README.md) — 14-layer static audit, static accessibility analyzer, Konsist generator, and P5 runtime orchestrator.
- [`visual_intelligence`](visual_intelligence/README.md) — P11 visual ingestion, structural extraction, OmniParser v2 adapter, refinement, and regression.
- [`visual_qa`](visual_qa/README.md) — Visual baseline manager, pixel-diff comparison engine, and Roborazzi / Playwright+axe-core adapters.

## Honest Limitations

- CLI verification commands (`verify android`, `verify visual`) depend on external host binaries (`java`, `gradle`/`./gradlew`, `adb`) and real device/emulator connections; missing tools report `UNVERIFIED` or exit non-zero rather than fabricating results.
