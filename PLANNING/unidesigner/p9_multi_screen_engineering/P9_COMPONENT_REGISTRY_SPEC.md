# P9.4 Reusable Component Registry Specification

**Source:** [component_compiler.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/src/uniforge/ui_designer/android/component_compiler.py)

Emitted ONCE in `app/src/main/java/com/uniforge/unimed/components/` and shared across all 9 screens:
- `PrimaryButton.kt` (FILLED / TONAL variants, >=48dp touch target, accessibility `semantics`)
- `TextInput.kt`
- `SummaryCard.kt`
- `NavDestinationBar.kt`
- `SearchField.kt`
- `EntityListItem.kt`
- `StateFeedbackViews.kt` (`LoadingStateView`, `EmptyStateView`, `ErrorStateView`, `OfflineStateView`)
