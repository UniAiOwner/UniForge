package dev.uniforge.uniui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import dev.uniforge.uniui.tokens.LocalUniStyle
import androidx.compose.ui.semantics.paneTitle
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import dev.uniforge.uniui.tokens.UniDimensions
import dev.uniforge.uniui.tokens.UniTheme

/**
 * Part 9.1 Accessible single-selection dialog with 48dp option rows and token CTAs.
 */
@Composable
fun UniSelectionDialog(
    title: String,
    options: List<String>,
    selectedOption: String,
    onSelect: (String) -> Unit,
    onDismiss: () -> Unit,
    confirmLabel: String = "Apply",
    cancelLabel: String = "Cancel"
) {
    var pendingSelection by remember(selectedOption) { mutableStateOf(selectedOption) }

    AlertDialog(
        onDismissRequest = onDismiss,
        modifier = Modifier.testTag("uni-selection-dialog"),
        containerColor = MaterialTheme.colorScheme.surface,
        title = {
            Text(
                text = title,
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold
            )
        },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs)) {
                options.forEach { option ->
                    UniRadioButton(
                        selected = pendingSelection == option,
                        onClick = { pendingSelection = option },
                        label = option
                    )
                }
            }
        },
        confirmButton = {
            UniActionButton(
                label = confirmLabel,
                onClick = {
                    onSelect(pendingSelection)
                    onDismiss()
                },
                variant = UniActionVariant.Primary
            )
        },
        dismissButton = {
            UniActionButton(
                label = cancelLabel,
                onClick = onDismiss,
                variant = UniActionVariant.Tertiary
            )
        }
    )
}

/**
 * Part 9.3 Token-styled Dropdown Menu with 48dp menu items.
 */
@Composable
fun UniDropdownMenu(
    expanded: Boolean,
    onDismissRequest: () -> Unit,
    items: List<String>,
    selectedItem: String?,
    onSelectItem: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    DropdownMenu(
        expanded = expanded,
        onDismissRequest = onDismissRequest,
        modifier = modifier.testTag("uni-dropdown-menu"),
        containerColor = MaterialTheme.colorScheme.surface
    ) {
        items.forEach { item ->
            val isSelected = item == selectedItem
            DropdownMenuItem(
                text = {
                    Text(
                        text = if (isSelected) "✓ $item" else item,
                        style = MaterialTheme.typography.bodyMedium,
                        fontWeight = if (isSelected) FontWeight.SemiBold else FontWeight.Normal,
                        color = if (isSelected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurface
                    )
                },
                onClick = {
                    onSelectItem(item)
                    onDismissRequest()
                },
                modifier = Modifier.defaultMinSize(minHeight = 48.dp)
            )
        }
    }
}

/**
 * Part 9.2 Filter Bottom Sheet combining UniFilterChip group + Clear All / Apply actions.
 */
@OptIn(ExperimentalMaterial3Api::class, ExperimentalLayoutApi::class)
@Composable
fun UniFilterBottomSheet(
    title: String,
    filterOptions: List<String>,
    selectedFilters: Set<String>,
    onApplyFilters: (Set<String>) -> Unit,
    onDismiss: () -> Unit
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    var draftFilters by remember(selectedFilters) { mutableStateOf(selectedFilters) }

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = sheetState,
        containerColor = MaterialTheme.colorScheme.surface
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = UniDimensions.SpaceLg, vertical = UniDimensions.SpaceMd)
                .testTag("uni-filter-bottom-sheet")
                .semantics { paneTitle = title },
            verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)
        ) {
            Text(
                text = title,
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
                color = MaterialTheme.colorScheme.onSurface
            )
            FlowRow(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
            ) {
                filterOptions.forEach { option ->
                    val active = option in draftFilters
                    UniFilterChip(
                        label = option,
                        selected = active,
                        onClick = {
                            draftFilters = if (active) draftFilters - option else draftFilters + option
                        }
                    )
                }
            }
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                verticalAlignment = Alignment.CenterVertically
            ) {
                UniActionButton(
                    label = "Clear all",
                    onClick = { draftFilters = emptySet() },
                    variant = UniActionVariant.Secondary,
                    modifier = Modifier.weight(1f)
                )
                UniActionButton(
                    label = "Apply (${draftFilters.size})",
                    onClick = {
                        onApplyFilters(draftFilters)
                        onDismiss()
                    },
                    variant = UniActionVariant.Primary,
                    modifier = Modifier.weight(1f)
                )
            }
        }
    }
}

/**
 * Part 9.3 / 6.7 Tooltip callout banner for contextual hints.
 */
@Composable
fun UniTooltipCallout(
    text: String,
    modifier: Modifier = Modifier
) {
    val style = LocalUniStyle.current
    val semantic = UniTheme.semanticColors
    Surface(
        modifier = modifier.testTag("uni-tooltip-callout"),
        shape = RoundedCornerShape(style.surfacePhysics.cardRadiusDp.coerceAtLeast(0).dp),
        color = semantic.indigoSoft,
        border = BorderStroke(1.dp, style.colors.primary.copy(alpha = 0.35f))
    ) {
        Box(modifier = Modifier.padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceSm)) {
            Text(
                text = text,
                style = MaterialTheme.typography.bodySmall,
                fontWeight = FontWeight.Medium,
                color = semantic.onIndigoSoft
            )
        }
    }
}
