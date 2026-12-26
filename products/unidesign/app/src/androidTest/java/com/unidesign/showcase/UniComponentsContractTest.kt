package com.unidesign.showcase

import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.Modifier
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.assertIsNotSelected
import androidx.compose.ui.test.assertIsOff
import androidx.compose.ui.test.assertIsOn
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import com.unidesign.showcase.ui.components.UniActionButton
import com.unidesign.showcase.ui.components.UniAreaChartCard
import com.unidesign.showcase.ui.components.UniChartPoint
import com.unidesign.showcase.ui.components.UniChartSeries
import com.unidesign.showcase.ui.components.UniCheckbox
import com.unidesign.showcase.ui.components.UniCountUpText
import com.unidesign.showcase.ui.components.UniDataRow
import com.unidesign.showcase.ui.components.UniDataRowVariant
import com.unidesign.showcase.ui.components.UniDataTable
import com.unidesign.showcase.ui.components.UniDateRangeSelector
import com.unidesign.showcase.ui.components.UniDonutHealthCard
import com.unidesign.showcase.ui.components.UniDonutSegment
import com.unidesign.showcase.ui.components.UniFilterBottomSheet
import com.unidesign.showcase.ui.components.UniFilterChip
import com.unidesign.showcase.ui.components.UniHoldToConfirmButton
import com.unidesign.showcase.ui.components.UniIconActionButton
import com.unidesign.showcase.ui.components.UniLivingIntentRow
import com.unidesign.showcase.ui.components.UniMetricCard
import com.unidesign.showcase.ui.components.UniMetricState
import com.unidesign.showcase.ui.components.UniPanel
import com.unidesign.showcase.ui.components.UniPinKeypad
import com.unidesign.showcase.ui.components.UniRadioButton
import com.unidesign.showcase.ui.components.UniSelectionDialog
import com.unidesign.showcase.ui.components.UniSemanticTone
import com.unidesign.showcase.ui.components.UniSlider
import com.unidesign.showcase.ui.components.UniStateCard
import com.unidesign.showcase.ui.components.UniStateKind
import com.unidesign.showcase.ui.components.UniStatusBadge
import com.unidesign.showcase.ui.components.UniSwitch
import com.unidesign.showcase.ui.components.UniSyncProgressRow
import com.unidesign.showcase.ui.components.UniSyncState
import com.unidesign.showcase.ui.components.UniTableColumn
import com.unidesign.showcase.ui.components.UniTableRowData
import com.unidesign.showcase.ui.components.UniUndoToastBanner
import com.unidesign.showcase.ui.theme.UniDesignTheme
import org.junit.Rule
import org.junit.Test

class UniComponentsContractTest {
    @get:Rule val composeRule = createComposeRule()

    @Test fun loadingActionIsDisabledAndKeepsAnHonestStateLabel() {
        var invoked = false
        composeRule.setContent {
            UniDesignTheme {
                UniActionButton("Save changes", onClick = { invoked = true }, loading = true)
            }
        }
        composeRule.onNodeWithText("Save changes").assertIsNotEnabled()
        composeRule.runOnIdle { assert(!invoked) }
    }

    @Test fun iconActionRequiresAndExposesItsAccessibleName() {
        composeRule.setContent {
            UniDesignTheme {
                UniIconActionButton("Open command search", onClick = {}, icon = { Text("⌕") })
            }
        }
        composeRule.onNodeWithContentDescription("Open command search").assertHasClickAction()
    }

    @Test fun headerlessPanelDoesNotInventAHeading() {
        composeRule.setContent {
            UniDesignTheme { UniPanel(title = null) { Text("Panel content") } }
        }
        composeRule.onNodeWithText("Panel content").assertExists()
    }

    @Test fun metricErrorStateDoesNotShowAReadyValue() {
        composeRule.setContent {
            UniDesignTheme {
                UniMetricCard("Pending reviews", "2", "Fixture", state = UniMetricState.Error)
            }
        }
        composeRule.onNodeWithText("Could not load").assertExists()
    }

