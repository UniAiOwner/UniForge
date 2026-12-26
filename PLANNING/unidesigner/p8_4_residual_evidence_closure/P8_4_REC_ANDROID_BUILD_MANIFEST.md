# P8.4 REC — Android Builds & Manifest Provenance

All 3 pilots built via real Gradle Wrapper `8.14.5` (`./gradlew :app:assembleDebug --no-daemon`, exit code `0`):

| Pilot | Package / App ID | Build Time | APK Size (bytes) | Full 64-Char SHA-256 | CAMERA / CameraX / ML Kit |
| :--- | :--- | :-: | :-: | :--- | :--- |
| `UniMed` | `com.uniforge.unimed` | `36.34s` | `33347754` | `7aec2e962010bd6d89eceb16f0664e77c625fa161e26f23577e1100276a07c26` | Present + CameraX 1.4.1 + ML Kit 17.3.0 |
| `UniRetail` | `com.uniforge.uniretail` | `133.48s` | `33314994` | `e94279b9e39990a3282fcff1d1d8c38d7420b6c17da836d0ba76471a36d57146` | Manifest CAMERA only; NO CameraX/ML Kit |
| `UniForge` | `com.uniforge.unforge` | `30.48s` | `9125225` | `e4614908935ff6eb962477cb25e1791dcfca5d860f0feadadda9df69429163aa` | None |

All 3 APKs installed and cold-launched cleanly on `RMX3998` (`UniRetail` `2185ms`, `UniForge` `1685ms`, `UniMed` `1902–2644ms`) with zero FATAL exceptions or ANRs.
