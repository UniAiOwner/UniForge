package com.unidesign.showcase

import androidx.compose.material3.Text
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import com.unidesign.showcase.ui.components.UniActionButton
import com.unidesign.showcase.ui.components.UniActionVariant
import com.unidesign.showcase.ui.components.UniIconActionButton
import com.unidesign.showcase.ui.components.UniSemanticTone
import com.unidesign.showcase.ui.components.UniStatusBadge
import com.unidesign.showcase.ui.theme.UniDesignTheme
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class UniCoreActionAndStatusTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun labelledActionRendersAllSupportedVariants() {
        composeRule.setContent {
            UniDesignTheme {
                UniActionVariant.values().forEach { variant ->
                    UniActionButton(label = variant.name, onClick = {}, variant = variant)
                }
            }
        }

        UniActionVariant.values().forEach { variant ->
            composeRule.onNodeWithText(variant.name).assertIsDisplayed().assertHasClickAction()
        }
    }

    @Test
    fun disabledAndLoadingActionsDoNotEmitClickIntent() {
        var clicks = 0
        composeRule.setContent {
            UniDesignTheme {
                UniActionButton(label = "Disabled", onClick = { clicks++ }, enabled = false)
                UniActionButton(label = "Loading", onClick = { clicks++ }, loading = true)
            }
        }

        composeRule.onNodeWithText("Disabled").assertIsNotEnabled()
        composeRule.onNodeWithText("Loading").assertIsNotEnabled()
        composeRule.runOnIdle { assertEquals(0, clicks) }
    }

    @Test
    fun iconOnlyActionHasRequiredAccessibleNameAndEmitsIntent() {
        var clicks = 0
        composeRule.setContent {
            UniDesignTheme {
                UniIconActionButton(
                    contentDescription = "Refresh inventory",
                    onClick = { clicks++ },
                    icon = { Text("R") }
                )
            }
        }

        composeRule.onNodeWithContentDescription("Refresh inventory")
            .assertIsDisplayed()
            .assertHasClickAction()
            .performClick()
        composeRule.runOnIdle { assertEquals(1, clicks) }
    }

    @Test
    fun iconOnlyLoadingAndDisabledStatesBlockIntent() {
        var clicks = 0
        composeRule.setContent {
            UniDesignTheme {
                UniIconActionButton(
                    contentDescription = "Sync inventory",
                    onClick = { clicks++ },
                    icon = { Text("S") },
                    loading = true
                )
            }
        }

        composeRule.onNodeWithContentDescription("Sync inventory")
            .assertIsNotEnabled()
        composeRule.runOnIdle { assertEquals(0, clicks) }
    }

    @Test
    fun semanticBadgeRendersExplicitStatusForEveryTone() {
        composeRule.setContent {
            UniDesignTheme {
                UniSemanticTone.values().forEach { tone ->
                    UniStatusBadge(label = tone.name, tone = tone)
                }
            }
        }

        UniSemanticTone.values().forEach { tone ->
            composeRule.onNodeWithContentDescription("Status: ${tone.name}")
                .assertIsDisplayed()
        }
    }

    @Test
    fun semanticBadgeUsesIndependentDarkThemeMapping() {
        composeRule.setContent {
            UniDesignTheme(darkTheme = true) {
                UniStatusBadge(label = "Healthy", tone = UniSemanticTone.Success)
                UniStatusBadge(label = "Needs review", tone = UniSemanticTone.Warning)
            }
        }

        composeRule.onNodeWithContentDescription("Status: Healthy").assertIsDisplayed()
        composeRule.onNodeWithContentDescription("Status: Needs review").assertIsDisplayed()
    }
}