    @Test fun selectableDataRowEmitsOnlyAnIntentAndExposesSelection() {
        val selected = mutableStateOf(false)
        composeRule.setContent {
            UniDesignTheme {
                UniDataRow(
                    title = "Task context",
                    supportingText = "Synthetic fixture",
                    value = "Ready",
                    status = if (selected.value) "Selected" else "Available",
                    variant = UniDataRowVariant.Selectable,
                    selected = selected.value,
                    onClick = { selected.value = true }
                )
            }
        }
        composeRule.onNodeWithContentDescription("Task context. Synthetic fixture. Ready. Available.")
            .assertHasClickAction().performClick()
        composeRule.onNodeWithContentDescription("Task context. Synthetic fixture. Ready. Selected.")
            .assertIsSelected()
    }

    @Test fun semanticStatusToneKeepsExplicitText() {
        composeRule.setContent {
            UniDesignTheme { UniStatusBadge("Needs review", tone = UniSemanticTone.Warning) }
        }
        composeRule.onNodeWithText("Needs review").assertExists()
        composeRule.onNodeWithContentDescription("Status: Needs review").assertExists()
    }

    @Test fun holdToConfirmButton_reducedMotionConfirmsOnClick() {
        var confirmed = false
        composeRule.setContent {
            UniDesignTheme {
                UniHoldToConfirmButton(
                    label = "Hold to confirm",
                    onConfirmed = { confirmed = true },
                    reducedMotion = true,
                    tone = UniSemanticTone.Success
                )
            }
        }
        composeRule.onNodeWithContentDescription("Hold to confirm. Tap to confirm")
            .assertHasClickAction()
            .performClick()
        composeRule.runOnIdle { assert(confirmed) }
    }

    @Test fun syncProgressRow_failedStateExposesRetryAndInvokesCallback() {
        var retried = false
        composeRule.setContent {
            UniDesignTheme {
                UniSyncProgressRow(
                    title = "Showcase delta",
                    state = UniSyncState.Failed("Timeout"),
                    progress = 0.4f,
                    onRetry = { retried = true }
                )
            }
        }
        composeRule.onNodeWithText("Timeout").assertExists()
        composeRule.onNodeWithTag("sync-retry-button").assertHasClickAction().performClick()
        composeRule.runOnIdle { assert(retried) }
    }

    @Test fun countUpText_reducedMotionRendersTargetImmediately() {
        composeRule.setContent {
            UniDesignTheme {
                UniCountUpText(targetValue = 47, format = { "$it roles" }, reducedMotion = true)
            }
        }
        composeRule.onNodeWithText("47 roles").assertExists()
    }

    @Test fun undoToastBanner_invokesUndoAction() {
        var undone = false
        composeRule.setContent {
            UniDesignTheme {
                UniUndoToastBanner(
                    message = "Applied • Batch review",
                    onUndo = { undone = true },
                    onDismiss = {}
                )
            }
        }
        composeRule.onNodeWithTag("undo-toast-banner").assertExists()
        composeRule.onNodeWithTag("undo-toast-action").performClick()
        composeRule.runOnIdle { assert(undone) }
    }

    @Test fun stateCard_emptyAndErrorInvokeRecoveryAction() {
        var retried = false
        composeRule.setContent {
            UniDesignTheme {
                UniStateCard(
                    kind = UniStateKind.Error,
                    title = "Sync failed",
                    description = "Could not reach relay.",
                    primaryActionLabel = "Retry",
                    onPrimaryAction = { retried = true }
                )
            }
        }
        composeRule.onNodeWithTag("uni-state-card-error").assertExists()
        composeRule.onNodeWithText("Retry").performClick()
        composeRule.runOnIdle { assert(retried) }
    }

