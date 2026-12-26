# P10.5 Design System & Theme Adaptation

**Source:** [theme_generator.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/src/uniforge/ui_designer/android/theme_generator.py)

- `Theme.kt` supports `ThemeModePreference` (`SYSTEM`, `LIGHT`, `DARK`) and `dynamicColor: Boolean = false` (`Build.VERSION.SDK_INT >= Build.VERSION_CODES.S` -> `dynamicLightColorScheme` / `dynamicDarkColorScheme`) with deterministic fallback to WCAG-validated `LightColors` / `DarkColors`.
- Reuses DTCG `2025.10` tokens and `DesignSpacing` across all 9 screens.
- Verified on `RMX3998`: `cmd uimode night yes` rendered Dark theme cleanly (`DARK_MODE_HAS_DASHBOARD: True`, `0` crashes).
