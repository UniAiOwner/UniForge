# P4 MVI & Screen State Compiler (`WS-09`)

**Module:** `src/uniforge/ui_designer/architecture/screen_states.py` (`ScreenStateCompiler`)  
Emits `@Immutable` sealed `UiState`, sealed `UiEvent`, pure deterministic `reduce*State()`, and `SavedStateHandle`-backed `ViewModel` (`StateFlow`).
