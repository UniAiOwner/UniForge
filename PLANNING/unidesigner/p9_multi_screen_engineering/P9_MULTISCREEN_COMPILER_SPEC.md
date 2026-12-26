# P9.6 Multi-Screen Compose Compiler Specification

**Sources:** [compiler.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/src/uniforge/ui_designer/android/compiler.py) (`AndroidComposeCompiler.compile_application`), [designer.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/src/uniforge/ui_designer/core/designer.py)

1. Validates `ScreenGraphEngine`.
2. Validates `TokenEngine.validate_token_references`.
3. Augments `DesignSystemSpec.components` with `ApplicationContract.shared_components`.
4. Synthesizes `UDCBundle` + `AndroidProjectIR`.
5. Emits theme, shared components, adaptive scaffold, 9 MVI `State.kt` ViewModels, 9 `Screen.kt` files, CameraX/GS1 (UniMed-only), `AppNavigation.kt`, and OS shell (`MainActivity.kt`, `AndroidManifest.xml`, `build.gradle.kts`).
6. Writes deterministically via `SafeSourceWriter` and runs `AndroidEngine` + `LayerAuditEngine`.
