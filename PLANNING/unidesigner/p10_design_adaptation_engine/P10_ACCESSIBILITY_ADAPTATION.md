# P10.6 Accessibility Adaptation Engine

- `AccessibilityProfile` (`font_scale`, `reduced_motion`, `touch_exploration_enabled`, `high_contrast_requested`, `min_touch_target_dp`).
- When `font_scale >= 1.5`, `AdaptiveLayoutDecisionEngine` and `AdaptiveLayoutScaffold.kt` collapse multi-column layouts to prevent text clipping while `verticalScroll(rememberScrollState())` keeps all controls reachable.
- All screen headings emit `Modifier.semantics { heading() }` (`screen_generator.py`); all buttons enforce `>=48dp` bounds (`52dp` when touch exploration is enabled).
- Verified on `RMX3998`: `font_scale = 2.0` (`FONT_2X_HAS_DASHBOARD: True`, `0` crashes). Live TalkBack spoken traversal remains `UNVERIFIED`.
