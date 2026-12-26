# P4 Risk and Deviation Register

## 1. Deviations & Environment Realities
- **Gradle Compilation `UNVERIFIED`:** `gradle` / `kotlinc` is not installed on PATH and `ProjectMode.NEW` does not bundle a `gradle-wrapper.jar` binary, so `./gradlew :app:compileDebugKotlin` could not run locally. Per Section 28, this yields **`P4_CONDITIONAL_PASS`**.
- **Kotlin Emission Method:** Uses structured, deterministic Python emitters + `validation.py` identifier/collision/XML checks rather than adding a Java/KotlinPoet external process dependency.

## 2. Carried-Forward Risks
- **R-08 (Kotlin Compile Verification):** Generated Kotlin templates pass `AndroidEngine.check_compliance()` and P2 static audit, but await real Gradle/kotlinc compilation when a full Gradle wrapper + Android SDK cache is attached.
- **R-09 / R-10 (Runtime & Visual QA):** Deferred to **P5**.
