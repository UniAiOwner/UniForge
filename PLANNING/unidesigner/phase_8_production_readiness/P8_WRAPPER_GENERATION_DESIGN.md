# P8.1 Gradle Wrapper Generation & SDK Config Design

- **Wrapper Generation (`bootstrap_gradle_wrapper`):**
  - Invokes verified host Gradle (`env.gradle_path`) with `wrapper --gradle-version 8.14.5 --no-daemon` inside the target workspace.
  - Produces authentic `gradlew` (`0o755`), `gradlew.bat`, `gradle/wrapper/gradle-wrapper.properties`, and `gradle/wrapper/gradle-wrapper.jar` without synthesizing wrapper JAR bytes.
  - Preserves existing valid wrappers untouched.
- **SDK Configuration (`ensure_local_properties`):**
  - Resolves `ANDROID_HOME` or `ANDROID_SDK_ROOT` at build-workspace time; never hardcodes developer paths into portable templates.
  - Escapes spaces, colons, and backslashes via `escape_gradle_property_path()`.
  - Rejects symlinks and preserves existing `local.properties` containing `sdk.dir=`.
