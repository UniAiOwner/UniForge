# P8.1 Real Android Build Verification Evidence

- **Build Workspace:** `/tmp/p8_1_real_android_build` (`ProjectMode.NEW`, `com.uniforge.uniretail`, `27` generated files)
- **Commands Executed:**
  1. `./gradlew --version` -> Exit `0` (`Gradle 8.14.5`, `Kotlin: 2.0.21`, `Launcher JVM: 21.0.12.1`)
  2. `./gradlew :app:assembleDebug --no-daemon` -> Exit `0` (`BUILD SUCCESSFUL in 8m 15s`, `35 actionable tasks: 35 executed`)
- **Classification:** `BUILD_SUCCESS`
- **Output APK:** `/tmp/p8_1_real_android_build/app/build/outputs/apk/debug/app-debug.apk` (`8.8M`)
- **APK SHA-256:** `e4cd9598081cf17b9f20a004d0d90bbf80348d190ab1f040b4b3bb1472a7f131`
- **P4 Compiler Defects Discovered:** `0` (`:app:compileDebugKotlin` and `:app:packageDebug` succeeded cleanly).
