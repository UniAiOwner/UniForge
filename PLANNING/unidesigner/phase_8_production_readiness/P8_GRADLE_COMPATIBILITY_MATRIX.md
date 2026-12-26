# P8.1 Gradle Compatibility Matrix

| Component | Version / Source | Verification |
| :--- | :--- | :--- |
| **JDK** | `21.0.12.1` (`/usr/lib/jvm/java-21-openjdk-amd64`) | Verified via `./gradlew --version` |
| **Gradle Wrapper** | `8.14.5` (bootstrapped from cached Gradle dist) | Verified (`>= 8.9` required by AGP 8.7.2) |
| **AGP** | `8.7.2` (`com.android.application`) | Verified in `:app:assembleDebug` |
| **Kotlin Plugin** | `2.0.21` (`org.jetbrains.kotlin.android` + `plugin.compose`) | Verified in `:app:compileDebugKotlin` |
| **Compose BOM** | `2024.10.01` | Verified in `:app:assembleDebug` |
| **Android SDK** | `/home/uniai/Android/Sdk` (`compileSdk = 35`, `targetSdk = 35`, `minSdk = 26`) | Verified (`platforms/android-35`) |
