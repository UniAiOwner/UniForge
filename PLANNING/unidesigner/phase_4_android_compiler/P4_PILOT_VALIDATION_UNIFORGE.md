# P4 Target App Validation: `UniForge`

- **Domain:** Developer tooling Android companion (`WORKSPACE`/`CLI` prompt overridden explicitly to `TargetPlatform.ANDROID`).
- **Generated Screens:** `WorkspaceHomeScreen.kt` / `DetailInspectorScreen.kt` (or `CliStatusScreen.kt` depending on matched domain) + MVI `*State.kt`, `AdaptiveLayoutScaffold.kt`, `MainActivity.kt` (`enableEdgeToEdge()`).
- **Verification:** `android_compliance_passed=True`, `p2_audit_runtime_status=UNVERIFIED`, `gradle_build_status=UNVERIFIED`.
