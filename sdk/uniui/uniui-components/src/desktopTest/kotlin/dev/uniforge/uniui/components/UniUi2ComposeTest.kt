package dev.uniforge.uniui.components

import androidx.compose.foundation.layout.Column
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.runComposeUiTest
import dev.uniforge.uniui.tokens.UniDesignTheme
import dev.uniforge.uniui.tokens.defaultUniStyleContract
import kotlin.test.Test

@OptIn(ExperimentalTestApi::class)
class UniUi2ComposeTest {

    @Test
    fun uniMoneyTextAndBentoAndStateCardsRenderUnderUniDesignTheme() = runComposeUiTest {
        setContent {
            UniDesignTheme(darkTheme = false) {
                UniAdaptiveContainer(
                    slots = listOf(
                        UniSlotSpec(id = "money", priority = 1) {
                            UniMoneyText(paise = 32450000L)
                        },
                        UniSlotSpec(id = "state_empty", priority = 2) {
                            UniStateCard(
                                kind = UniStateKind.Empty,
                                title = "No Pending Bills",
                                description = "Ready for next sale",
                            )
                        },
                    ),
                )
            }
        }
        onNodeWithText("₹324500.00").assertIsDisplayed()
        onNodeWithTag("uni-state-card-empty").assertIsDisplayed()
    }

    @Test
    fun uniOrbRendersAcrossStatesAndBudgetNoBlur() = runComposeUiTest {
        val base = defaultUniStyleContract(darkTheme = true)
        val noBlur = base.copy(
            surfacePhysics = base.surfacePhysics.copy(budgetNoBlur = true),
        )
        setContent {
            UniDesignTheme(darkTheme = true, style = noBlur) {
                UniOrb(state = UniOrbState.Thinking, reducedMotion = true)
            }
        }
        onNodeWithTag("uni-orb-thinking").assertIsDisplayed()
    }

    @Test
    fun uniStateCardsCoverOfflineErrorSuccessAndStateViewLoading() = runComposeUiTest {
        setContent {
            UniDesignTheme(darkTheme = false) {
                Column {
                    UniStateCard(
                        kind = UniStateKind.Offline,
                        title = "Offline Mode",
                        description = "Queued 2 bills for sync",
                        primaryActionLabel = "Sync Now",
                        onPrimaryAction = {},
                    )
                    UniStateCard(
                        kind = UniStateKind.Error,
                        title = "Sync Failed",
                        description = "Could not reach server",
                        primaryActionLabel = "Retry",
                        onPrimaryAction = {},
                    )
                    UniStateCard(
                        kind = UniStateKind.Success,
                        title = "All Synced",
                        description = "Ledger is up to date",
                    )
                    UniStateView(
                        state = UniUiState.Loading,
                        onRetry = {},
                        modifier = Modifier.testTag("uni-state-view-loading"),
                    ) {}
                }
            }
        }
        onNodeWithTag("uni-state-card-offline").assertIsDisplayed()
        onNodeWithText("Offline Mode").assertIsDisplayed()
        onNodeWithTag("uni-state-card-error").assertIsDisplayed()
        onNodeWithText("Sync Failed").assertIsDisplayed()
        onNodeWithTag("uni-state-card-success").assertIsDisplayed()
        onNodeWithText("All Synced").assertIsDisplayed()
        onNodeWithTag("uni-state-view-loading").assertIsDisplayed()
    }
}
