package com.unidesign.showcase

import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.unit.Density
import com.unidesign.showcase.ui.DashboardScreen
import com.unidesign.showcase.ui.ShowcaseWindowClass
import com.unidesign.showcase.ui.components.UniAreaChartCard
import com.unidesign.showcase.ui.components.UniChartPoint
import com.unidesign.showcase.ui.components.UniChartSeries
import com.unidesign.showcase.ui.theme.UniDesignTheme
import org.junit.Rule
import org.junit.Test

/**
 * Part 21 Performance, Recomposition Stability, and Low-End Tight-Density Contract Tests.
 */
class PerformanceAndJankContractTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun switchingChartRangesTriggersBoundedRecompositions() {
        var recompositions = 0
        composeRule.setContent {
            SideEffect { recompositions += 1 }
            UniDesignTheme {
                UniAreaChartCard(
                    title = "Perf benchmark",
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
        composeRule.waitForIdle()
        val baseline = recompositions
        composeRule.onNodeWithTag("chart-range-30D").performClick()
        composeRule.waitForIdle()
        assert(recompositions - baseline <= 3) {
            "Expected bounded recomposition delta <= 3, observed ${recompositions - baseline}"
        }
    }

    @Test
    fun compactTightDensitySurvivesFullTabSweepWithoutCrash() {
        composeRule.setContent {
            CompositionLocalProvider(LocalDensity provides Density(density = 1.5f, fontScale = 1.15f)) {
                UniDesignTheme {
                    DashboardScreen(
                        windowClassOverride = ShowcaseWindowClass.Compact,
                        reducedMotion = true
                    )
                }
            }
        }
        composeRule.onNodeWithTag("navigation-workspace").performClick()
        composeRule.onNodeWithTag("navigation-apps").performClick()
        composeRule.onNodeWithTag("navigation-intelligence").performClick()
        composeRule.onNodeWithTag("navigation-system").performClick()
        composeRule.onNodeWithText("Showcase preferences").performScrollTo().assertExists()
        composeRule.onNodeWithTag("navigation-overview").performClick()
        composeRule.onNodeWithText("Good morning").performScrollTo().assertExists()
    }
}
