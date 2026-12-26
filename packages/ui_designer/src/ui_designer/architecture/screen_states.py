"""L08: MVI & Screen State Compiler (`WS-09`)."""

from __future__ import annotations

from typing import List


class ScreenStateCompiler:
    """Generates immutable MVI UiState, UiEvent, reducer, and SavedStateHandle-backed StateHolder."""

    def emit_state_kotlin(
        self,
        *,
        package_name: str,
        pascal_prefix: str,
        declared_states: List[str],
        offline_enabled: bool,
    ) -> str:
        """Emit `<Prefix>State.kt` with immutable sealed UiState, UiEvent, and deterministic reducer."""
        state_variants = [
            "    @Immutable\n    data object Loading : {prefix}UiState",
            "    @Immutable\n    data class Content(val summary: String = \"\", val lastAction: String? = null) : {prefix}UiState",
            "    @Immutable\n    data class Empty(val message: String = \"No items yet\") : {prefix}UiState",
            "    @Immutable\n    data class Error(val message: String, val recoverable: Boolean = true) : {prefix}UiState",
        ]
        if offline_enabled or "offline" in declared_states:
            state_variants.append(
                "    @Immutable\n    data class Offline(val pendingCount: Int = 0) : {prefix}UiState"
            )
        rendered_variants = "\n\n".join(v.format(prefix=pascal_prefix) for v in state_variants)

        return "\n".join(
            [
                f"package {package_name}.state",
                "",
                "import androidx.compose.runtime.Immutable",
                "import androidx.lifecycle.SavedStateHandle",
                "import androidx.lifecycle.ViewModel",
                "import kotlinx.coroutines.flow.MutableStateFlow",
                "import kotlinx.coroutines.flow.StateFlow",
                "import kotlinx.coroutines.flow.asStateFlow",
                "",
                "@Immutable",
                f"sealed interface {pascal_prefix}UiState {{",
                rendered_variants,
                "}",
                "",
                f"sealed interface {pascal_prefix}UiEvent {{",
                f"    data object Refresh : {pascal_prefix}UiEvent",
                f"    data object Retry : {pascal_prefix}UiEvent",
                f"    data class PrimaryAction(val payload: String = \"\") : {pascal_prefix}UiEvent",
                f"    data class MarkEmpty(val reason: String = \"No records\") : {pascal_prefix}UiEvent",
                f"    data class ReportError(val message: String) : {pascal_prefix}UiEvent",
                "}",
                "",
                f"fun reduce{pascal_prefix}State(",
                f"    current: {pascal_prefix}UiState,",
                f"    event: {pascal_prefix}UiEvent,",
                f"): {pascal_prefix}UiState = when (event) {{",
                f"    {pascal_prefix}UiEvent.Refresh, {pascal_prefix}UiEvent.Retry -> {pascal_prefix}UiState.Loading",
                f"    is {pascal_prefix}UiEvent.PrimaryAction -> {pascal_prefix}UiState.Content(summary = event.payload, lastAction = \"primary\")",
                f"    is {pascal_prefix}UiEvent.MarkEmpty -> {pascal_prefix}UiState.Empty(message = event.reason)",
                f"    is {pascal_prefix}UiEvent.ReportError -> {pascal_prefix}UiState.Error(message = event.message)",
                "}",
                "",
                f"class {pascal_prefix}StateHolder(",
                "    private val savedStateHandle: SavedStateHandle = SavedStateHandle(),",
                ") : ViewModel() {",
                f"    private val _uiState = MutableStateFlow<{pascal_prefix}UiState>(",
                f"        {pascal_prefix}UiState.Content(summary = savedStateHandle.get<String>(\"summary\") ?: \"Ready\")",
                "    )",
                f"    val uiState: StateFlow<{pascal_prefix}UiState> = _uiState.asStateFlow()",
                "",
                f"    fun onEvent(event: {pascal_prefix}UiEvent) {{",
                "        val next = reduce{prefix}State(_uiState.value, event)".format(prefix=pascal_prefix),
                f"        if (next is {pascal_prefix}UiState.Content) {{",
                '            savedStateHandle["summary"] = next.summary',
                "        }",
                "        _uiState.value = next",
                "    }",
                "}",
                "",
            ]
        )
