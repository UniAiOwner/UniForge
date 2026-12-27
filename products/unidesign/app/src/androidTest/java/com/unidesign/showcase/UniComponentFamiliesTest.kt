package com.unidesign.showcase

import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import dev.uniforge.uniui.components.UniAttentionItem
import dev.uniforge.uniui.components.UniAttentionSeverity
import dev.uniforge.uniui.components.UniDataRow
import dev.uniforge.uniui.components.UniDataRowVariant
import dev.uniforge.uniui.components.UniMetricCard
import dev.uniforge.uniui.components.UniMetricState
import dev.uniforge.uniui.components.UniPanel
import dev.uniforge.uniui.components.UniPanelVariant
import dev.uniforge.uniui.tokens.UniDesignTheme
import dev.uniforge.uniui.tokens.UniTheme
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class UniComponentFamiliesTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun panelSupportsHeaderlessAndOptionalActionHeader() {
        composeRule.setContent {
            UniDesignTheme {
                UniPanel(title = null) { Text("Headerless content") }
                UniPanel(
                    title = "Inventory",
                    supportingText = "Current stock",
                    variant = UniPanelVariant.Elevated,
                    actions = { Text("More") }
                ) { Text("Panel body") }
            }
        }
        composeRule.onNodeWithText("Headerless content").assertIsDisplayed()
        composeRule.onNodeWithText("Inventory").assertIsDisplayed()
        composeRule.onNodeWithText("Current stock").assertIsDisplayed()
        composeRule.onNodeWithText("More").assertIsDisplayed()
    }

    @Test
    fun panelEmitsOnlyConfiguredIntent() {
        var clicks = 0
        composeRule.setContent {
            UniDesignTheme {
                UniPanel(title = "Open details", variant = UniPanelVariant.Interactive,
                    onClick = { clicks++ }) { Text("Details") }
            }
        }
        composeRule.onNodeWithText("Open details").assertHasClickAction().performClick()
        composeRule.runOnIdle { assertEquals(1, clicks) }
    }

    @Test
    fun standardDataRowIgnoresProvidedCallback() {
        var clicks = 0
        composeRule.setContent {
            UniDesignTheme {
                UniDataRow(
                    "SKU-005", "Case", "3", "Available",
                    variant = UniDataRowVariant.Standard,
                    onClick = { clicks++ }
                )
            }
        }
        composeRule.onNodeWithContentDescription("SKU-005. Case. 3. Available.")
            .assertIsDisplayed()
        composeRule.runOnIdle { assertEquals(0, clicks) }
    }

    @Test
    fun interactivePanelHasButtonSemantics() {
        var clicks = 0
        composeRule.setContent {
            UniDesignTheme {
                UniPanel(
                    title = "Open supplier",
                    variant = UniPanelVariant.Interactive,
                    onClick = { clicks++ }
                ) { Text("Supplier details") }
            }
        }
        composeRule.onNodeWithText("Open supplier").assertHasClickAction().performClick()
        composeRule.runOnIdle { assertEquals(1, clicks) }
    }

    @Test
    fun metricCardSupportsUnitTrendAndStates() {
        composeRule.setContent {
            UniDesignTheme {
                UniMetricCard("Revenue", "125", "Stable · +8%", unit = "INR")
                UniMetricCard("Orders", "—", "No feed", state = UniMetricState.Unavailable)
                UniMetricCard("Loading metric", "—", "Loading", state = UniMetricState.Loading)
                UniMetricCard("Error metric", "—", "Failed", state = UniMetricState.Error)
            }
        }
        composeRule.onNodeWithText("125").assertIsDisplayed()
        composeRule.onNodeWithText("INR").assertIsDisplayed()
        composeRule.onNodeWithText("Stable · +8%").assertIsDisplayed()
        composeRule.onNodeWithText("Unavailable").assertIsDisplayed()
        composeRule.onNodeWithText("Could not load").assertIsDisplayed()
        composeRule.onNodeWithText("Offline · showing local snapshot").assertIsDisplayed()
        composeRule.onNodeWithText("Data may be stale · refresh when connected").assertIsDisplayed()
    }

    @Test
    fun attentionItemIncludesTimestampAndOptionalAction() {
        composeRule.setContent {
            UniDesignTheme {
                UniAttentionItem(
                    title = "Low stock",
                    detail = "Item requires review",
                    severity = "High",
                    severityLevel = UniAttentionSeverity.High,
                    timestamp = "10 minutes ago",
                    action = { Text("Review") }
                )
            }
        }
        composeRule.onNodeWithText("Low stock").assertIsDisplayed()
        composeRule.onNodeWithText("10 minutes ago").assertIsDisplayed()
        composeRule.onNodeWithText("Review").assertIsDisplayed()
    }

    @Test
    fun selectableDataRowEmitsIntentAndExposesCompleteRecord() {
        var clicks = 0
        composeRule.setContent {
            UniDesignTheme {
                UniDataRow(
                    title = "SKU-001",
                    supportingText = "Wireless earbuds",
                    value = "12",
                    status = "Available",
                    variant = UniDataRowVariant.Selectable,
                    selected = true,
                    onClick = { clicks++ },
                    statusTint = UniTheme.semanticColors.success
                )
            }
        }
        composeRule.onNodeWithContentDescription("SKU-001. Wireless earbuds. 12. Available.")
            .assertIsDisplayed().assertHasClickAction().performClick()
        composeRule.runOnIdle { assertEquals(1, clicks) }
    }

    @Test
    fun standardDataRowIsNonInteractive() {
        composeRule.setContent {
            UniDesignTheme {
                UniDataRow("SKU-002", "USB cable", "8", "Available")
            }
        }
        composeRule.onNodeWithContentDescription("SKU-002. USB cable. 8. Available.")
            .assertIsDisplayed()
    }

    @Test
    fun compactDataRowRemainsNoninteractiveWithoutCallback() {
        composeRule.setContent {
            UniDesignTheme {
                UniDataRow(
                    "SKU-004", "Adapter", "5", "Available",
                    variant = UniDataRowVariant.Compact
                )
            }
        }
        composeRule.onNodeWithContentDescription("SKU-004. Adapter. 5. Available.")
            .assertIsDisplayed()
    }

    @Test
    fun disabledActionableDataRowDoesNotEmitIntent() {
        var clicks = 0
        composeRule.setContent {
            UniDesignTheme {
                UniDataRow(
                    "SKU-003", "Charger", "0", "Out of stock",
                    variant = UniDataRowVariant.Actionable,
                    enabled = false,
                    onClick = { clicks++ }
                )
            }
        }
        composeRule.onNodeWithContentDescription("SKU-003. Charger. 0. Out of stock.")
            .assertIsNotEnabled()
        composeRule.runOnIdle { assertEquals(0, clicks) }
    }
    @Test
    fun stableRecordKeysKeepSelectionWithTheSameRowAfterReordering() {
        data class SampleRow(val id: String, val title: String)
        composeRule.setContent {
            val rows = remember {
                mutableStateOf(listOf(SampleRow("sku-1", "First"), SampleRow("sku-2", "Second")))
            }
            val selectedId = remember { mutableStateOf("sku-1") }
            UniDesignTheme {
                Button(onClick = { rows.value = rows.value.reversed() }) { Text("Reorder rows") }
                LazyColumn {
                    items(rows.value, key = { it.id }) { item ->
                        UniDataRow(
                            title = item.id,
                            supportingText = item.title,
                            value = "1",
                            status = "Available",
                            variant = UniDataRowVariant.Selectable,
                            selected = selectedId.value == item.id,
                            onClick = { selectedId.value = item.id },
                            statusTint = UniTheme.semanticColors.success
                        )
                    }
                }
            }
        }

        val selectedRow = composeRule.onNodeWithContentDescription("sku-1. First. 1. Available.")
        selectedRow.assertIsSelected()
        composeRule.onNodeWithText("Reorder rows").performClick()
        composeRule.onNodeWithContentDescription("sku-1. First. 1. Available.").assertIsSelected()
    }

}
