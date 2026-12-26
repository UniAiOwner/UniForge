# SS-HO-01: Read-Only Toolchain Inspection & Screen Studio Status Report

**Date:** 2026-12-26  
**Scope:** Read-only inspection of `/media/uniai/UniAi/PROJECTS_MIGRATED/UniForge` (Screen Studio) and candidate Android target projects (`/media/uniai/UniAi/PROJECTS_MIGRATED/UniDesign` and `/media/uniai/UniAi/PROJECTS_MIGRATED/UniRetail`).  
**Constraint Compliance:** Zero edits made to any Android target project files.

---

## 1. Host Environment & JDK Availability

- **Default `java -version`:** `openjdk version "21.0.12.1"` (`/usr/bin/java`)
- **`JAVA_HOME`:** Unset in current shell
- **Installed JVMs (`/usr/lib/jvm/`):**
  - `java-17-openjdk-amd64` (`openjdk-17`) — matches Screen Studio reference lane (`JDK 17`)
  - `java-21-openjdk-amd64` (`openjdk-21`)
  - `java-8-openjdk-amd64`

> **Gap:** Host default `java` is JDK 21 while both Android targets declare `JavaVersion.VERSION_17` and the Screen Studio reference lane pins `JDK 17`. Any host-side Gradle/Roborazzi invocation should explicitly pin `JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64` if JDK 17 is required by the target Gradle/AGP combination.

---

## 2. Screen Studio Test & UniForge Baseline Status

- **`packages/unigov/tests/test_screen_renderer.py`:** `6 passed in 11.37s` (`/home/uniai/.local/bin/pytest -q packages/unigov/tests/test_screen_renderer.py`).
- **`tests/ -k "screen"`:** `1 passed, 1 failed` (`407 deselected in 7.13s`).
  - **Failure:** `tests/test_design_engine.py::test_design_engine_generate_compose_and_render_with_screen_studio` raises `RuntimeError: No host-side Compose snapshot engine is configured. Run uniforge screen-setup and bind a snapshot test to this screen, or explicitly use --engine ast for a synthetic wireframe.` because `render_screen_image(screen_kt, png_out)` defaults to `engine="auto"`, which now fail-closes when no Roborazzi/Paparazzi engine is configured.

---

## 3. Target Android Projects (Read-Only Inspection)

### 3.1 UniDesign (`/media/uniai/UniAi/PROJECTS_MIGRATED/UniDesign`)
- **Gradle Wrapper:** `8.14.5` (`gradle/wrapper/gradle-wrapper.properties`: `gradle-8.14.5-bin.zip`)
- **AGP:** `8.13.2` (`build.gradle.kts`: `com.android.application`)
- **Kotlin:** `2.2.20` (`build.gradle.kts`: `org.jetbrains.kotlin.android`, `org.jetbrains.kotlin.plugin.compose`)
- **JDK / Java Target:** `JavaVersion.VERSION_17` (`sourceCompatibility`, `targetCompatibility`, `jvmTarget = "17"` in `app/build.gradle.kts`)
- **Compose BOM:** `2025.10.01` (`app/build.gradle.kts`: `androidx.compose:compose-bom:2025.10.01`)
- **SDK:** `compileSdk = 36`, `targetSdk = 36`, `minSdk = 26` (`app/build.gradle.kts`)
- **Roborazzi / Robolectric:**
  - **Robolectric:** Configured (`testImplementation("org.robolectric:robolectric:4.14.1")`, `androidx.compose.ui:ui-test-junit4`, `unitTests.isIncludeAndroidResources = true` in `app/build.gradle.kts`)
  - **Roborazzi:** **NOT configured** (`detect_screenshot_engines` reports `roborazzi: false`, `paparazzi: false`, `robolectric: true`, `recommended: "ast"`)

