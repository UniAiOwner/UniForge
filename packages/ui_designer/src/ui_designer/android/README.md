# `ui_designer.android`

Deterministic UDC-driven Android Jetpack Compose compiler, typed Intermediate Representation (IR), CameraX/GS1 generators, and safe file writer (`P4`). See also [`runtime`](runtime/README.md) for P5 host build and device verification.

## Modules & Key Symbols

- [`compiler.py`](compiler.py): `AndroidComposeCompiler` — compiles a `UDCBundle` + `DesignSystemSpec` (or `ApplicationContract`) into an `AndroidProjectIR` and emits `AndroidCompilationResult` via `ThemeGenerator`, `ComponentCompiler`, `NavigationCompiler`, `ScreenStateCompiler`, `AdaptiveLayoutCompiler`, `ScreenGenerator`, `OsShellGenerator`, `CameraGenerator`, `SafeSourceWriter`, and `LayerAuditEngine`.
- [`ir.py`](ir.py): Typed IR contracts (`CompilationStatus`, `ProjectMode`, `AndroidTargetConfig`, `CompilationDiagnostic`, `AndroidThemeIR`, `AndroidComponentIR`, `AndroidStateIR`, `AndroidAdaptiveLayoutIR`, `AndroidNavigationIR`, `AndroidShellIR`, `AndroidScreenIR`, `AndroidProjectIR`, `GeneratedSourceArtifact`, `AndroidCompilationResult`).
- [`theme_generator.py`](theme_generator.py): `ThemeGenerator` — converts W3C DTCG tokens into `Color.kt`, `Type.kt`, `Shape.kt`, `Motion.kt`, and `Theme.kt`.
- [`component_compiler.py`](component_compiler.py): `ComponentCompiler` — emits reusable Jetpack Compose components.
- [`screen_generator.py`](screen_generator.py): `ScreenGenerator` — emits multi-screen Jetpack Compose UI screens.
- [`os_shell.py`](os_shell.py): `OsShellGenerator` — emits Android OS shell, `AndroidManifest.xml`, and Gradle build project files.
- [`camera_generator.py`](camera_generator.py), [`camera_permission_templates.py`](camera_permission_templates.py), [`camera_scanner_template.py`](camera_scanner_template.py): `CameraGenerator`, `render_permission_fsm_kt()`, `render_gs1_parser_kt()`, `render_scanner_pane_kt()` — CameraX lifecycle, permission state machine, and deterministic GS1 DataMatrix parser templates.
- [`source_writer.py`](source_writer.py): `SafeSourceWriter` — atomically writes artifacts and tracks ownership in `generated/compiler_manifest.json`.
- [`validation.py`](validation.py): `validate_package_name()`, `to_pascal_identifier()`, `check_unique_normalized_names()`, `enforce_compiler_bounds()`, `escape_xml_text()`.
- [`toolchain_bridge.py`](toolchain_bridge.py): `AndroidToolchainProtocol`, `register_android_engine_factory()`, `get_android_engine()`, and `_StandaloneAndroidToolchainFallback`.

## Invariants & Limitations

- **Resource & Path Safety**: `enforce_compiler_bounds()` caps screens (`64`) and components (`256`); `validate_package_name()` and `to_pascal_identifier()` reject Kotlin keywords and path traversal; `SafeSourceWriter` blocks symlinks, root escapes, and unmanaged file overwrites unless `force=True`.
- **Host Toolchain Decoupling**: `AndroidComposeCompiler` generates Kotlin/Gradle sources deterministically without needing Android SDK/Gradle installed, while actual APK compilation and instrumentation tests require [`runtime`](runtime/README.md) on a host with JDK, Android SDK, and Gradle.
