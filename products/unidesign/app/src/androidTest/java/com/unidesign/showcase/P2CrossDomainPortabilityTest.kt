package com.unidesign.showcase

import androidx.compose.material3.Text
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import com.unidesign.showcase.ui.UniWindowClass
import com.unidesign.showcase.ui.portability.SyntheticDomainWorkspace
import com.unidesign.showcase.ui.theme.UniDesignTheme
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

/** P2.8 proof: the shared shell and components host a separate synthetic content configuration. */
class P2CrossDomainPortabilityTest {
    @get:Rule val composeRule = createComposeRule()

    @Test fun syntheticLearningWorkspaceUsesSharedShellAndContentComponents() {
        composeRule.setContent {
            UniDesignTheme {
                SyntheticDomainWorkspace(
                    windowClass = UniWindowClass.Expanded,
                    selectedDestinationId = "overview",
                    onDestinationSelected = {},
                    onExit = {}
                )
            }
        }
        composeRule.onNodeWithText("Learning operations").assertExists()
        composeRule.onNodeWithText("Learning review").assertExists()
        composeRule.onNodeWithText("Two learning plans need review").assertExists()
        composeRule.onNodeWithText("Foundations cohort").assertExists()
        composeRule.onNodeWithText("Shared foundation proof").assertExists()
        composeRule.onNodeWithTag("synthetic-domain-content").assertExists()
    }

    @Test fun domainNavigationIsHostConfiguredAndEmitsOnlySelectionIntent() {
        var selected: String? = null
        composeRule.setContent {
            UniDesignTheme {
                SyntheticDomainWorkspace(
                    windowClass = UniWindowClass.Compact,
                    selectedDestinationId = "overview",
                    onDestinationSelected = { selected = it },
                    onExit = {}
                )
            }
        }
        composeRule.onNodeWithTag("navigation-cohorts").assertHasClickAction().performClick()
        composeRule.runOnIdle { assertEquals("cohorts", selected) }
    }

    @Test fun sameSpecimenSupportsCompactMediumAndExpandedShellClasses() {
        val windowClass = androidx.compose.runtime.mutableStateOf(UniWindowClass.Compact)
        composeRule.setContent {
            UniDesignTheme {
                SyntheticDomainWorkspace(windowClass.value, "overview", onDestinationSelected = {}, onExit = {})
            }
        }
        listOf(UniWindowClass.Compact, UniWindowClass.Medium, UniWindowClass.Expanded).forEach { sizeClass ->
            composeRule.runOnIdle { windowClass.value = sizeClass }
            composeRule.onNodeWithText("Learning review").assertExists()
            composeRule.onNodeWithText("Review queue").assertExists()
        }
    }

    @Test fun sharedPanelCanHostUnrelatedContentWithoutDomainSpecificApi() {
        composeRule.setContent {
            UniDesignTheme {
                com.unidesign.showcase.ui.components.UniPanel(title = "Research workspace") {
                    Text("Synthetic study group")
                }
            }
        }
        composeRule.onNodeWithText("Research workspace").assertExists()
        composeRule.onNodeWithText("Synthetic study group").assertExists()
    }
}
