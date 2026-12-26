package com.unidesign.showcase

import android.content.res.Configuration
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.mutableStateOf
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.platform.LocalLayoutDirection
import java.util.Locale
import androidx.compose.material3.Text
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.junit4.StateRestorationTester
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onLast
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextInput
import com.unidesign.showcase.ui.DashboardScreen
import com.unidesign.showcase.ui.ShowcaseWindowClass
import com.unidesign.showcase.ui.ShowcaseUiEvent
import com.unidesign.showcase.ui.ShowcaseUiState
import com.unidesign.showcase.ui.theme.UniDesignTheme
import com.unidesign.showcase.ui.theme.UniColors
import org.junit.Rule
import org.junit.Test

class DashboardScreenTest {
    @get:Rule val composeRule = createComposeRule()

    @Test fun dashboard_exposesCoreOverviewAndSafeSuggestionState() {
        composeRule.setContent { UniDesignTheme { DashboardScreen(ShowcaseWindowClass.Expanded) } }
        composeRule.onNodeWithText("Good morning").assertExists()
        composeRule.onNodeWithContentDescription("Active spaces: 4").assertExists()
        composeRule.onNodeWithText("Attention & next steps").assertExists()
        composeRule.onAllNodesWithText("UniCortex", substring = false).onFirst().assertExists()
        composeRule.onNodeWithText("No host action taken", substring = false).assertExists()
    }

    @Test fun compactNavigationKeepsAllCanonicalDestinationsReachable() {
        composeRule.setContent { UniDesignTheme { DashboardScreen(ShowcaseWindowClass.Compact) } }
        listOf("Overview", "Workspace", "Apps", "Intelligence", "System").forEach {
            composeRule.onNodeWithText(it).assertExists()
        }
        composeRule.onNodeWithText("Apps").performClick()
        composeRule.onNodeWithText("Open learning operations specimen").performScrollTo().assertExists()
        composeRule.onNodeWithText("Open learning operations specimen").performScrollTo().performClick()
        composeRule.onNodeWithText("Learning operations").assertExists()
        composeRule.onNodeWithText("Back to UniDesign").performClick()
        composeRule.onNodeWithText("Open learning operations specimen").assertExists()
    }

    @Test fun mediumLayoutKeepsStableDestinationIdentity() {
        composeRule.setContent { UniDesignTheme { DashboardScreen(ShowcaseWindowClass.Medium) } }
        composeRule.onNodeWithTag("navigation-workspace").performClick()
        composeRule.onNodeWithTag("navigation-workspace").assertIsSelected()
        composeRule.onNodeWithTag("navigation-intelligence").performClick()
        composeRule.onNodeWithTag("navigation-intelligence").assertIsSelected()
    }

    @Test fun expandedLayoutKeepsStableDestinationIdentity() {
        composeRule.setContent { UniDesignTheme { DashboardScreen(ShowcaseWindowClass.Expanded) } }
        composeRule.onNodeWithTag("navigation-workspace").performScrollTo().performClick()
        composeRule.onNodeWithTag("navigation-workspace").assertIsSelected()
        composeRule.onNodeWithTag("navigation-intelligence").performScrollTo().performClick()
        composeRule.onNodeWithTag("navigation-intelligence").assertIsSelected()
    }

    @Test fun userVisiblePriorityStateSurvivesDestinationChanges() {
        composeRule.setContent { UniDesignTheme { DashboardScreen(ShowcaseWindowClass.Compact) } }
        composeRule.onNodeWithText("Open review queue").performScrollTo().performClick()
        composeRule.onNodeWithText("Review queue opened").performScrollTo().assertExists()
        composeRule.onNodeWithTag("navigation-workspace").performClick()
        composeRule.onNodeWithTag("navigation-overview").performClick()
        composeRule.onNodeWithText("Review queue opened").performScrollTo().assertExists()
    }

