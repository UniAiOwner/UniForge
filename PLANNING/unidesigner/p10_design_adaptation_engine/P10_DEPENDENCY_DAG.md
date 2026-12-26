# P10 Dependency DAG

`DeviceEnvironmentProfile` (`architecture/device_profile.py`)
  -> `AdaptiveLayoutDecisionEngine` (`architecture/layout_decision.py`)
  -> `AdaptiveLayoutCompiler` (`architecture/adaptive_layout.py`) + `NavigationCompiler` (`architecture/navigation.py`) + `ThemeGenerator` (`android/theme_generator.py`) + `ScreenGenerator` (`android/screen_generator.py`)
  -> `AndroidComposeCompiler.compile_application` (`android/compiler.py`)
  -> `Gradle (:app:assembleDebug)` -> `RMX3998` Runtime Verification

Zero circular dependencies; all P1–P9 invariants preserved.
