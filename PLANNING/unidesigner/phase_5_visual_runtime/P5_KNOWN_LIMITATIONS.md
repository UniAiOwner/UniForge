# P5 Known Limitations & `UNVERIFIED` Checks

1. `gradle` / `kotlinc` / `gradle-wrapper.jar` unavailable locally -> `BuildGateStatus.BUILD_BLOCKED_TOOLING`.
2. `0` physical Android devices and `0` running emulators attached (`adb devices -l` empty) -> `0` live screenshots captured.
3. Live TalkBack, `2.0x` font scaling, IME keyboard layout, process-death `SavedStateHandle`, `FLAG_SECURE` screenshot blocking, and frame-timing Macrobenchmark remain `UNVERIFIED`.
