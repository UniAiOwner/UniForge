package com.unidesign.showcase

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.assertHeightIsAtLeast
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.assertTextContains
import androidx.compose.ui.test.assertTextEquals
import androidx.compose.ui.test.assertWidthIsAtLeast
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.unit.dp
import com.unidesign.showcase.ui.components.UniBulkAction
import com.unidesign.showcase.ui.components.UniBulkActionToolbar
import com.unidesign.showcase.ui.components.UniCurrencyInput
import com.unidesign.showcase.ui.components.UniOtpPinInput
import com.unidesign.showcase.ui.components.UniSyncConflictBanner
import com.unidesign.showcase.ui.components.sanitizeCurrencyInput
import com.unidesign.showcase.ui.theme.UniDesignTheme
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [34])
class UniRetailKitComponentsTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun sanitizeCurrencyInput_enforcesDeterministicDigitsAndDecimals() {
        assertEquals("124.56", sanitizeCurrencyInput("12a4.567", maxFractionDigits = 2))
        assertEquals("0.75", sanitizeCurrencyInput(".759", maxFractionDigits = 2))
        assertEquals("1234", sanitizeCurrencyInput("12.34", maxFractionDigits = 0))
        assertEquals("98.12", sanitizeCurrencyInput("98.1.2", maxFractionDigits = 2))
    }

    @Test
    fun uniCurrencyInput_rendersSymbolSanitizesInputAndExposesErrorState() {
        var amount by mutableStateOf("")
        var error by mutableStateOf<String?>(null)

        composeRule.setContent {
            UniDesignTheme {
                UniCurrencyInput(
                    value = amount,
                    onValueChange = { amount = it },
                    label = "Bill Amount",
                    currencySymbol = "₹",
                    helperText = "Enter amount in INR",
                    errorText = error
                )
            }
        }

        composeRule.onNodeWithText("Bill Amount").assertIsDisplayed()
        composeRule.onNodeWithText("₹").assertIsDisplayed()
        composeRule.onNodeWithText("Enter amount in INR").assertIsDisplayed()
        composeRule.onNodeWithTag("uni-currency-input-field").assertHeightIsAtLeast(24.dp)
        composeRule.onNodeWithTag("uni-currency-input").assertHeightIsAtLeast(48.dp)

        composeRule.onNodeWithTag("uni-currency-input-field").performTextInput("45x.891")
        composeRule.waitForIdle()
        assertEquals("45.89", amount)

        error = "Amount exceeds drawer limit"
        composeRule.waitForIdle()
        composeRule.onNodeWithTag("uni-currency-input-support").assertTextEquals("Amount exceeds drawer limit")
        composeRule.onNode(
            SemanticsMatcher.expectValue(SemanticsProperties.StateDescription, "Amount exceeds drawer limit")
        ).assertExists()
    }

    @Test
    fun uniOtpPinInput_renders6BoxesMasksPinAndTriggersOnComplete() {
        var otp by mutableStateOf("12")
        var completedCode = ""

        composeRule.setContent {
            UniDesignTheme {
                UniOtpPinInput(
                    value = otp,
                    onValueChange = { otp = it },
                    length = 6,
                    label = "Manager PIN",
                    maskInput = false,
                    onComplete = { completedCode = it }
                )
            }
        }

        for (i in 0 until 6) {
            composeRule.onNodeWithTag("uni-otp-box-$i", useUnmergedTree = true)
                .assertIsDisplayed()
                .assertHeightIsAtLeast(48.dp)
                .assertWidthIsAtLeast(48.dp)
        }

        composeRule.onNode(
            SemanticsMatcher.expectValue(
                SemanticsProperties.ContentDescription,
                listOf("Manager PIN, 2 of 6 digits entered")
            )
        ).assertExists()

        composeRule.onNodeWithTag("uni-otp-pin-field").performTextInput("3456")
        composeRule.waitForIdle()
        assertEquals("123456", otp)
        assertEquals("123456", completedCode)
    }

    @Test
    fun uniOtpPinInput_4DigitMaskedModeHidesDigitsAndShowsError() {
        composeRule.setContent {
            UniDesignTheme(darkTheme = true) {
                UniOtpPinInput(
                    value = "98",
                    onValueChange = {},
                    length = 4,
                    label = "Void PIN",
                    maskInput = true,
                    errorText = "Invalid PIN"
                )
            }
        }

        composeRule.onAllNodesWithText("•", useUnmergedTree = true).assertCountEquals(2)
        composeRule.onNodeWithTag("uni-otp-pin-error").assertTextEquals("Invalid PIN")
    }

    @Test
    fun uniBulkActionToolbar_rendersCountDispatchesActionsAndMeetsTouchTargets() {
        var cleared = false
        var clickedActionId = ""
        val actions = listOf(
            UniBulkAction(id = "export", label = "Export CSV"),
            UniBulkAction(id = "archive", label = "Archive", destructive = true),
            UniBulkAction(id = "disabled", label = "Locked", enabled = false)
        )

        composeRule.setContent {
            UniDesignTheme {
                UniBulkActionToolbar(
                    selectedCount = 3,
                    actions = actions,
                    onActionClick = { clickedActionId = it.id },
                    onClearSelection = { cleared = true }
                )
            }
        }

        composeRule.onNodeWithText("3").assertIsDisplayed()
        composeRule.onNodeWithText("3 items selected").assertIsDisplayed()

        composeRule.onNodeWithTag("uni-bulk-clear")
            .assertHeightIsAtLeast(48.dp)
            .assertWidthIsAtLeast(48.dp)
            .performClick()
        assertTrue(cleared)

        composeRule.onNodeWithTag("uni-bulk-action-export")
            .assertHeightIsAtLeast(48.dp)
            .performClick()
        assertEquals("export", clickedActionId)

        composeRule.onNodeWithTag("uni-bulk-action-disabled").assertIsNotEnabled()
    }

    @Test
    fun uniSyncConflictBanner_rendersLocalAndServerSummariesAndResolves() {
        var resolution = ""
        var isResolving by mutableStateOf(false)

        composeRule.setContent {
            UniDesignTheme {
                UniSyncConflictBanner(
                    title = "Invoice #INV-2048 changed offline",
                    description = "Choose which version to keep in the register.",
                    localSummary = "Qty 4 • ₹18,400 • 12:04 PM",
                    serverSummary = "Qty 3 • ₹13,800 • 12:01 PM",
                    onKeepLocal = { resolution = "local" },
                    onUseServer = { resolution = "server" },
                    resolving = isResolving
                )
            }
        }

        composeRule.onNodeWithTag("uni-sync-conflict-banner").assertIsDisplayed()
        composeRule.onNodeWithText("Sync Conflict").assertIsDisplayed()
        composeRule.onNodeWithTag("uni-sync-local-summary").assertTextContains("Qty 4 • ₹18,400 • 12:04 PM", substring = true)
        composeRule.onNodeWithTag("uni-sync-server-summary").assertTextContains("Qty 3 • ₹13,800 • 12:01 PM", substring = true)

        composeRule.onNodeWithTag("uni-sync-keep-local")
            .assertIsEnabled()
            .assertHeightIsAtLeast(48.dp)
            .performClick()
        assertEquals("local", resolution)

        composeRule.onNodeWithTag("uni-sync-use-server")
            .assertIsEnabled()
            .assertHeightIsAtLeast(48.dp)
            .performClick()
        assertEquals("server", resolution)

        isResolving = true
        composeRule.waitForIdle()
        composeRule.onNodeWithTag("uni-sync-keep-local").assertIsNotEnabled()
        composeRule.onNodeWithTag("uni-sync-use-server").assertIsNotEnabled()
    }
}