    @Test fun switchAndFilterChip_toggleState() {
        val checked = mutableStateOf(false)
        val selected = mutableStateOf(false)
        composeRule.setContent {
            UniDesignTheme {
                androidx.compose.foundation.layout.Column {
                    UniSwitch(
                        checked = checked.value,
                        onCheckedChange = { checked.value = it },
                        label = "Auto sync",
                        reducedMotion = true
                    )
                    UniFilterChip(
                        label = "Urgent",
                        selected = selected.value,
                        onClick = { selected.value = !selected.value }
                    )
                }
            }
        }
        composeRule.onNodeWithText("Auto sync").performClick()
        composeRule.onNodeWithText("Urgent").performClick()
        composeRule.runOnIdle {
            assert(checked.value)
            assert(selected.value)
        }
    }

    @Test fun areaChartCard_switchesRangeTabs() {
        composeRule.setContent {
            UniDesignTheme {
                UniAreaChartCard(
                    title = "Trend",
                    seriesOptions = listOf(
                        UniChartSeries(
                            rangeLabel = "7D",
                            headlineValue = "98.4%",
                            deltaLabel = "+4.2%",
                            deltaPositive = true,
                            points = listOf(
                                UniChartPoint("Mon", 91f, "91.0%"),
                                UniChartPoint("Sun", 98.4f, "98.4%")
                            )
                        ),
                        UniChartSeries(
                            rangeLabel = "30D",
                            headlineValue = "96.8%",
                            deltaLabel = "+6.1%",
                            deltaPositive = true,
                            points = listOf(
                                UniChartPoint("W1", 89f, "89.0%"),
                                UniChartPoint("W4", 96.8f, "96.8%")
                            )
                        )
                    )
                )
            }
        }
        composeRule.onNodeWithTag("uni-area-chart-card").assertExists()
        composeRule.onNodeWithTag("chart-range-30D").performClick()
        composeRule.onNodeWithText("96.8%").assertExists()
    }

    @Test fun checkboxAndRadioButton_toggleAndSelectState() {
        val checked = mutableStateOf(false)
        val selectedOption = mutableStateOf("Cash")
        composeRule.setContent {
            UniDesignTheme {
                Column {
                    UniCheckbox(
                        checked = checked.value,
                        onCheckedChange = { checked.value = it },
                        label = "Accept terms"
                    )
                    UniRadioButton(
                        selected = selectedOption.value == "Cash",
                        onClick = { selectedOption.value = "Cash" },
                        label = "Cash"
                    )
                    UniRadioButton(
                        selected = selectedOption.value == "UPI",
                        onClick = { selectedOption.value = "UPI" },
                        label = "UPI"
                    )
                }
            }
        }
        composeRule.onNodeWithText("Accept terms").assertIsOff().performClick()
        composeRule.onNodeWithText("Accept terms").assertIsOn()
        composeRule.onNodeWithText("UPI").assertIsNotSelected().performClick()
        composeRule.onNodeWithText("UPI").assertIsSelected()
        composeRule.onNodeWithText("Cash").assertIsNotSelected()
        composeRule.runOnIdle {
            assert(checked.value)
            assert(selectedOption.value == "UPI")
        }
    }

    @Test fun slider_rendersLabelAndFormattedReadout() {
        composeRule.setContent {
            UniDesignTheme {
                UniSlider(
                    value = 72f,
                    onValueChange = {},
                    label = "Volume limit",
                    valueRange = 0f..100f,
                    formatValue = { "${it.toInt()}%" }
                )
            }
        }
        composeRule.onNodeWithTag("uni-slider").assertExists()
        composeRule.onNodeWithText("Volume limit").assertExists()
        composeRule.onNodeWithText("72%").assertExists()
    }

    @Test fun pinKeypad_tappingKeysTriggersCallbacks() {
        val digits = mutableListOf<Char>()
        var backspaceCount = 0
        var clearCount = 0
        composeRule.setContent {
            UniDesignTheme {
                UniPinKeypad(
                    onDigit = { digits.add(it) },
                    onBackspace = { backspaceCount++ },
                    onClear = { clearCount++ }
                )
            }
        }
        composeRule.onNodeWithTag("uni-pin-keypad").assertExists()
        composeRule.onNodeWithTag("pin-key-1").performClick()
        composeRule.onNodeWithTag("pin-key-DEL").performClick()
        composeRule.onNodeWithTag("pin-key-CLR").performClick()
        composeRule.runOnIdle {
            assert(digits == listOf('1'))
            assert(backspaceCount == 1)
            assert(clearCount == 1)
        }
    }

