package com.unidesign.showcase.runtime

import dev.uniforge.uniui.runtime.*

import dev.uniforge.uniui.runtime.adaptation.Arrangement
import dev.uniforge.uniui.runtime.adaptation.ContinuityState
import dev.uniforge.uniui.runtime.adaptation.ExperienceLevel
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ExperienceStateStoreTest {

    private val sampleContinuity = ContinuityState(
        taskReference = "task-invoice-99",
        selectedItemId = "item-42",
        draft = "Customer requested GST split",
        scrollPosition = 180,
        progress = 0.75f,
        criticalInputActive = true
    )

    private val sampleOp = NormalizedOperation(
        operationId = "op-01",
        opType = OperationType.PRIORITIZE,
        targetComponentId = "UniPanel",
        targetRecordId = "item-42",
        variant = "Elevated",
        priorityRank = 1
    )

    @Test
    fun `preserveContinuity updates ContinuityState without altering active layout`() {
        val initial = UniAerRuntimeState(
            activeLevel = ExperienceLevel.L1,
            activeArrangement = Arrangement.Review,
            activeProposalId = "prop-10",
            activeOperations = listOf(sampleOp)
        )

        val updated = ExperienceStateStore.preserveContinuity(initial, sampleContinuity)

        assertEquals(sampleContinuity, updated.continuity)
        assertEquals(ExperienceLevel.L1, updated.activeLevel)
        assertEquals(Arrangement.Review, updated.activeArrangement)
        assertEquals("prop-10", updated.activeProposalId)
        assertEquals(listOf(sampleOp), updated.activeOperations)
    }

    @Test
    fun `applyAdmitted transitions to adaptive state while preserving ContinuityState`() {
        val initial = UniAerRuntimeState(continuity = sampleContinuity)

        val applied = ExperienceStateStore.applyAdmitted(
            state = initial,
            proposalId = "prop-77",
            level = ExperienceLevel.L2,
            arrangement = Arrangement.Focus,
            ops = listOf(sampleOp),
            nowEpochMs = 12_000L
        )

        assertEquals(ExperienceLevel.L2, applied.activeLevel)
        assertEquals(Arrangement.Focus, applied.activeArrangement)
        assertEquals("prop-77", applied.activeProposalId)
        assertEquals(listOf(sampleOp), applied.activeOperations)
        assertEquals(12_000L, applied.lastTransitionEpochMs)
        assertEquals(sampleContinuity, applied.continuity)
        assertEquals(RuntimeEventType.RENDERED, applied.events.single().eventType)
        assertEquals("prop-77", applied.events.single().proposalId)
    }

    @Test
    fun `revertToL0 resets presentation to L0 Workbench and preserves ContinuityState`() {
        val active = ExperienceStateStore.applyAdmitted(
            state = UniAerRuntimeState(continuity = sampleContinuity),
            proposalId = "prop-77",
            level = ExperienceLevel.L2,
            arrangement = Arrangement.Focus,
            ops = listOf(sampleOp),
            nowEpochMs = 12_000L
        )

        val reverted = ExperienceStateStore.revertToL0(
            state = active,
            nowEpochMs = 15_000L
        )

        assertEquals(ExperienceLevel.L0, reverted.activeLevel)
        assertEquals(Arrangement.Workbench, reverted.activeArrangement)
        assertNull(reverted.activeProposalId)
        assertTrue(reverted.activeOperations.isEmpty())
        assertEquals(15_000L, reverted.lastTransitionEpochMs)
        assertEquals(sampleContinuity, reverted.continuity)
        assertEquals(2, reverted.events.size)
        val revertEvent = reverted.events.last()
        assertEquals(RuntimeEventType.REVERTED, revertEvent.eventType)
        assertEquals("prop-77", revertEvent.proposalId)
        assertEquals("User reverted to L0", revertEvent.detail)
        assertEquals(ExperienceLevel.L0, revertEvent.level)
    }
}
