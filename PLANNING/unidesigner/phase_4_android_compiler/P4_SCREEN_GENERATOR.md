# P4 Screen Generator (`WS-07`)

**Module:** `src/uniforge/ui_designer/android/screen_generator.py` (`ScreenGenerator`)  
Emits per-screen `<Name>Screen.kt` + `<Name>ScreenContent` with exhaustive `when (val state = uiState)` over `Loading`, `Content`, `Empty`, `Error`, and `Offline`, `AdaptiveLayoutScaffold`, `imePadding()`, and optional `AlertDialog` confirmation.
