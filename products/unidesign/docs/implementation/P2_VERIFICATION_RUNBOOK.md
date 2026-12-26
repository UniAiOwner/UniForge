# UniDesign P2 Verification Runbook

## Current project toolchain

- Android Gradle Plugin: `8.13.2`
- Kotlin Android and Compose plugin: `2.2.20`
- Compile/target SDK: `36`
- Java source/target and Kotlin JVM target: `17`
- Compose BOM: `2025.10.01`
- Gradle wrapper: `8.14.5` (added locally on 2026-12-23 and verified with the project's AGP `8.13.2`; wrapper uses the standard distribution URL). This is a deliberate wrapper addition, not a change to AGP/Kotlin/Compose versions.
- Android SDK command-line tooling emits an SDK XML schema warning (tool understands up to schema 3; installed metadata reports schema 4). Build/test tasks may still succeed, but this host tooling mismatch should be recorded until SDK command-line tools are aligned.

## Verification commands

Run from the UniDesign repository root:

```bash
./gradlew --version
python3 tools/validate_design_tokens.py
./gradlew :app:assembleDebug
./gradlew :app:testDebugUnitTest
./gradlew :app:compileDebugAndroidTestKotlin
./gradlew :app:connectedDebugAndroidTest
```

The first three Gradle tasks are host/build checks. `connectedDebugAndroidTest` requires an attached, authorized Android device or a working emulator. Run each task separately when diagnosing failures; retain full output and exit code.

## Evidence to retain

- Exact `git rev-parse HEAD` and `git status --short` before and after the run.
- JDK version, Android SDK platform/build-tools, Gradle wrapper version, device model/API level and connection mode.
- Token validator output.
- Gradle console logs and generated XML/HTML test reports under `app/build/reports/` and `app/build/test-results/`.
- APK path/hash for the build under review.
- Device screenshots for compact, medium and expanded layouts, with screen size, density, font scale, locale, theme and orientation recorded.
- Accessibility review notes (TalkBack, keyboard/Switch Access, focus, large text, RTL and touch targets).

## Evidence boundaries

- Authored tests are not executed-test evidence.
- JVM tests do not prove Compose runtime rendering, responsive layout, TalkBack or device behavior.
- Android-test compilation does not prove instrumentation passed.
- A successful APK build does not prove visual similarity. Keep reference and rendered screenshots and a region-by-region review.
- Do not mark manual checks passed unless performed and recorded. If a device/environment is unavailable, mark the check blocked/deferred with owner and reason.
- Do not update screenshot goldens automatically to make a failing visual check pass.

## Current limitations

- The offline instrumented-device attempt failed before test execution because `jsr305-2.0.2.jar` was not cached. Online dependency resolution succeeded, but the full device run then failed: **40 of 45 cases reported “No compose hierarchies found in the app.”** A focused retry with an explicit debug-only test activity reproduced the hierarchy error. Treat this as an instrumentation host blocker; it is not a UI pass.
- The attached physical device observed for this run is RMX3998, Android 16/API 36, 1080×2400 at 480 dpi (360×800 dp), font scale 1.0. A debug APK launch and screenshot capture succeeded; it is runtime smoke evidence, not a visual comparison result.
- Screenshot regression tooling and baselines must be selected and added as an explicit, separately reviewed P2.7 task.
