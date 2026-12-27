package com.unidesign.showcase.runtime

import dev.uniforge.uniui.runtime.*

import dev.uniforge.uniui.runtime.adaptation.Arrangement
import dev.uniforge.uniui.runtime.adaptation.ExperienceLevel
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SafeAdaptiveRendererTest {

    @Test
    fun `buildRenderPlan maps valid operations into deterministic RenderPlan`() {
        val ops = listOf(
            NormalizedOperation(
                operationId = "op-p2",
                opType = OperationType.PRIORITIZE,
                targetComponentId = "UniPanel",
                targetRecordId = "rec-02",
                priorityRank = 2
            ),
            NormalizedOperation(
                operationId = "op-p1",
                opType = OperationType.PRIORITIZE,
                targetComponentId = "UniPanel",
                targetRecordId = "rec-01",
                variant = "Elevated",
                priorityRank = 1
            ),
            NormalizedOperation(
                operationId = "op-var",
                opType = OperationType.VARIANT,
                targetComponentId = "UniCard",
                targetRecordId = "rec-01",
                variant = "Compact"
            ),
            NormalizedOperation(
                operationId = "op-ann",
                opType = OperationType.ANNOTATE,
                targetComponentId = "UniBadge",
                targetRecordId = "rec-01",
                annotationText = "Priority item"
            ),
            NormalizedOperation(
                operationId = "op-exp-1",
                opType = OperationType.EXPAND,
                targetComponentId = "UniAccordion",
                targetRecordId = "rec-01",
                expanded = true
            ),
            NormalizedOperation(
                operationId = "op-exp-2",
                opType = OperationType.EXPAND,
                targetComponentId = "UniAccordion",
                targetRecordId = "rec-03"
            ),
            NormalizedOperation(
                operationId = "op-col-2",
                opType = OperationType.COLLAPSE,
                targetComponentId = "UniAccordion",
                targetRecordId = "rec-03",
                expanded = false
            )
        )

        val result = buildRenderPlan(
            targetLevel = ExperienceLevel.L2,
            targetArrangement = Arrangement.Focus,
            ops = ops
        )

        assertTrue(result.isSuccess)
        val plan = result.getOrThrow()
        assertEquals(Arrangement.Focus, plan.arrangement)
        assertEquals(ExperienceLevel.L2, plan.level)
        assertEquals(listOf("rec-01", "rec-02"), plan.prioritizedRecordIds)
        assertEquals(mapOf("UniPanel" to "Elevated", "UniCard" to "Compact"), plan.componentVariants)
        assertEquals(mapOf("rec-01" to "Priority item"), plan.annotations)
        assertEquals(setOf("rec-01"), plan.expandedRecordIds)
    }

    @Test
    fun `buildRenderPlan fails closed on missing or negative priorityRank`() {
        val missingRank = NormalizedOperation(
            operationId = "op-missing-rank",
            opType = OperationType.PRIORITIZE,
            targetComponentId = "UniPanel",
            targetRecordId = "rec-01",
            priorityRank = null
        )
        val negativeRank = missingRank.copy(operationId = "op-neg-rank", priorityRank = -1)

        assertTrue(buildRenderPlan(ExperienceLevel.L1, Arrangement.Focus, listOf(missingRank)).isFailure)
        assertTrue(buildRenderPlan(ExperienceLevel.L1, Arrangement.Focus, listOf(negativeRank)).isFailure)
    }

    @Test
    fun `buildRenderPlan fails closed on malformed variant annotation group or expand state`() {
        val missingVariant = NormalizedOperation(
            operationId = "op-var-bad",
            opType = OperationType.VARIANT,
            targetComponentId = "UniCard",
            targetRecordId = "rec-01",
            variant = null
        )
        val blankAnnotation = NormalizedOperation(
            operationId = "op-ann-bad",
            opType = OperationType.ANNOTATE,
            targetComponentId = "UniBadge",
            targetRecordId = "rec-01",
            annotationText = "   "
        )
        val contradictoryExpand = NormalizedOperation(
            operationId = "op-exp-bad",
            opType = OperationType.EXPAND,
            targetComponentId = "UniAccordion",
            targetRecordId = "rec-01",
            expanded = false
        )
        val nonReversible = NormalizedOperation(
            operationId = "op-nonrev",
            opType = OperationType.ANNOTATE,
            targetComponentId = "UniBadge",
            targetRecordId = "rec-01",
            annotationText = "Note",
            reversible = false
        )
        val missingGroupKey = NormalizedOperation(
            operationId = "op-grp-bad",
            opType = OperationType.GROUP,
            targetComponentId = "UniList",
            targetRecordId = "rec-01",
            groupKey = ""
        )

        assertTrue(buildRenderPlan(ExperienceLevel.L1, Arrangement.Focus, listOf(missingVariant)).isFailure)
        assertTrue(buildRenderPlan(ExperienceLevel.L1, Arrangement.Focus, listOf(blankAnnotation)).isFailure)
        assertTrue(buildRenderPlan(ExperienceLevel.L1, Arrangement.Focus, listOf(contradictoryExpand)).isFailure)
        assertTrue(buildRenderPlan(ExperienceLevel.L1, Arrangement.Focus, listOf(nonReversible)).isFailure)
        assertTrue(buildRenderPlan(ExperienceLevel.L1, Arrangement.Focus, listOf(missingGroupKey)).isFailure)
    }

    @Test
    fun `buildRenderPlan normalizes L0 arrangement to Workbench`() {
        val result = buildRenderPlan(
            targetLevel = ExperienceLevel.L0,
            targetArrangement = Arrangement.Focus,
            ops = emptyList()
        )
        assertTrue(result.isSuccess)
        val plan = result.getOrThrow()
        assertEquals(ExperienceLevel.L0, plan.level)
        assertEquals(Arrangement.Workbench, plan.arrangement)
        assertFalse(plan.prioritizedRecordIds.isNotEmpty())
    }
}
