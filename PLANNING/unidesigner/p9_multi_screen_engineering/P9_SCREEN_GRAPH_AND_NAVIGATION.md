# P9.2 Screen Graph & Navigation Specification

**Sources:** [screen_graph.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/src/uniforge/ui_designer/architecture/screen_graph.py), [navigation.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/src/uniforge/ui_designer/architecture/navigation.py)

- `ScreenGraphEngine.validate(contract)`: BFS reachability from `start_screen_id`, route-argument validation (`{arg}` matched against `NavigationEdgeSpec.arguments`), unknown target detection, and cycle analysis (valid bidirectional/hub cycles allowed and recorded).
- `NavigationCompiler.emit_kotlin(...)`: emits `AppNavigation.kt` with `NavHost`, `launchSingleTop = true`, `BackHandler`, and `navController.previousBackStackEntry != null`.
- All 9 UniMed screens verified reachable from `dashboard` (`unimed/dashboard`).
