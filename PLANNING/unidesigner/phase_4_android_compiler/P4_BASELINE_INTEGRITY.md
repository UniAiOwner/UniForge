# P4 Baseline Integrity & Android Environment Audit (`WS-01`)

- **Branch / Commit:** `master` (`v2/master`) at `924e8f3`
- **Baseline Tests:** `python -m pytest tests/test_design_engine.py tests/ui_designer/ tests/test_genesis.py tests/test_cli_smoke.py -q` -> **69 passed in 5.08s** (`57` in `tests/ui_designer/`)
- **Dependency DAG:** `check_dependency_dag()` -> **Strict acyclic DAG verified across 9 packages (0 cycles)**
- **Android Environment (`AndroidEngine().detect_toolchain()`):**
  - `java_home`: `/usr/lib/jvm/java-21-openjdk-amd64` (OpenJDK `21.0.12.1`)
  - `android_home`: `/home/uniai/Android/Sdk`
  - `adb_path`: `/home/uniai/Android/Sdk/platform-tools/adb`
  - `gradle` / `kotlinc` on PATH: **ABSENT** (`gradlew_path: null`)
  - **Implication:** Full Gradle compilation (`./gradlew :app:compileDebugKotlin`) is `UNVERIFIED` unless a project-local Gradle wrapper + cached dependencies exist.
- **Pre-Existing Edits Preserved:** `packages/unigov/src/unigov/{cli.py,sentinel.py}` untouched.
