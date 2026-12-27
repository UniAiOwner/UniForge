package dev.uniforge.uniui.components

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.sizeIn
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import dev.uniforge.uniui.tokens.LocalUniStyle
import dev.uniforge.uniui.tokens.UniCompositionMode

sealed interface UniUiState<out T> {
    data object Loading : UniUiState<Nothing>
    data class Content<T>(val data: T) : UniUiState<T>
    data class Empty(val message: String) : UniUiState<Nothing>
    data class Error(val message: String) : UniUiState<Nothing>
    data class Offline(val queuedCount: Int) : UniUiState<Nothing>
}

@Immutable
data class UniSlotSpec(
    val id: String,
    val spanWeight: Float = 1f,
    val priority: Int = 0,
    val content: @Composable () -> Unit,
)

@Composable
fun UniButton(
    label: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    val style = LocalUniStyle.current
    val minDp = style.surfacePhysics.minTouchTargetDp.coerceAtLeast(48).dp
    Button(
        onClick = onClick,
        enabled = enabled,
        modifier = modifier.sizeIn(minWidth = minDp, minHeight = minDp),
    ) {
        Text(text = label, maxLines = 1, overflow = TextOverflow.Ellipsis)
    }
}

/** Law ACC-001 compliant integer-paise monetary display with tabular numerals. */
@Composable
fun UniMoneyText(
    paise: Long,
    modifier: Modifier = Modifier,
    style: TextStyle = MaterialTheme.typography.titleMedium,
) {
    val absPaise = kotlin.math.abs(paise)
    val rupees = absPaise / 100L
    val rem = absPaise % 100L
    val sign = if (paise < 0L) "-" else ""
    val formatted = "$sign₹$rupees.${rem.toString().padStart(2, '0')}"
    Text(
        text = formatted,
        modifier = modifier,
        maxLines = 1,
        overflow = TextOverflow.Ellipsis,
        style = style.copy(fontFeatureSettings = "tnum"),
    )
}

/** Anti-starvation horizontal row item enforcing Modifier.weight(1f, fill = false). */
@Composable
fun UniRowBudgetItem(
    title: String,
    trailing: @Composable () -> Unit,
    modifier: Modifier = Modifier,
) {
    Row(
        modifier = modifier.fillMaxWidth().padding(vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text(
            text = title,
            modifier = Modifier.weight(1f, fill = false),
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
        trailing()
    }
}

@Composable
fun <T> UniStateView(
    state: UniUiState<T>,
    onRetry: () -> Unit,
    modifier: Modifier = Modifier,
    content: @Composable (T) -> Unit,
) {
    Box(modifier = modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
        when (state) {
            is UniUiState.Loading -> CircularProgressIndicator()
            is UniUiState.Empty -> Text(text = state.message)
            is UniUiState.Error -> Column(horizontalAlignment = Alignment.CenterHorizontally) {
                Text(text = state.message)
                UniButton(label = "Retry", onClick = onRetry)
            }
            is UniUiState.Offline -> Text(text = "Offline (${state.queuedCount} queued)")
            is UniUiState.Content -> content(state.data)
        }
    }
}

/** Declarative slot container reflowing across single_column, bento_grid, and pos_split with zero screen rewrites. */
@Composable
fun UniAdaptiveContainer(
    slots: List<UniSlotSpec>,
    modifier: Modifier = Modifier,
) {
    val style = LocalUniStyle.current
    val ordered = slots.sortedBy { it.priority }
    when (style.compositionMode) {
        UniCompositionMode.SINGLE_COLUMN, UniCompositionMode.DENSE_TABLE -> {
            Column(modifier = modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                ordered.forEach { slot -> slot.content() }
            }
        }
        UniCompositionMode.BENTO_GRID, UniCompositionMode.POS_SPLIT, UniCompositionMode.MASTER_DETAIL -> {
            Row(modifier = modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                ordered.forEach { slot ->
                    Surface(modifier = Modifier.weight(slot.spanWeight.coerceAtLeast(0.5f))) {
                        slot.content()
                    }
                }
            }
        }
    }
}