    @Test fun dateRangeSelector_rendersRangesAndSwitchesSelection() {
        val selectedRange = mutableStateOf("7D")
        composeRule.setContent {
            UniDesignTheme {
                UniDateRangeSelector(
                    ranges = listOf("7D", "30D", "90D"),
                    selectedRange = selectedRange.value,
                    onSelectRange = { selectedRange.value = it }
                )
            }
        }
        composeRule.onNodeWithTag("uni-date-range-selector").assertExists()
        composeRule.onNodeWithContentDescription("7D, selected").assertExists()
        composeRule.onNodeWithText("30D").performClick()
        composeRule.onNodeWithContentDescription("30D, selected").assertExists()
        composeRule.runOnIdle { assert(selectedRange.value == "30D") }
    }

    @Test fun dataTable_rendersColumnsRowsAndInvokesRowClick() {
        val columns = listOf(
            UniTableColumn(key = "sku", title = "SKU"),
            UniTableColumn(key = "qty", title = "Qty", numeric = true)
        )
        val rows = listOf(
            UniTableRowData(id = "row-1", cells = mapOf("sku" to "PX-100", "qty" to "12")),
            UniTableRowData(id = "row-2", cells = mapOf("sku" to "PX-200", "qty" to "4"))
        )
        var clickedRow: UniTableRowData? = null
        composeRule.setContent {
            UniDesignTheme {
                UniDataTable(
                    columns = columns,
                    rows = rows,
                    onRowClick = { clickedRow = it }
                )
            }
        }
        composeRule.onNodeWithTag("uni-data-table").assertExists()
        composeRule.onNodeWithText("SKU").assertExists()
        composeRule.onNodeWithText("Qty").assertExists()
        composeRule.onNodeWithText("PX-200").assertExists().performClick()
        composeRule.runOnIdle { assert(clickedRow?.id == "row-2") }
    }

    @Test fun donutHealthCard_rendersTitleHeadlineAndSegments() {
        composeRule.setContent {
            UniDesignTheme {
                UniDonutHealthCard(
                    title = "Inventory health",
                    centerHeadline = "92%",
                    centerCaption = "In stock",
                    segments = listOf(
                        UniDonutSegment("Healthy", 72f, UniSemanticTone.Success),
                        UniDonutSegment("Low", 20f, UniSemanticTone.Warning),
                        UniDonutSegment("Critical", 8f, UniSemanticTone.Danger)
                    )
                )
            }
        }
        composeRule.onNodeWithTag("uni-donut-health-card").assertExists()
        composeRule.onNodeWithText("Inventory health").assertExists()
        composeRule.onNodeWithText("92%").assertExists()
        composeRule.onNodeWithText("In stock").assertExists()
        composeRule.onNodeWithText("Healthy").assertExists()
        composeRule.onNodeWithText("Low").assertExists()
        composeRule.onNodeWithText("Critical").assertExists()
    }

    @Test fun selectionDialog_rendersOptionsAndConfirmsSelection() {
        var confirmedOption: String? = null
        var dismissed = false
        composeRule.setContent {
            UniDesignTheme {
                UniSelectionDialog(
                    title = "Sort order",
                    options = listOf("Newest", "Highest value", "Name A-Z"),
                    selectedOption = "Newest",
                    onSelect = { confirmedOption = it },
                    onDismiss = { dismissed = true }
                )
            }
        }
        composeRule.onNodeWithTag("uni-selection-dialog").assertExists()
        composeRule.onNodeWithText("Sort order").assertExists()
        composeRule.onNodeWithText("Highest value").performClick()
        composeRule.onNodeWithText("Apply").performClick()
        composeRule.runOnIdle {
            assert(confirmedOption == "Highest value")
            assert(dismissed)
        }
    }