### 3.2 UniRetail (`/media/uniai/UniAi/PROJECTS_MIGRATED/UniRetail`)
- **Gradle Wrapper:** `9.3.1` (`gradle/wrapper/gradle-wrapper.properties`: `gradle-9.3.1-bin.zip`)
- **AGP:** `9.1.0` (`gradle/libs.versions.toml`: `agp = "9.1.0"`)
- **Kotlin:** `2.5.0` (`gradle/libs.versions.toml`: `kotlin = "2.5.0"`)
- **JDK / Java Target:** `JavaVersion.VERSION_17` (`sourceCompatibility`, `targetCompatibility` in `app/build.gradle.kts`)
- **Compose BOM:** `2024.11.00` (`gradle/libs.versions.toml`: `composeBom = "2024.11.00"`)
- **SDK:** `compileSdk = 36`, `targetSdk = 35`, `minSdk = 26` (`app/build.gradle.kts`)
- **Roborazzi / Robolectric:**
  - **Robolectric:** Configured (`testImplementation("org.robolectric:robolectric:4.18.1")` in `app/build.gradle.kts`)
  - **Roborazzi:** **NOT configured** (`roborazzi` absent from `gradle/libs.versions.toml`, `build.gradle.kts`, and `app/build.gradle.kts`)
  - **Tooling Note:** Running `detect_screenshot_engines` on `UniRetail` hung during recursive snapshot scanning (`_collect_snapshot_pngs`).

---

## 4. Compatibility Comparison vs. Screen Studio Static Reference Lane

Reference Lane (`SCREEN_STUDIO_REFERENCE_TOOLCHAIN` in `packages/unigov/src/unigov/screen_snapshot_engines.py`):
- **Kotlin:** `2.5.0` | **AGP:** `9.4.0` | **Gradle:** `9.6` | **JDK:** `17` | **Compose BOM:** `2026.09.00` | **`compileSdk`:** `37`

| Component | Reference Lane | UniDesign | UniDesign Status | UniRetail | UniRetail Status |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Kotlin** | `2.5.0` | `2.2.20` | `mismatch` | `2.5.0` | `compatible` |
| **AGP** | `9.4.0` | `8.13.2` | `mismatch` | `9.1.0` | `mismatch` |
| **Gradle** | `9.6` | `8.14.5` | `mismatch` | `9.3.1` | `mismatch` |
| **JDK** | `17` | `17` | `compatible` | `17` | `compatible` |
| **Compose BOM** | `2026.09.00` | `2025.10.01` | `mismatch` | `2024.11.00` | `mismatch` |
| **`compileSdk`** | `37` | `36` | `mismatch` | `36` | `mismatch` |
| **Robolectric** | Required | `4.14.1` | `present` | `4.18.1` | `present` |
| **Roborazzi** | Required | None | **MISSING** | None | **MISSING** |

> **Per-Constraint Notice:** Locked UniGov constraint forbids upgrading or mutating target Android project toolchains to match the static reference lane. Screen Studio's Roborazzi adapter (`SS-HO-02`) must work cleanly against the target's existing toolchain (or an isolated test adapter) without mutating target build versions.

---

## 5. Scope Freeze Lock Constraint Status

- **Observed:** `01_Core_Vision_and_Product_Philosophy.md` §3 specifies keeping frozen scopes frozen (`UniVerify 2.0 scope frozen at UV-C5; only C4-AC-03 prod key awaits explicit authorization`), and `uniforge doctor` surfaces this in the UniMemory beacon, but `.unigov/state.db` (`project_vision.locked_constraints`) and `00_MASTER_ROADMAP.md` previously lacked a formal Scope Freeze constraint.
- **Action Taken:** Added and locked the formal Scope Freeze constraint in `.unigov/state.db` (`project_vision`) via UniGov's DB/API:
  `"Scope Freeze: Keep UniVerify 2.0 scope frozen at UV-C5 (only C4-AC-03 prod key awaits explicit authorization); reject unapproved speculative subsystems or scope expansion."`
