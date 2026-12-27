package com.unidesign.showcase.runtime

import dev.uniforge.uniui.runtime.*

import androidx.compose.material3.Text
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import dev.uniforge.uniui.runtime.adaptation.Arrangement
import dev.uniforge.uniui.runtime.adaptation.ExperienceLevel
import dev.uniforge.uniui.tokens.UniDesignTheme
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class UniAerRuntimeRenderJvmTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun safeAdaptiveComponentRenderer_executesNullL0AndRealL2ComponentComposition() {
        val l0Plan = buildRenderPlan(
            targetLevel = ExperienceLevel.L0,
            targetArrangement = Arrangement.Workbench,
            ops = emptyList()
        ).getOrThrow()

        val l2Plan = buildRenderPlan(
            targetLevel = ExperienceLevel.L2,
            targetArrangement = Arrangement.Focus,
            ops = listOf(
                NormalizedOperation(
                    operationId = "op-1",
                    opType = OperationType.PRIORITIZE,
                    targetComponentId = "UniPanel",
                    targetRecordId = "panel-1",
                    variant = "Elevated",
                    priorityRank = 1
                ),
                NormalizedOperation(
                    operationId = "op-2",
                    opType = OperationType.ANNOTATE,
                    targetComponentId = "UniStatusBadge",
                    targetRecordId = "panel-1",
                    annotationText = "Priority Focus"
                )
            )
        ).getOrThrow()

        var activePlan by mutableStateOf<RenderPlan?>(null)
        composeRule.setContent {
            UniDesignTheme {
                SafeAdaptiveComponentRenderer(
                    renderPlan = activePlan,
                    fallbackL0 = { Text("L0_BASELINE") },
                    recordTitle = { id -> "Panel:$id" }
                )
            }
        }

        // 1. Null plan -> L0 fallback
        composeRule.onNodeWithText("L0_BASELINE").assertIsDisplayed()

        // 2. Explicit L0 plan -> L0 fallback
        composeRule.runOnIdle { activePlan = l0Plan }
        composeRule.onNodeWithText("L0_BASELINE").assertIsDisplayed()

        // 3. L2 plan -> renders real UniPanel + UniStatusBadge
        composeRule.runOnIdle { activePlan = l2Plan }
        composeRule.onNodeWithText("Panel:panel-1").assertIsDisplayed()
        composeRule.onNodeWithText("Priority Focus").assertIsDisplayed()
    }
}
