# P4 DTCG-to-Compose Token Mapping (`WS-13`)

- `theme.light.*` / `theme.dark.*` hex colors -> `Color(0xFF...)` in `Color.kt` and `lightColorScheme`/`darkColorScheme` in `Theme.kt`.
- `primitive.spacing.*` & `primitive.radius.*` -> `.dp` in `Shape.kt` (`DesignSpacing` & `Shapes`).
- `TypographySpec` -> `TextStyle` with `.sp` and `fontFeatureSettings = "tnum"` in `Type.kt`.
- `MotionSpec` -> `spring(stiffness, dampingRatio)` with `reducedMotion` guard in `Motion.kt`.