    @Test fun selectedDestinationAndPresentationFeedbackRestoreFromSavedState() {
        val restorationTester = StateRestorationTester(composeRule)
        restorationTester.setContent {
            UniDesignTheme { DashboardScreen(ShowcaseWindowClass.Compact) }
        }

        composeRule.onNodeWithText("Open review queue").performScrollTo().performClick()
        composeRule.onNodeWithTag("navigation-workspace").performClick()
        composeRule.onNodeWithTag("navigation-workspace").assertIsSelected()

        restorationTester.emulateSavedInstanceStateRestore()

        composeRule.onNodeWithTag("navigation-workspace").assertIsSelected()
        composeRule.onNodeWithTag("navigation-overview").performClick()
        composeRule.onNodeWithText("Review queue opened").performScrollTo().assertExists()
    }

    @Test fun selectedDestinationSurvivesAdaptiveWindowReflow() {
        val windowClass = mutableStateOf(ShowcaseWindowClass.Compact)
        composeRule.setContent {
            UniDesignTheme { DashboardScreen(windowClassOverride = windowClass.value) }
        }

        composeRule.onNodeWithTag("navigation-workspace").performClick()
        composeRule.onNodeWithTag("navigation-workspace").assertIsSelected()

        composeRule.runOnIdle { windowClass.value = ShowcaseWindowClass.Expanded }

        composeRule.onNodeWithTag("navigation-workspace").assertIsSelected()
        composeRule.onNodeWithTag("navigation-overview").assertExists()
    }
    @Test fun destinationScrollPositionRestoresWhenReturningToOverview() {
        composeRule.setContent { UniDesignTheme { DashboardScreen(ShowcaseWindowClass.Compact) } }

        composeRule.onAllNodesWithText("Experience level").onLast().performScrollTo()
        composeRule.onNodeWithTag("navigation-workspace").performClick()
        composeRule.onNodeWithTag("navigation-overview").performClick()

        composeRule.onAllNodesWithText("Experience level").onLast().assertIsDisplayed()
    }

    @Test fun navigationItemsExposeNativeAccessibleLabelsAndClickActions() {
        val windowClass = mutableStateOf(ShowcaseWindowClass.Compact)
        composeRule.setContent {
            UniDesignTheme { DashboardScreen(windowClassOverride = windowClass.value) }
        }

        listOf(ShowcaseWindowClass.Compact, ShowcaseWindowClass.Medium, ShowcaseWindowClass.Expanded)
            .forEach { nextClass ->
                composeRule.runOnIdle { windowClass.value = nextClass }

                listOf("Overview", "Workspace", "Apps", "Intelligence", "System").forEach { label ->
                    composeRule.onNodeWithTag("navigation-${label.lowercase()}")
                        .assertExists()
                        .assertHasClickAction()
                    composeRule.onAllNodesWithText(label).onFirst().assertExists()
                }

                composeRule.onNodeWithTag("navigation-workspace").performClick()
                composeRule.onNodeWithTag("navigation-workspace").assertIsSelected()
            }
    }

    @Test fun presentationReducerKeepsNavigationAndFeedbackIndependent() {
        val initial = ShowcaseUiState()
        val selected = initial.reduce(ShowcaseUiEvent.SelectDestination("workspace"))

        assert(selected.selectedDestinationId == "workspace")
        assert(!selected.prioritiesOpened)

        val opened = selected.reduce(ShowcaseUiEvent.OpenPriorities)
        assert(opened.selectedDestinationId == "workspace")
        assert(opened.prioritiesOpened)
        val runMode = opened.reduce(ShowcaseUiEvent.SelectAssistantMode("Run"))
        assert(runMode.assistantMode == "Run")
    }

    @Test fun presentationReducerPreservesFeedbackWhenNavigating() {
        val withFeedback = ShowcaseUiState(
            selectedDestinationId = "overview",
            prioritiesOpened = true
        )

        val navigated = withFeedback.reduce(ShowcaseUiEvent.SelectDestination("apps"))

        assert(navigated.selectedDestinationId == "apps")
        assert(navigated.prioritiesOpened)
    }

