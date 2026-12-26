package com.unidesign.showcase

import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.requiredWidth
import androidx.compose.material3.DrawerValue
import androidx.compose.material3.Text
import androidx.compose.material3.rememberDrawerState
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import kotlinx.coroutines.launch
import com.unidesign.showcase.ui.ShowcaseWindowClass
import com.unidesign.showcase.ui.UniversalAppShell
import com.unidesign.showcase.ui.UniversalNavigationItem
import com.unidesign.showcase.ui.theme.UniDesignTheme
import org.junit.Rule
import org.junit.Test

class UniversalAppShellTest {
    @get:Rule val composeRule = createComposeRule()

    private val destinations = listOf(
        UniversalNavigationItem("home", "Home", "H"),
        UniversalNavigationItem("work", "Work", "W")
    )

    @Test fun compactShellShowsBottomNavigationAndDispatchesSelection() {
        val selected = mutableStateOf("home")
        composeRule.setContent {
            UniDesignTheme {
                UniversalAppShell(
                    windowClass = ShowcaseWindowClass.Compact,
                    navigationItems = destinations,
                    selectedDestinationId = selected.value,
                    onDestinationSelected = { selected.value = it }
                ) { Text("Workspace content") }
            }
        }

        composeRule.onNodeWithTag("navigation-home").assertIsSelected()
        composeRule.onNodeWithTag("navigation-work").performClick()
        composeRule.runOnIdle { assert(selected.value == "work") }
        composeRule.onNodeWithTag("navigation-work").assertIsSelected()
        composeRule.onNodeWithText("Workspace content").assertExists()
    }

    @Test fun mediumShellUsesRailAndRetainsHostContent() {
        composeRule.setContent {
            UniDesignTheme {
                UniversalAppShell(
                    windowClass = ShowcaseWindowClass.Medium,
                    navigationItems = destinations,
                    selectedDestinationId = "home",
                    onDestinationSelected = {}
                ) { Text("Medium workspace") }
            }
        }
        composeRule.onNodeWithTag("navigation-home").assertExists()
        composeRule.onNodeWithText("Medium workspace").assertExists()
    }

    @Test fun expandedShellSupportsOptionalHeaderAndContextPanel() {
        composeRule.setContent {
            UniDesignTheme {
                UniversalAppShell(
                    windowClass = ShowcaseWindowClass.Expanded,
                    navigationItems = destinations,
                    selectedDestinationId = "home",
                    onDestinationSelected = {},
                    header = { Text("Product header slot") },
                    contextualPanel = { Text("Contextual assistant slot") }
                ) { Text("Expanded workspace") }
            }
        }
        composeRule.onNodeWithText("Product header slot").assertExists()
        composeRule.onNodeWithText("Contextual assistant slot").assertExists()
        composeRule.onNodeWithText("Expanded workspace").assertExists()
    }

    @Test fun shellWorksWithoutOptionalSlots() {
        composeRule.setContent {
            UniDesignTheme {
                UniversalAppShell(
                    windowClass = ShowcaseWindowClass.Expanded,
                    navigationItems = emptyList(),
                    selectedDestinationId = "",
                    onDestinationSelected = {}
                ) { Text("Minimal host") }
            }
        }
        composeRule.onNodeWithText("Minimal host").assertExists()
    }
    @Test fun contextualPanelStacksWhenWorkspaceWidthIsInsufficient() {
        composeRule.setContent {
            UniDesignTheme {
                UniversalAppShell(
                    windowClass = ShowcaseWindowClass.Compact,
                    navigationItems = destinations,
                    selectedDestinationId = "home",
                    onDestinationSelected = {},
                    contextualPanel = { Text("Stacked context") }
                ) { Text("Narrow workspace") }
            }
        }
        composeRule.onNodeWithTag("contextual-panel-stacked").assertExists()
        composeRule.onNodeWithText("Stacked context").assertExists()
    }

    @Test fun contextualPanelUsesSideSlotWhenWorkspaceWidthPermits() {
        composeRule.setContent {
            UniDesignTheme {
                UniversalAppShell(
                    windowClass = ShowcaseWindowClass.Expanded,
                    navigationItems = destinations,
                    selectedDestinationId = "home",
                    onDestinationSelected = {},
                    modifier = Modifier.requiredWidth(1100.dp).height(800.dp),
                    contextualPanel = { Text("Side context") }
                ) { Text("Wide workspace") }
            }
        }
        composeRule.onNodeWithTag("contextual-panel-side").assertExists()
        composeRule.onNodeWithText("Side context").assertExists()
    }

