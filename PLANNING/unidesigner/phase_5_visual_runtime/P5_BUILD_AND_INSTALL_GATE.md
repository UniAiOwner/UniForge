# P5 Build and Install Gate

**Module:** `src/uniforge/ui_designer/android/runtime/build.py` (`AndroidBuildGate`)  
Distinguishes `BUILD_PASS`, `BUILD_FAIL`, `BUILD_BLOCKED_TOOLING`, `BUILD_BLOCKED_ENVIRONMENT`, and `BUILD_NOT_APPLICABLE`. Current local runs on P4 `NEW` projects honestly return `BUILD_BLOCKED_TOOLING` (`gradle`/`gradle-wrapper.jar` absent).