    @Test fun overviewScrollPositionRestoresFromSavedInstanceState() {
        val restorationTester = StateRestorationTester(composeRule)
        restorationTester.setContent {
            UniDesignTheme { DashboardScreen(ShowcaseWindowClass.Compact) }
        }

        composeRule.onAllNodesWithText("Experience level").onLast().performScrollTo()
        composeRule.onAllNodesWithText("Experience level").onLast().assertIsDisplayed()

        restorationTester.emulateSavedInstanceStateRestore()

        composeRule.onAllNodesWithText("Experience level").onLast().assertIsDisplayed()
    }

    @Test fun navigationLabelsResolveForHindiAndRemainReachableAtLongerLengths() {
        val resolvedLabels = mutableListOf<String>()
        composeRule.setContent {
            val context = androidx.compose.ui.platform.LocalContext.current
            val hindiConfiguration = Configuration(LocalConfiguration.current).apply {
                setLocale(Locale.forLanguageTag("hi"))
            }
            val hindiContext = context.createConfigurationContext(hindiConfiguration)
            if (resolvedLabels.isEmpty()) {
                resolvedLabels.addAll(
                    listOf(
                        R.string.destination_overview,
                        R.string.destination_workspace,
                        R.string.destination_apps,
                        R.string.destination_intelligence,
                        R.string.destination_system
                    ).map { hindiContext.getString(it) }
                )
            }
            CompositionLocalProvider(
                LocalConfiguration provides hindiConfiguration,
                androidx.compose.ui.platform.LocalContext provides hindiContext
            ) {
                UniDesignTheme { DashboardScreen(ShowcaseWindowClass.Compact) }
            }
        }

        resolvedLabels.forEach { label -> composeRule.onNodeWithText(label).assertExists() }
        composeRule.onNodeWithText(resolvedLabels[1]).performClick()
        composeRule.onNodeWithTag("navigation-workspace").assertIsSelected()
    }

    @Test fun navigationRemainsReachableInRightToLeftLayout() {
        composeRule.setContent {
            CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Rtl) {
                UniDesignTheme { DashboardScreen(ShowcaseWindowClass.Compact) }
            }
        }

