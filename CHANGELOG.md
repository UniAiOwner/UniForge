# Changelog

All notable verified milestones for **UniForge 2.0**.

## Unreleased (Local `master` ahead of `v2/master`)

### Added
- **UniUiDesigner P8–P12 (`src/uniforge/ui_designer/`):**
  - **P8:** Reproducible Gradle Wrapper + `:app:assembleDebug` infrastructure, 3-pilot APK builds (`UniRetail`, `UniMed`, `UniForge`), RMX3998 physical device verification, and UniMed-only CameraX + GS1 DataMatrix subsystem.
  - **P9:** `ApplicationContract`, `ScreenGraphEngine`, and 9-screen UniMed multi-screen Compose compiler.
  - **P10:** `DeviceEnvironmentProfile` and `AdaptiveLayoutDecisionEngine` (Compact/Medium/Expanded + light/dark/dynamic color).
  - **P11:** `visual_intelligence` package (safe raster/SVG ingestion, structural extraction, DTCG token mapping, quality scoring, accessibility bounds, bounded approval-gated refinement & rollback, viewport/masked regression).
  - **P12:** `autonomous` package (requirements intelligence, DAG architecture planning, idempotent isolated generation, 17-state checkpoint/resume orchestrator, governance boundaries, dual `UniMed` + fresh `UniField` APK pilot).
- **Unified Certification & Docs (`UF-UNIFIED-RELEASE-01`):** Added `UNIFORGE_SYSTEM_CERTIFICATION.md`, `docs/`, updated `README.md`, and `PLANNING/uniforge_unified_certification/`.

### Fixed
- `application_contract.py`: Accounted for `L11` in `excluded_layers` when `android.permission.CAMERA` is not declared.
- `screen_generator.py`: Fixed `onEvent(event)` emission inside `requires_confirm_dialog = True`.

## Committed Checkpoints
- `c80a58e`: `feat(ui-designer): complete P6 ecosystem integration and P7 adversarial certification`
- `0b4e153`: `feat(ui-designer): complete P0-P5 engineering milestone`
- `924e8f3`: `refactor(monorepo): eliminate suppressions and silent except blocks (Repo UQI 9.43/10)`
