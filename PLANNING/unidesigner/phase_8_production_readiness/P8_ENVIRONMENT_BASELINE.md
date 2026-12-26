# P8.0 Environment Baseline Report (Observed Empirically)

## 1. Host Toolchain Matrix
| Component | Observed Value / Path | Status |
| :--- | :--- | :--- |
| JDK | `openjdk version "21.0.12.1" 2026-08-18` | **AVAILABLE** |
| Android SDK | `/home/uniai/Android/Sdk` | **AVAILABLE** |
| SDK Platforms | `android-33`, `android-34`, `android-35`, `android-36` | **AVAILABLE** |
| SDK Build-Tools | `33.0.1`, `34.0.0`, `35.0.0`, `36.0.0`, `36.1.0`, `37.0.0` | **AVAILABLE** |
| ADB | `/home/uniai/Android/Sdk/platform-tools/adb` (`1.0.41`) | **AVAILABLE** |
| Emulator Binary | Installed in Android SDK | **AVAILABLE** |
| `gradle` on `$PATH` | Not found (`gradle_available: false`) | **UNAVAILABLE ON PATH** |
| Cached Gradle Dists | `~/.gradle/wrapper/dists/gradle-{8.4,8.10.2,8.14.2,8.14.5,9.1.0,9.3.1,9.4.0,9.6.1}-bin` | **CACHED ON DISK** |
| `kotlinc` on `$PATH` | Not found (`kotlinc_available: false`) | **UNAVAILABLE ON PATH** (handled by AGP Kotlin plugin in Gradle) |

## 2. Connected Physical Device Report (`adb devices -l`)
- **Serial:** `XGQ8JFZXEITGJ7IB` (`state=device`, `is_emulator=false`)
- **Model / Product:** `RMX3998` (`RMX3998IN`, `realme`)
- **Android OS / API:** Android `16`, API `36`
- **Build Fingerprint:** `realme/RMX3998IN/RE5C94L1:16/BP2A.250605.015/U.R4T2.3fb06c0-18e343f-19af484:user/release-keys`
- **Display:** `1080x2400`, `480 dpi`

## 3. Dependency DAG Confirmation
- `check_dependency_dag()`: `Strict acyclic DAG verified across 9 packages (0 cycles)`.
