# `ui_designer.android.runtime`

Truthful Android runtime environment inspection, Gradle build/install gate, ADB device selection, real screenshot capture, and privacy verification (`P5`).

## Modules & Key Symbols

- [`environment.py`](environment.py): `RuntimeEnvironmentInspector`, `parse_adb_devices_output()`, `discover_gradle_executable()` — inspects Java, Gradle (enforcing `_MIN_COMPAT_GRADLE = (8, 9, 0)`), Android SDK, and `adb devices -l` output.
- [`build.py`](build.py): `AndroidBuildGate`, `escape_gradle_property_path()`, `ensure_local_properties()`, `bootstrap_gradle_wrapper()` — executes Gradle build/test/install gates and generates machine-local `local.properties` safely (refusing symlinks).
- [`device.py`](device.py): `select_target_device(env, target_serial=None)` — deterministically selects an authorized ready device (`state == "device"`); fails closed if zero devices are ready or multiple devices are connected without an explicit `--device` serial.
- [`screenshot.py`](screenshot.py): `ScreenshotCaptureEngine` — captures real PNGs via `adb -s <serial> exec-out screencap -p` and validates the PNG header (`\x89PNG\r\n\x1a\n`).
- [`privacy.py`](privacy.py): `PrivacyAndPermissionVerifier` — inspects `AndroidManifest.xml` and `.kt` sources for `FLAG_SECURE` compliance and least-privilege `CAMERA` permission alignment with `L11`.

## Invariants & Honest Limitations

- **Zero Mock Captures**: `ScreenshotCaptureEngine` never generates synthetic or placeholder screenshots; if `adb` fails or the device is not ready, it raises `RuntimeError`.
- **FLAG_SECURE Static vs. Runtime**: `PrivacyAndPermissionVerifier` checks static presence of `FLAG_SECURE` and marks `runtime_status` as `UNVERIFIED` because live `FLAG_SECURE` pixel blocking cannot be verified without on-device instrumentation.
- **Host Requirements**: Live verification requires `java`, compatible `gradle` / `./gradlew`, `ANDROID_HOME` or `ANDROID_SDK_ROOT`, and an authorized ADB device or running emulator.
