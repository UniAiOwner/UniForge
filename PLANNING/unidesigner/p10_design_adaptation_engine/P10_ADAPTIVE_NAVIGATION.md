# P10.4 Adaptive Navigation Engine

**Source:** [navigation.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/src/uniforge/ui_designer/architecture/navigation.py)

- `AppNavigation.kt` uses `BoxWithConstraints` (`useRail = maxWidth >= 600.dp && railRoutes.size > 1`):
  - `< 600dp` (`COMPACT`): full-width `NavHost` + screen quick-navigation buttons.
  - `>= 600dp` (`MEDIUM` / `EXPANDED`): persistent `NavigationRail` alongside `NavHost` with synchronized `currentBackStackEntryAsState()`, `launchSingleTop = true`, and `BackHandler`.
- Verified live on `RMX3998`: rotating from Portrait to Landscape (`HAS_NAV_RAIL: True`) activated `NavigationRail` without resetting navigation state.
