package com.unidesign.showcase

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import com.unidesign.showcase.ui.DashboardScreen
import com.unidesign.showcase.ui.ShowcaseWindowClass
import com.unidesign.showcase.ui.theme.UniDesignTheme
import org.junit.Rule
import org.junit.Test

class UniComponentCatalogueScreenTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun catalogueIsReachableFromAdaptiveNavigation() {
        composeRule.setContent {
            UniDesignTheme { DashboardScreen(ShowcaseWindowClass.Compact) }
        }

        composeRule.onNodeWithTag("navigation-components").performClick()
        composeRule.onNodeWithText("Core component catalogue").assertIsDisplayed()
        composeRule.onNodeWithText("Action buttons").assertIsDisplayed()
        composeRule.onNodeWithText("Semantic status").assertIsDisplayed()
        composeRule.onNodeWithText("Selectable data rows").assertExists()
    }

    @Test
    fun catalogueActionDemonstrationsUpdateOnlyLocalPresentationState() {
        composeRule.setContent {
            UniDesignTheme { DashboardScreen(ShowcaseWindowClass.Compact) }
        }

        composeRule.onNodeWithTag("navigation-components").performClick()
        composeRule.onNodeWithText("Primary action").performScrollTo().performClick()
        composeRule.onNodeWithText("Intent count: 1").assertExists()
    }
}
