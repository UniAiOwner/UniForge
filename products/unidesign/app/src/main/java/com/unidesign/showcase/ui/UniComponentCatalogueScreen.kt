package com.unidesign.showcase.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import com.unidesign.showcase.ui.components.UniActionButton
import com.unidesign.showcase.ui.components.UniActionVariant
import com.unidesign.showcase.ui.components.UniComponentCatalog
import com.unidesign.showcase.ui.components.UniAttentionItem
import com.unidesign.showcase.ui.components.UniAttentionSeverity
import com.unidesign.showcase.ui.components.UniDataRow
import com.unidesign.showcase.ui.components.UniDataRowVariant
import com.unidesign.showcase.ui.components.UniIconActionButton
import com.unidesign.showcase.ui.components.UniMetricCard
import com.unidesign.showcase.ui.components.UniMetricState
import com.unidesign.showcase.ui.components.UniMetricTrend
import com.unidesign.showcase.ui.components.UniPanel
import com.unidesign.showcase.ui.components.UniPanelVariant
import com.unidesign.showcase.ui.components.UniSemanticTone
import com.unidesign.showcase.ui.components.UniStatusBadge
import com.unidesign.showcase.ui.components.UniSuggestedContentNotice

/** Interactive component catalogue. All values and interactions are local demonstration state. */
@Composable
fun UniComponentCatalogueScreen(modifier: Modifier = Modifier) {
    var actionCount by remember { mutableIntStateOf(0) }
    var selectedRow by remember { mutableStateOf("sku-001") }
    var panelExpanded by remember { mutableStateOf(false) }

    Column(
        modifier = modifier.verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(20.dp)
    ) {
        Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text("Core component catalogue", style = MaterialTheme.typography.headlineMedium,
                fontWeight = FontWeight.Bold)
            Text("Interactive reference · local state only · no business records or transactions",
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text("Catalog ${UniComponentCatalog.CATALOG_VERSION} · ${UniComponentCatalog.definitions.size} registered components",
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant)
        }

        UniPanel(title = "Action buttons", supportingText = "Four labelled variants and an accessible icon action") {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                UniActionButton("Primary action", { actionCount++ }, variant = UniActionVariant.Primary)
                UniActionButton("Secondary action", { actionCount++ }, variant = UniActionVariant.Secondary)
                UniActionButton("Tertiary action", { actionCount++ }, variant = UniActionVariant.Tertiary)
                UniActionButton("Destructive action", { actionCount++ }, variant = UniActionVariant.Destructive)
                Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                    UniIconActionButton("Increment action count", { actionCount++ }, icon = {
                        Text("+", style = MaterialTheme.typography.titleLarge)
                    })
                    Text("Intent count: $actionCount", style = MaterialTheme.typography.bodyMedium)
                }
            }
        }

        UniPanel(title = "Semantic status", supportingText = "Text labels remain explicit; color is supplementary") {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                UniStatusBadge("Success", tone = UniSemanticTone.Success)
                UniStatusBadge("Warning", tone = UniSemanticTone.Warning)
                UniStatusBadge("Danger", tone = UniSemanticTone.Danger)
                UniStatusBadge("Information", tone = UniSemanticTone.Info)
                UniStatusBadge("Neutral (default)")
            }
        }

        UniPanel(
            title = "Panel variants",
            supportingText = "Optional header, actions and interactive intent",
            variant = UniPanelVariant.Elevated,
            actions = { UniActionButton(if (panelExpanded) "Collapse" else "Expand", { panelExpanded = !panelExpanded }, variant = UniActionVariant.Tertiary) }
        ) {
            Text(if (panelExpanded) "Expanded local demonstration content." else "Panel body content.",
                style = MaterialTheme.typography.bodyMedium)
        }

        BoxWithConstraints(Modifier.fillMaxWidth()) {
            if (maxWidth >= 600.dp) {
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    Column(Modifier.weight(1f)) {
                        UniMetricCard(
                            label = "Orders", value = "1,284", supporting = "Reference",
                            unit = "orders", trend = UniMetricTrend("+8.2%", true, "Up 8.2 percent")
                        )
                    }
                    Column(Modifier.weight(1f)) {
                        UniMetricCard(
                            label = "Pending", value = "—", supporting = "No feed",
                            state = UniMetricState.Empty
                        )
                    }
                }
            } else {
                Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    UniMetricCard(
                        label = "Orders", value = "1,284", supporting = "Reference",
                        unit = "orders", trend = UniMetricTrend("+8.2%", true, "Up 8.2 percent")
                    )
                    UniMetricCard(
                        label = "Pending", value = "—", supporting = "No feed",
                        state = UniMetricState.Empty
                    )
                }
            }
        }

        UniPanel(title = "Attention and priority", supportingText = "Severity, timestamp and optional action") {
            UniAttentionItem(
                "Reorder review",
                "Three sample items are below threshold.",
                "High",
                severityLevel = UniAttentionSeverity.High,
                timestamp = "Updated just now",
                action = { UniActionButton("Review", { actionCount++ }, variant = UniActionVariant.Tertiary) }
            )
        }

        UniPanel(title = "Selectable data rows", supportingText = "Selection is presentation-only") {
            UniDataRow(
                "SKU-001", "Wireless earbuds", "12", "Available",
                variant = UniDataRowVariant.Selectable,
                selected = selectedRow == "sku-001",
                onClick = { selectedRow = "sku-001" },
                statusTone = UniSemanticTone.Success
            )
            UniDataRow(
                "SKU-002", "USB-C cable", "4", "Low stock",
                variant = UniDataRowVariant.Selectable,
                selected = selectedRow == "sku-002",
                onClick = { selectedRow = "sku-002" },
                statusTone = UniSemanticTone.Warning
            )
        }

        UniPanel(title = "Suggested content provenance", supportingText = "Generated guidance is never presented as an authoritative record") {
            UniSuggestedContentNotice()
            Text("Sample suggestion: review fast-moving products before replenishment.",
                style = MaterialTheme.typography.bodyMedium)
        }

        UniPanel(title = "Headerless panel") {
            Text("A panel can group content without an artificial title.", style = MaterialTheme.typography.bodyMedium)
        }
    }
}


@Preview(showBackground = true, name = "UniDesign component catalogue")
@Composable
private fun UniComponentCataloguePreview() {
    com.unidesign.showcase.ui.theme.UniDesignTheme {
        UniComponentCatalogueScreen(Modifier.padding(16.dp))
    }
}
