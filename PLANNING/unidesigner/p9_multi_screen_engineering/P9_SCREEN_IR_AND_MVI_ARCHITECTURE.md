# P9.5 Screen IR & MVI Architecture

**Sources:** [screen_states.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/src/uniforge/ui_designer/architecture/screen_states.py), [screen_generator.py](file:///media/uniai/UniAi/PROJECTS_MIGRATED/UniForge/src/uniforge/ui_designer/android/screen_generator.py)

- Every screen gets its own `<Prefix>State.kt` with `@Immutable sealed interface <Prefix>UiState` (`Loading`, `Content`, `Empty`, `Error`, `Offline`), `<Prefix>UiEvent` (`Refresh`, `Retry`, `PrimaryAction`, `MarkEmpty`, `ReportError`), deterministic `reduce<Prefix>State`, and `SavedStateHandle`-backed `<Prefix>StateHolder : ViewModel()`.
- Every screen renders interactive state triggers (`Continue`, `Simulate Empty`, `Simulate Error`, `Refresh`, `Retry`) wired to `stateHolder::onEvent` and navigation buttons wired to `onNavigate(targetRoute)`.
- Demo preview rows are explicitly prefixed `Demo:` and perform zero inventory/billing mutations.