        listOf("Overview", "Workspace", "Apps", "Intelligence", "System")
            .forEach { label -> composeRule.onNodeWithTag("navigation-${label.lowercase()}").assertExists() }
        composeRule.onNodeWithTag("navigation-workspace").performClick()
        composeRule.onNodeWithTag("navigation-workspace").assertIsSelected()
    }

    @Test fun overviewContentRemainsAvailableAtLargeFontScale() {
        composeRule.setContent {
            val currentDensity = LocalDensity.current
            CompositionLocalProvider(
                LocalDensity provides Density(
                    density = currentDensity.density,
                    fontScale = 2f
                )
            ) {
                UniDesignTheme { DashboardScreen(ShowcaseWindowClass.Compact) }
            }
        }

        composeRule.onNodeWithText("Good morning").assertExists()
        composeRule.onNodeWithText("Your UniDesign workspace is ready.").assertExists()
        composeRule.onNodeWithText("Attention & next steps").assertExists()
        composeRule.onNodeWithText("Open review queue").performScrollTo().assertExists()
        composeRule.onAllNodesWithText("UniCortex", substring = false).onFirst().assertExists()
    }

    @Test fun warmEditorialThemeUsesTerracottaPrimaryInsteadOfViolet() {
        val observedPrimary = mutableStateOf(Color.Unspecified)
        composeRule.setContent {
            UniDesignTheme {
                val primary = MaterialTheme.colorScheme.primary
                SideEffect { observedPrimary.value = primary }
                TextForThemeTest()
            }
        }
        composeRule.runOnIdle {
            assert(observedPrimary.value == UniColors.Primary)
            assert(UniColors.Primary == Color(0xFFC24521))
        }
    }

    @Test fun darkThemeHasIndependentWarmSemanticMapping() {
        val observedBackground = mutableStateOf(Color.Unspecified)
        val observedPrimary = mutableStateOf(Color.Unspecified)
        composeRule.setContent {
            UniDesignTheme(darkTheme = true) {
                val background = MaterialTheme.colorScheme.background
                val primary = MaterialTheme.colorScheme.primary
                SideEffect {
                    observedBackground.value = background
                    observedPrimary.value = primary
                }
                TextForThemeTest()
            }
        }
        composeRule.runOnIdle {
            assert(observedBackground.value == UniColors.CanvasDark)
            assert(observedPrimary.value == UniColors.PrimaryDark)
        }
    }

    @Test fun businessSpaceUsesUniDesignConceptsAndLabelsSyntheticState() {
        composeRule.setContent { UniDesignTheme { DashboardScreen(ShowcaseWindowClass.Expanded) } }
        composeRule.onNodeWithText("Business Space").assertExists()
        composeRule.onNodeWithText("Workspace at a glance").assertExists()
        composeRule.onNodeWithText("Illustrative state · no connected product data").assertExists()
        composeRule.onNodeWithContentDescription("Active spaces: 4").assertExists()
        composeRule.onNodeWithText("Quick insights").assertExists()
        composeRule.onNodeWithText("Composed").assertExists()
        composeRule.onNodeWithText("L3 composition is a future governed capability; no generated layout is active here.").assertExists()
    }

    @Test fun assistantModesAreSavedPresentationStateAndRunExplainsHostBoundary() {
        val restorationTester = StateRestorationTester(composeRule)
        restorationTester.setContent { UniDesignTheme { DashboardScreen(ShowcaseWindowClass.Expanded) } }
        composeRule.onNodeWithText("Run", substring = false).performScrollTo().performClick()
        composeRule.onNodeWithText("Run hands off an approved intent. The host decides and confirms the outcome.").assertExists()
        restorationTester.emulateSavedInstanceStateRestore()
        composeRule.onNodeWithText("Run", substring = false).assertIsSelected()
        composeRule.onNodeWithText("Run hands off an approved intent. The host decides and confirms the outcome.").assertExists()
    }

    @Test fun businessSpaceContentRemainsAvailableAcrossWindowClasses() {
        val windowClass = mutableStateOf(ShowcaseWindowClass.Compact)
        composeRule.setContent {
            UniDesignTheme { DashboardScreen(windowClassOverride = windowClass.value) }
        }
        listOf(ShowcaseWindowClass.Compact, ShowcaseWindowClass.Medium, ShowcaseWindowClass.Expanded)
            .forEach { next ->
                composeRule.runOnIdle { windowClass.value = next }
                composeRule.onNodeWithTag("navigation-overview").performClick()
                composeRule.onNodeWithText("Workspace at a glance").assertExists()
                composeRule.onNodeWithContentDescription("Active spaces: 4").assertExists()
            }
    }

    @Test fun adaptationPreviewCanBeAcceptedAndRevertedWithoutLosingTaskContext() {
        composeRule.setContent { UniDesignTheme { DashboardScreen(ShowcaseWindowClass.Compact) } }
        composeRule.onNodeWithText("L2 · Focus preview").performScrollTo().performClick()
        composeRule.waitForIdle()
        composeRule.onNodeWithText("Preview status: Proposed").performScrollTo().assertExists()
        composeRule.onNodeWithText("Accept preview").performScrollTo().performClick()
        composeRule.waitForIdle()
        composeRule.onNodeWithText("Preview status: Accepted").performScrollTo().assertExists()
        composeRule.onNodeWithContentDescription("Current arrangement Focus, experience level L2", useUnmergedTree = true)
            .performScrollTo().assertExists()
        composeRule.onNodeWithText("Task: priority-review-01 · Selected: priority-context-01 · Progress: 40%")
            .performScrollTo().assertExists()
        composeRule.onNodeWithText("Revert layout").performScrollTo().performClick()
        composeRule.waitForIdle()
        composeRule.onNodeWithContentDescription("Current arrangement Workbench, experience level L0", useUnmergedTree = true)
            .performScrollTo().assertExists()
    }

    @Test fun compactDrawerOpensFromHeaderSelectsDestinationAndCloses() {
        composeRule.setContent { UniDesignTheme { DashboardScreen(ShowcaseWindowClass.Compact) } }
        composeRule.onNodeWithTag("open-side-navigation").assertExists().assertHasClickAction()
        composeRule.onNodeWithTag("drawer-navigation-workspace").assertDoesNotExist()

        composeRule.onNodeWithTag("open-side-navigation").performClick()
        composeRule.waitForIdle()
        composeRule.onNodeWithTag("drawer-navigation-overview").assertIsSelected()

        composeRule.onNodeWithTag("drawer-navigation-workspace").performClick()
        composeRule.waitForIdle()
        composeRule.onNodeWithTag("drawer-navigation-workspace").assertDoesNotExist()
        composeRule.onNodeWithTag("navigation-workspace").assertIsSelected()
    }

    @Test fun compactDrawerCloseButtonClosesDrawerAndPreservesSelection() {
        composeRule.setContent { UniDesignTheme { DashboardScreen(ShowcaseWindowClass.Compact) } }
        composeRule.onNodeWithTag("open-side-navigation").performClick()
        composeRule.waitForIdle()
        composeRule.onNodeWithTag("close-side-navigation").performClick()
        composeRule.waitForIdle()
        composeRule.onNodeWithTag("close-side-navigation").assertDoesNotExist()
        composeRule.onNodeWithTag("navigation-overview").assertIsSelected()
    }

    @Test fun expandedSidebarSwitchesAllDestinationsAndUpdatesContent() {
        composeRule.setContent { UniDesignTheme { DashboardScreen(ShowcaseWindowClass.Expanded) } }
        composeRule.onNodeWithTag("navigation-apps").performScrollTo().performClick()
        composeRule.onNodeWithTag("navigation-apps").assertIsSelected()
        composeRule.onNodeWithText("Open learning operations specimen").performScrollTo().assertExists()

        composeRule.onNodeWithTag("navigation-system").performScrollTo().performClick()
        composeRule.onNodeWithTag("navigation-system").assertIsSelected()
        composeRule.onNodeWithText("Design tokens, accessibility and conformance status.").performScrollTo().assertExists()
    }

    @Test fun deepLinkInitialDestinationOpensSystemSettingsAndOfflinePreview() {
        composeRule.setContent {
            UniDesignTheme {
                DashboardScreen(
                    windowClassOverride = ShowcaseWindowClass.Compact,
                    initialDestinationId = "system"
                )
            }
        }
        composeRule.onNodeWithTag("dashboard-pull-to-refresh").assertExists()
        composeRule.onNodeWithTag("navigation-system").assertIsSelected()
        composeRule.onNodeWithText("Showcase preferences").performScrollTo().assertExists()
        composeRule.onNodeWithText("Preview offline state").performScrollTo().performClick()
        composeRule.onNodeWithTag("uni-state-card-offline").performScrollTo().assertExists()
        composeRule.onNodeWithTag("uni-data-table").performScrollTo().assertExists()
    }

    @Test fun sideNavigationRemainsReachableAndScrollableAtLargeFontScale() {
        composeRule.setContent {
            CompositionLocalProvider(LocalDensity provides Density(LocalDensity.current.density, fontScale = 2f)) {
                UniDesignTheme { DashboardScreen(ShowcaseWindowClass.Compact) }
            }
        }
        composeRule.onNodeWithTag("open-side-navigation").performClick()
        composeRule.waitForIdle()
        composeRule.onNodeWithTag("drawer-navigation-system").performScrollTo().performClick()
        composeRule.waitForIdle()
        composeRule.onNodeWithTag("navigation-system").assertIsSelected()
    }

    @Test fun intelligenceTab_renders2x2PhaseGridAndSwitchesPhases() {
        composeRule.setContent { UniDesignTheme { DashboardScreen(ShowcaseWindowClass.Compact) } }
        composeRule.onNodeWithTag("navigation-intelligence").performClick()
        composeRule.waitForIdle()

        listOf(
            "intelligence-phase-Parsing" to "1. Parse",
            "intelligence-phase-CheckingEvidence" to "2. Check",
            "intelligence-phase-DraftingPlan" to "3. Draft",
            "intelligence-phase-AwaitingApproval" to "4. Gate"
        ).forEach { (tag, label) ->
            composeRule.onNodeWithTag(tag).performScrollTo().assertExists()
            composeRule.onNodeWithText(label).assertExists()
        }

        composeRule.onNodeWithTag("intelligence-phase-AwaitingApproval").performClick()
        composeRule.onNodeWithText("Host confirmation required before any commit").performScrollTo().assertExists()
    }

    @Test fun searchBar_focusesFiltersLiveAndCancelClearsQuery() {
        composeRule.setContent { UniDesignTheme { DashboardScreen(ShowcaseWindowClass.Compact) } }
        composeRule.onNodeWithTag("search-input").performClick()
        composeRule.onNodeWithTag("search-cancel-button").assertExists()

        composeRule.onNodeWithTag("search-input").performTextInput("UniCortex")
        composeRule.onNodeWithTag("search-results-panel").assertExists()
        composeRule.onAllNodesWithText("UniCortex", substring = false).onFirst().assertExists()

        composeRule.onNodeWithTag("search-cancel-button").performClick()
        composeRule.waitForIdle()
        composeRule.onNodeWithTag("search-results-panel").assertDoesNotExist()
    }

    @Test fun dashboard_darkThemeRmx3998_rendersSearchFocusAndHoldConfirm() {
        composeRule.setContent {
            val currentDensity = LocalDensity.current
            CompositionLocalProvider(
                LocalDensity provides Density(
                    density = currentDensity.density,
                    fontScale = 1.3f
                )
            ) {
                UniDesignTheme(darkTheme = true) {
                    DashboardScreen(ShowcaseWindowClass.Compact, reducedMotion = true)
                }
            }
        }

        composeRule.onNodeWithTag("search-input").performClick()
        composeRule.onNodeWithTag("search-cancel-button").assertExists()
        composeRule.onNodeWithTag("search-input").performTextInput("IMEI")
        composeRule.onNodeWithTag("search-results-panel").assertExists()
        composeRule.onNodeWithTag("search-cancel-button").performClick()

        composeRule.onNodeWithTag("overview-hold-confirm").performScrollTo().performClick()
        composeRule.onNodeWithTag("undo-toast-banner").assertExists()
        composeRule.onNodeWithTag("undo-toast-action").performClick()
        composeRule.onNodeWithTag("undo-toast-banner").assertDoesNotExist()
    }

}


class DashboardActivityRestorationTest {
    @get:Rule val composeRule = createAndroidComposeRule<MainActivity>()

    @Test fun selectedDestinationFeedbackAndScrollRestoreAfterActivityRecreation() {
        composeRule.onNodeWithText("Open review queue").performScrollTo().performClick()
        composeRule.onNodeWithTag("navigation-workspace").performClick()
        composeRule.onNodeWithTag("navigation-workspace").assertIsSelected()

        composeRule.activityRule.scenario.recreate()

        composeRule.onNodeWithTag("navigation-workspace").assertIsSelected()
        composeRule.onNodeWithTag("navigation-overview").performClick()
        composeRule.onNodeWithText("Review queue opened").performScrollTo().assertExists()

        composeRule.onAllNodesWithText("Experience level").onLast().performScrollTo()
        composeRule.activityRule.scenario.recreate()
        composeRule.onAllNodesWithText("Experience level").onLast().assertIsDisplayed()
    }
}

@androidx.compose.runtime.Composable
private fun TextForThemeTest() { Text("Theme test") }
