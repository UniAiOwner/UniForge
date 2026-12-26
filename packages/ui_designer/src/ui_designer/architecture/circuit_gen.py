"""
Slack Circuit (slackhq/circuit) Presenter + Stateless Ui Generator.
Emits clean Unidirectional Data Flow (UDF) Compose Multiplatform screens
with immutable CircuitUiState, sealed CircuitUiEvent, Presenter, and 48dp-safe Ui.
"""

from __future__ import annotations

from typing import List, Tuple


def generate_circuit_screen_pair(
    package_name: str,
    screen_name: str,
    state_fields: List[Tuple[str, str]] | None = None,
) -> str:
    """Generates a Slack Circuit Screen, State, Event, Presenter, and stateless Ui composable."""
    fields = state_fields or [("isLoading", "Boolean"), ("title", "String")]
    field_lines = []
    for fname, ftype in fields:
        default_val = "false" if ftype == "Boolean" else ('""' if ftype == "String" else "0L")
        field_lines.append(f"        val {fname}: {ftype} = {default_val},")
    fields_block = "\n".join(field_lines)

    return f"""package {package_name}

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.sizeIn
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.slack.circuit.runtime.CircuitUiEvent
import com.slack.circuit.runtime.CircuitUiState
import com.slack.circuit.runtime.Navigator
import com.slack.circuit.runtime.presenter.Presenter
import com.slack.circuit.runtime.screen.Screen

data object {screen_name}Screen : Screen {{
    data class State(
{fields_block}
        val eventSink: (Event) -> Unit = {{}},
    ) : CircuitUiState

    sealed interface Event : CircuitUiEvent {{
        data object Refresh : Event
        data object Back : Event
    }}
}}

class {screen_name}Presenter(
    private val navigator: Navigator,
) : Presenter<{screen_name}Screen.State> {{
    @Composable
    override fun present(): {screen_name}Screen.State {{
        var loading by remember {{ mutableStateOf(false) }}
        return {screen_name}Screen.State(
            isLoading = loading,
        ) {{ event ->
            when (event) {{
                {screen_name}Screen.Event.Refresh -> loading = !loading
                {screen_name}Screen.Event.Back -> navigator.pop()
            }}
        }}
    }}
}}

@Composable
fun {screen_name}Ui(
    state: {screen_name}Screen.State,
    modifier: Modifier = Modifier,
) {{
    Column(
        modifier = modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {{
        Box(modifier = Modifier.sizeIn(minWidth = 48.dp, minHeight = 48.dp)) {{
            Button(onClick = {{ state.eventSink({screen_name}Screen.Event.Refresh) }}) {{
                Text(text = "Refresh")
            }}
        }}
    }}
}}
"""