    @Test fun expandedShellSidebarDispatchesSelectionAndRendersHeaderAndFooter() {
        val selected = mutableStateOf("home")
        composeRule.setContent {
            UniDesignTheme {
                UniversalAppShell(
                    windowClass = ShowcaseWindowClass.Expanded,
                    navigationItems = destinations,
                    selectedDestinationId = selected.value,
                    onDestinationSelected = { selected.value = it },
                    modifier = Modifier.requiredWidth(1100.dp).height(800.dp),
                    navigationHeader = { Text("Sidebar Header") },
                    navigationFooter = { Text("Sidebar Footer") }
                ) { Text("Expanded content") }
            }
        }
        composeRule.onNodeWithText("Sidebar Header").assertExists()
        composeRule.onNodeWithText("Sidebar Footer").assertExists()
        composeRule.onNodeWithTag("navigation-home").assertIsSelected()
        composeRule.onNodeWithTag("navigation-work").performClick()
        composeRule.runOnIdle { assert(selected.value == "work") }
        composeRule.onNodeWithTag("navigation-work").assertIsSelected()
    }

    @Test fun compactDrawerOpensSelectsDestinationAndCloses() {
        val selected = mutableStateOf("home")
        lateinit var drawerState: androidx.compose.material3.DrawerState
        lateinit var scope: kotlinx.coroutines.CoroutineScope
        composeRule.setContent {
            drawerState = rememberDrawerState(DrawerValue.Closed)
            scope = rememberCoroutineScope()
            UniDesignTheme {
                UniversalAppShell(
                    windowClass = ShowcaseWindowClass.Compact,
                    navigationItems = destinations,
                    selectedDestinationId = selected.value,
                    onDestinationSelected = { selected.value = it },
                    drawerState = drawerState,
                    navigationHeader = { Text("Drawer Brand") }
                ) { Text("Compact body") }
            }
        }
        composeRule.onNodeWithTag("drawer-navigation-home").assertDoesNotExist()
        composeRule.onNodeWithTag("close-side-navigation").assertDoesNotExist()

        composeRule.runOnIdle { scope.launch { drawerState.open() } }
        composeRule.waitForIdle()
        composeRule.onNodeWithTag("drawer-navigation-home").assertIsSelected()
        composeRule.onNodeWithText("Drawer Brand").assertExists()

        composeRule.onNodeWithTag("drawer-navigation-work").performClick()
        composeRule.waitForIdle()
        composeRule.runOnIdle {
            assert(selected.value == "work")
            assert(drawerState.isClosed)
        }
        composeRule.onNodeWithTag("drawer-navigation-work").assertDoesNotExist()
        composeRule.onNodeWithTag("navigation-work").assertIsSelected()
    }

    @Test fun compactDrawerCloseButtonDismissesDrawerWithoutChangingSelection() {
        val selected = mutableStateOf("home")
        lateinit var drawerState: androidx.compose.material3.DrawerState
        composeRule.setContent {
            drawerState = rememberDrawerState(DrawerValue.Open)
            UniDesignTheme {
                UniversalAppShell(
                    windowClass = ShowcaseWindowClass.Compact,
                    navigationItems = destinations,
                    selectedDestinationId = selected.value,
                    onDestinationSelected = { selected.value = it },
                    drawerState = drawerState
                ) { Text("Compact body") }
            }
        }
        composeRule.waitForIdle()
        composeRule.onNodeWithTag("close-side-navigation").performClick()
        composeRule.waitForIdle()
        composeRule.runOnIdle {
            assert(drawerState.isClosed)
            assert(selected.value == "home")
        }
        composeRule.onNodeWithTag("navigation-home").assertIsSelected()
    }

    @Test fun expandedSidebarRemainsScrollableAndSelectableAtLargeFontScale() {
        val selected = mutableStateOf("home")
        val fiveItems = listOf(
            UniversalNavigationItem("home", "Home", "H", section = "Primary"),
            UniversalNavigationItem("work", "Workspace", "W", section = "Primary"),
            UniversalNavigationItem("apps", "Applications", "A", section = "Primary"),
            UniversalNavigationItem("ai", "Intelligence", "I", section = "Secondary", badge = "L0–L2"),
            UniversalNavigationItem("sys", "System Settings", "S", section = "Secondary")
        )
        composeRule.setContent {
            CompositionLocalProvider(LocalDensity provides Density(LocalDensity.current.density, fontScale = 2f)) {
                UniDesignTheme {
                    UniversalAppShell(
                        windowClass = ShowcaseWindowClass.Expanded,
                        navigationItems = fiveItems,
                        selectedDestinationId = selected.value,
                        onDestinationSelected = { selected.value = it },
                        modifier = Modifier.requiredWidth(1100.dp).height(340.dp),
                        navigationHeader = { Text("Brand") },
                        navigationFooter = { Text("Footer End") }
                    ) { Text("Body") }
                }
            }
        }
        composeRule.onNodeWithTag("navigation-sys").performScrollTo().performClick()
        composeRule.runOnIdle { assert(selected.value == "sys") }
        composeRule.onNodeWithTag("navigation-sys").assertIsSelected()
        composeRule.onNodeWithText("Footer End").performScrollTo().assertExists()
    }

}
