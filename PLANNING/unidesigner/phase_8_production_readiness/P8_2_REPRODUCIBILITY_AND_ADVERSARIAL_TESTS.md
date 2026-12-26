# P8.2 Reproducibility & Adversarial Tests

- **Test File:** `tests/ui_designer/test_p8_2_compiler_to_apk.py`
- **Covered Cases:**
  1. `test_p82_unimed_confirm_dialog_uses_on_event_and_is_reproducible`: Verifies identical `input_hash` and `written_files` across repeated compilations and guards against `stateHolder.onEvent(event)` regression.
  2. `test_p82_failure_modes_missing_sdk_missing_apk_and_unsafe_paths`: Verifies missing SDK handling, missing Gradle (`BUILD_BLOCKED_TOOLING`), Gradle exit-0 without APK (`BUILD_FAIL`), and unsafe package-name rejection.
