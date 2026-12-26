# P8.0 Master Architecture Freeze

- **Programme ID:** `UUD-P8-MASTER-01` (`P8 — Production Readiness & Runtime Closure`)
- **Immutable Baseline Commits:**
  - P0–P5: `0b4e1533e2600e7d7191898b92ab8e135d7333a6`
  - P6–P7: `c80a58ea10146a25fb7158a682b84c95113f7633`
- **Preserved Working-Tree Entries (Untouched):**
  - `packages/unigov/src/unigov/cli.py`
  - `packages/unigov/src/unigov/sentinel.py`
  - `PLANNING/unidesigner/release_checkpoint/P0_P5_COMMIT_CERTIFICATION.md`
- **Gate Decision:** **`P8_0_ARCHITECTURE_FREEZE_PASS`**

## 1. Existing Android Project & Compiler Findings
- `UniForge` itself is a Python monorepo (`0` pre-existing `build.gradle*` or `gradlew` files in repo root).
- `AndroidComposeCompiler` (`src/uniforge/ui_designer/android/compiler.py`) + `OsShellGenerator` (`os_shell.py`) generate Android projects on demand in `ProjectMode.NEW` with `AndroidTargetConfig` defaults:
  - `agp_version = "8.7.2"`
  - `kotlin_version = "2.0.21"`
  - `compose_bom_version = "2024.10.01"`
  - `compile_sdk = 35`, `target_sdk = 35`, `min_sdk = 26`
- **Build Blockers Discovered for P8.1:**
  1. `OsShellGenerator._emit_gradle_project()` currently emits `settings.gradle.kts`, `build.gradle.kts`, `gradle.properties`, `app/build.gradle.kts`, and `strings.xml`, **without** `pluginManagement` / `dependencyResolutionManagement` repository blocks in `settings.gradle.kts` and **without** `gradlew` / `gradle/wrapper/gradle-wrapper.properties` / `gradle-wrapper.jar` (or `local.properties` pointing to `sdk.dir`).
  2. `gradle` is not on `$PATH` (so `environment.py` reports `gradle_available: false`), even though Gradle distributions (`8.10.2`, `8.14.2`, `8.14.5`, etc.) are already cached locally under `/home/uniai/.gradle/wrapper/dists/`.
  3. `AndroidBuildGate` (`android/runtime/build.py:61`) requires `gradlew` + `gradle/wrapper/gradle-wrapper.jar` OR `gradle` on `$PATH`.
