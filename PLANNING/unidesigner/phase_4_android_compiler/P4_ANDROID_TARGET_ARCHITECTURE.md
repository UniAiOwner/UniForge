# P4 Android Target Architecture

- **Stack:** Kotlin `2.0.21`, AGP `8.7.2`, Compose BOM `2024.10.01`, Material 3, Navigation Compose `2.8.3`, MVI/UDF, `minSdk=26`, `targetSdk=35`, `compileSdk=35`.
- **Modes:** `ProjectMode.EXISTING` (source + manifest into existing module) and `ProjectMode.NEW` (adds `settings.gradle.kts`, `build.gradle.kts`, `gradle.properties`, `app/build.gradle.kts`, `strings.xml`).
