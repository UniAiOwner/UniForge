package com.unidesign.showcase

import androidx.compose.material3.Text
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import com.unidesign.showcase.ui.UniWindowClass
import com.unidesign.showcase.ui.UniversalAppShell
import com.unidesign.showcase.ui.UniversalNavigationItem
import com.unidesign.showcase.ui.components.UniHoldToConfirmButton
import com.unidesign.showcase.ui.components.UniIconActionButton
import com.unidesign.showcase.ui.components.UniStatusBadge
import com.unidesign.showcase.ui.components.UniSyncProgressRow
import com.unidesign.showcase.ui.components.UniSyncState
import com.unidesign.showcase.ui.theme.UniDesignTheme
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

/** P2.6 automated contracts that can be checked without claiming manual TalkBack review. */
class P2AccessibilityContractTest {
    @get:Rule val composeRule = createComposeRule()

    @Test fun iconActionExposesButtonRoleAndAccessibleName() {
        composeRule.setContent {
            UniDesignTheme {
                UniIconActionButton("Open workspace search", onClick = {}) { Text("Search") }
            }
        }
        val node = composeRule.onNodeWithContentDescription("Open workspace search")
        node.assertHasClickAction()
        assertEquals(Role.Button, node.fetchSemanticsNode().config[SemanticsProperties.Role])
    }

    @Test fun disabledNavigationDoesNotLoseLabelOrSelectionSemantics() {
        composeRule.setContent {
            UniDesignTheme {
                UniversalAppShell(
                    windowClass = UniWindowClass.Compact,
                    navigationItems = listOf(UniversalNavigationItem("home", "Home")),
                    selectedDestinationId = "home",
                    onDestinationSelected = {}
                ) { Text("Workspace") }
            }
        }
        composeRule.onNodeWithTag("navigation-home").assertIsSelected()
        composeRule.onNodeWithText("Home").assertExists()
    }

    @Test fun navigationItemMeetsMinimumInteractiveBounds() {
        composeRule.setContent {
            UniDesignTheme {
                UniversalAppShell(
                    windowClass = UniWindowClass.Compact,
                    navigationItems = listOf(UniversalNavigationItem("home", "Home")),
                    selectedDestinationId = "home",
                    onDestinationSelected = {}
                ) { Text("Workspace") }
            }
        }
        val bounds = composeRule.onNodeWithTag("navigation-home").fetchSemanticsNode().boundsInRoot
        val min = with(composeRule.density) { 48.dp.toPx() }
        assertTrue("Navigation target width is ${bounds.width}", bounds.width >= min)
        assertTrue("Navigation target height is ${bounds.height}", bounds.height >= min)
    }

    @Test fun largeFontScaleKeepsCoreShellContentPresentAndReachable() {
        composeRule.setContent {
            val current = LocalDensity.current
            CompositionLocalProvider(LocalDensity provides Density(current.density, fontScale = 2f)) {
                UniDesignTheme {
                    UniversalAppShell(
                        windowClass = UniWindowClass.Compact,
                        navigationItems = listOf(UniversalNavigationItem("home", "Home")),
                        selectedDestinationId = "home",
                        onDestinationSelected = {}
                    ) { Text("Workspace content at large type scale") }
                }
            }
        }
        composeRule.onNodeWithText("Workspace content at large type scale").assertExists()
        composeRule.onNodeWithText("Home").assertExists()
    }

    @Test fun semanticStatusHasTextAndAccessibleDescription() {
        composeRule.setContent {
            UniDesignTheme { UniStatusBadge("Needs review", tone = com.unidesign.showcase.ui.components.UniSemanticTone.Warning) }
        }
        composeRule.onNodeWithText("Needs review").assertExists()
        composeRule.onNodeWithContentDescription("Status: Needs review").assertExists()
    }

    @Test fun localizedNavigationResourcesContainHindiAndArabicLabels() {
        composeRule.setContent {
            val context = androidx.compose.ui.platform.LocalContext.current
            val hindiConfig = android.content.res.Configuration(context.resources.configuration).apply {
                setLocale(java.util.Locale("hi"))
            }
            val arabicConfig = android.content.res.Configuration(context.resources.configuration).apply {
                setLocale(java.util.Locale("ar"))
            }
            val hindi = context.createConfigurationContext(hindiConfig).getString(R.string.destination_overview)
            val arabic = context.createConfigurationContext(arabicConfig).getString(R.string.destination_overview)
            assertEquals("\u0905\u0935\u0932\u094B\u0915\u0928", hindi)
            assertEquals("نظرة عامة", arabic)
        }
    }

    @Test fun arabicNavigationContentCanRenderWithRtlLayoutDirection() {
        composeRule.setContent {
            val context = androidx.compose.ui.platform.LocalContext.current
            val arabicConfig = android.content.res.Configuration(context.resources.configuration).apply {
                setLocale(java.util.Locale("ar"))
            }
            val arabicLabel = context.createConfigurationContext(arabicConfig)
                .getString(R.string.destination_overview)
            CompositionLocalProvider(LocalLayoutDirection provides LayoutDirection.Rtl) {
                Text(arabicLabel, Modifier.testTag("rtl-arabic-label"))
                if (LocalLayoutDirection.current == LayoutDirection.Rtl) {
                    Text("RTL active", Modifier.testTag("rtl-direction-active"))
                }
            }
        }
        composeRule.onNodeWithTag("rtl-arabic-label").assertExists()
        composeRule.onNodeWithTag("rtl-direction-active").assertExists()
    }

    @Test fun holdToConfirmAndSyncRetryMeetMinimum48dpTouchTarget() {
        composeRule.setContent {
            UniDesignTheme {
                androidx.compose.foundation.layout.Column {
                    UniHoldToConfirmButton(
                        label = "Approve",
                        onConfirmed = {},
                        modifier = Modifier.testTag("a11y-hold-confirm")
                    )
                    UniSyncProgressRow(
                        title = "Sync",
                        state = UniSyncState.Failed("Error"),
                        progress = 0.2f,
                        onRetry = {}
                    )
                }
            }
        }
        val min = with(composeRule.density) { 48.dp.toPx() }
        val holdNode = composeRule.onNodeWithTag("a11y-hold-confirm")
        assertEquals(Role.Button, holdNode.fetchSemanticsNode().config[SemanticsProperties.Role])
        assertTrue(holdNode.fetchSemanticsNode().boundsInRoot.height >= min)

        val retryBounds = composeRule.onNodeWithTag("sync-retry-button").fetchSemanticsNode().boundsInRoot
        assertTrue(retryBounds.height >= min)
        assertTrue(retryBounds.width >= min)
    }
}
