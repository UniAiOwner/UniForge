# UiDesigner (`ui-designer`)

Standalone **Pillar #10** package for UniForge (`version = "2026.1.0"`, Python `>=3.11`): a deterministic 14-layer UI/UX design contract engine, W3C DTCG 2025.10 design-system compiler, Android Jetpack Compose code generator, static & runtime verifier, visual intelligence analyzer, and cross-pillar integration suite.

## Architecture Overview

`ui_designer` separates **design specification**, **token & layout compilation**, **static/runtime verification**, and **external ecosystem orchestration** into modular sub-packages under [`src/ui_designer/`](src/ui_designer/README.md):

- **Core & Contracts** ([`core`](src/ui_designer/core/README.md)): `UniUiDesigner` entrypoint, `UniDesignContract` (UDC v1.0) & `ApplicationContract` schemas, `DesignerRegistry`, and `DesignerVisualAndAutonomousMixin`.
- **Design Intelligence & System** ([`design_intelligence`](src/ui_designer/design_intelligence/README.md), [`design_system`](src/ui_designer/design_system/README.md), [`intelligence`](src/ui_designer/intelligence/README.md)): Research-backed 15 industry profiles, 40 design directions, OriginOS 7 specs, 4-tier W3C DTCG tokens, WCAG 2.2 / APCA / CIE tonal color math, perceived smoothness budgets, and E01–E06 intelligence engines.
- **Architecture & Android Compiler** ([`architecture`](src/ui_designer/architecture/README.md), [`android`](src/ui_designer/android/README.md), [`android/runtime`](src/ui_designer/android/runtime/README.md)): Canonical 14-layer registry (`L01`–`L14`), adaptive layout & screen graph validation, Slack Circuit presenter/UI generation, deterministic Kotlin/Compose IR compiler, CameraX/GS1 templates, and ADB/Gradle runtime gates.
- **Verification, Visual QA & Visual Intelligence** ([`verification`](src/ui_designer/verification/README.md), [`visual_qa`](src/ui_designer/visual_qa/README.md), [`visual_intelligence`](src/ui_designer/visual_intelligence/README.md), [`artifacts`](src/ui_designer/artifacts/README.md)): Static 14-layer audit (`LayerAuditEngine`), `AccessibilityStaticAnalyzer`, Konsist test generation, P5 runtime orchestrator, pixel-diff baseline management, Roborazzi/Playwright+axe-core adapters, and OmniParser v2 DPI-aware grounding.
- **Autonomous Engineering & Integrations** ([`autonomous`](src/ui_designer/autonomous/README.md), [`integrations`](src/ui_designer/integrations/README.md), [`integrations/adapters`](src/ui_designer/integrations/adapters/README.md)): P12 checkpoint/resume orchestrator with governance boundaries, plus 11 cross-pillar adapters with durable SQLite idempotency.

## Key Invariants & Honest Gates

1. **Static vs. Runtime Separation**: Static audits (`LayerAuditEngine`, `AccessibilityStaticAnalyzer`) never claim runtime verification—runtime status remains `UNVERIFIED` until proven by P5 (`P5RuntimeOrchestrator`) with real builds and device captures.
2. **Strict Contract Validation**: `UniDesignContract` enforces `extra="forbid"`, `MAJOR.MINOR` versioning, finite numbers, and disjoint `applicable_layers` vs. `excluded_layers` accounting across `L01`–`L14`.
3. **Host Environment Dependencies**: Live Android compilation, Gradle execution, ADB screenshots, OmniParser v2, Roborazzi, and Playwright+axe-core fail closed (`UNAVAILABLE` / `BLOCKED`) when host toolchains or devices are absent.
4. **Safe Path & Manifest Isolation**: `SafeSourceWriter` and `GovernanceController` reject path traversal, symlinks, and unmanaged file overwrites.

## Installation & CLI

Defined in [`pyproject.toml`](pyproject.toml) with console script `ui-designer = "ui_designer.cli:app"`.

```bash
PYTHONPATH=packages/ui_designer/src ui-designer status --json
```

## Running Tests

Test suite lives in [`tests/`](tests):

```bash
PYTHONPATH=packages/ui_designer/src pytest packages/ui_designer/tests -q
```
