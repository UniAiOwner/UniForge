# P9.3 Shared Design System Architecture

**Sources:** [token_engine.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/src/uniforge/ui_designer/design_system/token_engine.py), [theme_generator.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/src/uniforge/ui_designer/android/theme_generator.py)

- Reuses W3C DTCG `2025.10` 4-tier token document (`primitive`, `semantic`, `component`, `theme`) with WCAG >= 4.5:1 contrast validation.
- Added `TokenEngine.validate_token_references(token_refs, dtcg_doc)` resolving `color.*`, `spacing.*` (`xs/sm/md/lg` -> `1/2/4/6`), and dotted DTCG paths; unknown token references fail closed (`ValueError`).
- Single `UniMedTheme` + `DesignSpacing` emitted once and consumed by all 9 screens.