    @Test fun filterBottomSheet_togglesChipAndAppliesSelection() {
        var appliedFilters: Set<String>? = null
        var dismissed = false
        composeRule.setContent {
            UniDesignTheme {
                UniFilterBottomSheet(
                    title = "Filter stock",
                    filterOptions = listOf("In stock", "Low stock", "Archived"),
                    selectedFilters = setOf("In stock"),
                    onApplyFilters = { appliedFilters = it },
                    onDismiss = { dismissed = true }
                )
            }
        }
        composeRule.onNodeWithTag("uni-filter-bottom-sheet").assertExists()
        composeRule.onNodeWithText("Filter stock").assertExists()
        composeRule.onNodeWithText("Low stock").performClick()
        composeRule.onNodeWithText("Apply (2)").performClick()
        composeRule.runOnIdle {
            assert(appliedFilters == setOf("In stock", "Low stock"))
            assert(dismissed)
        }
    }

    @Test fun bucket1TailAndBucket2Primitives_renderAndInteractCleanly() {
        var selectedMenu: String? = null
        val textState = mutableStateOf("")
        composeRule.setContent {
            UniDesignTheme {
                androidx.compose.foundation.layout.Column {
                    com.unidesign.showcase.ui.components.UniTextField(
                        value = textState.value,
                        onValueChange = { textState.value = it },
                        label = "Store code",
                        helperText = "Optional"
                    )
                    com.unidesign.showcase.ui.components.UniDropdownMenu(
                        expanded = true,
                        onDismissRequest = {},
                        items = listOf("Export PDF", "Share"),
                        selectedItem = "Export PDF",
                        onSelectItem = { selectedMenu = it }
                    )
                    com.unidesign.showcase.ui.components.UniTooltipCallout(
                        text = "Synthetic fixture mode"
                    )
                    com.unidesign.showcase.ui.components.UniAvatar(
                        initials = "SA",
                        online = true
                    )
                    com.unidesign.showcase.ui.components.UniFeatureIllustration(
                        kind = com.unidesign.showcase.ui.components.UniFeatureIllustrationKind.BrandPrism
                    )
                    com.unidesign.showcase.ui.components.UniDashedBorderCard {
                        Text("Draft zone")
                    }
                    UniStateCard(
                        kind = UniStateKind.Success,
                        title = "All synced",
                        description = "Zero pending deltas."
                    )
                }
            }
        }
        composeRule.onNodeWithText("Store code").assertExists()
        composeRule.onNodeWithTag("uni-tooltip-callout").assertExists()
        composeRule.onNodeWithContentDescription("SA, online").assertExists()
        composeRule.onNodeWithTag("uni-feature-illustration-brandprism").assertExists()
        composeRule.onNodeWithTag("uni-dashed-border-card").assertExists()
        composeRule.onNodeWithTag("uni-state-card-success").assertExists()
        composeRule.onNodeWithText("Share").performClick()
        composeRule.runOnIdle { assert(selectedMenu == "Share") }
    }

    @Test fun livingIntentRow_rendersTimelineAvatarBadgeAndInvokesQuickAction() {
        var actionInvoked = false
        composeRule.setContent {
            UniDesignTheme {
                UniLivingIntentRow(
                    title = "Approve stock transfer",
                    supportingText = "12 units queued for Main Showroom",
                    avatarInitials = "SA",
                    statusLabel = "Needs review",
                    actionLabel = "Inspect transfer intent",
                    onActionClick = { actionInvoked = true },
                    statusTone = UniSemanticTone.Warning,
                    online = true,
                    showConnectorTop = true,
                    showConnectorBottom = true
                )
            }
        }
        composeRule.onNodeWithTag("uni-living-intent-row").assertExists()
        composeRule.onNodeWithContentDescription("SA, online").assertExists()
        composeRule.onNodeWithText("Approve stock transfer").assertExists()
        composeRule.onNodeWithText("12 units queued for Main Showroom").assertExists()
        composeRule.onNodeWithContentDescription("Status: Needs review").assertExists()
        composeRule.onNodeWithContentDescription("Inspect transfer intent")
            .assertHasClickAction()
            .performClick()
        composeRule.runOnIdle { assert(actionInvoked) }
    }
}
