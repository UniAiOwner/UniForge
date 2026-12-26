package com.unidesign.showcase

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import com.unidesign.showcase.ui.components.UniSuggestedContentNotice
import com.unidesign.showcase.ui.components.UnsupportedComponentFallback
import com.unidesign.showcase.ui.theme.UniDesignTheme
import org.junit.Rule
import org.junit.Test

class UniCatalogFallbackAndProvenanceTest {
    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun unsupportedComponentRendersStableFallbackInsteadOfUnknownUi() {
        composeRule.setContent {
            UniDesignTheme {
                UnsupportedComponentFallback("uni.unknown-widget")
            }
        }
        composeRule.onNodeWithText("Unsupported component").assertIsDisplayed()
        composeRule.onNodeWithText(
            "The component 'uni.unknown-widget' is not available in catalogue 0.1.0."
        ).assertIsDisplayed()
    }

    @Test
    fun suggestedContentHasExplicitNonAuthoritativeProvenance() {
        composeRule.setContent {
            UniDesignTheme { UniSuggestedContentNotice() }
        }
        composeRule.onNodeWithText("Suggestion").assertIsDisplayed()
        composeRule.onNodeWithContentDescription(
            "AI-generated suggestion. Suggestion only; not authoritative business data."
        ).assertIsDisplayed()
    }
}
