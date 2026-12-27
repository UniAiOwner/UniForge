package com.unidesign.showcase.runtime

import dev.uniforge.uniui.runtime.*

import dev.uniforge.uniui.runtime.adaptation.Arrangement
import dev.uniforge.uniui.runtime.adaptation.ContinuityState
import dev.uniforge.uniui.runtime.adaptation.ExperienceLevel
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ContextBindingServiceTest {

    private val service = ContextBindingService()

    private fun stateWithTask(taskRef: String = "task-01") = UniAerRuntimeState(
        continuity = ContinuityState(taskRef, null, "", 0, 0f)
    )

    private fun sampleReport(
        level: ExperienceLevel = ExperienceLevel.L2,
        ops: List<NormalizedOperation> = listOf(
            NormalizedOperation("op-1", OperationType.PRIORITIZE, "UniPanel", "rec-1", variant = "Elevated", priorityRank = 1)
        )
    ) = RuntimeValidationReport(
        schemaVersion = "0.1.0",
        proposalId = "prop-01",
        proposalVersion = "0.1.0",
        catalogueVersion = "0.1.0",
        policyVersion = "0.1.0",
        targetLevel = level,
        targetArrangement = Arrangement.Focus,
        disposition = RuntimeDisposition.ACCEPT,
        normalizedOperations = ops
    )

    private fun freshContext(
        taskRef: String = "task-01",
        expiresAt: Long = 2000L,
        pinned: ExperienceLevel? = null,
        reducedMotion: Boolean = false,
        fontScale: Float = 1.0f,
        optOut: Boolean = false
    ) = RuntimeContextBinding(
        taskReference = taskRef,
        contextRevision = 1L,
        observedAtEpochMs = 500L,
        expiresAtEpochMs = expiresAt,
        windowClass = WindowClass.COMPACT,
        reducedMotion = reducedMotion,
        fontScale = fontScale,
        optOutInference = optOut,
        pinnedLevel = pinned
    )

    @Test
    fun `fresh matching context binds cleanly`() {
        val input = UniAerRuntimeInput(sampleReport(), freshContext(), nowEpochMs = 1000L)
        val res = service.bind(input, stateWithTask())
        assertTrue(res is ContextBindingResult.Bound)
    }

    @Test
    fun `expired or mismatched taskReference context fails closed`() {
        val expired = UniAerRuntimeInput(sampleReport(), freshContext(expiresAt = 900L), nowEpochMs = 1000L)
        val res1 = service.bind(expired, stateWithTask())
        assertEquals(RuntimeFailureClass.CONTEXT_STALE, (res1 as ContextBindingResult.Rejected).failureClass)

        val mismatched = UniAerRuntimeInput(sampleReport(), freshContext(taskRef = "other-task"), nowEpochMs = 1000L)
        val res2 = service.bind(mismatched, stateWithTask("task-01"))
        assertEquals(RuntimeFailureClass.CONTEXT_STALE, (res2 as ContextBindingResult.Rejected).failureClass)
    }

    @Test
    fun `explicit L0 pin and optOutInference block conflicting adaptations`() {
        val pinnedInput = UniAerRuntimeInput(sampleReport(level = ExperienceLevel.L2), freshContext(pinned = ExperienceLevel.L0), nowEpochMs = 1000L)
        assertTrue(service.bind(pinnedInput, stateWithTask()) is ContextBindingResult.Rejected)

        val optOutInput = UniAerRuntimeInput(sampleReport(), freshContext(optOut = true), nowEpochMs = 1000L)
        assertTrue(service.bind(optOutInput, stateWithTask(), usesInferredSignals = true) is ContextBindingResult.Rejected)
    }

    @Test
    fun `future observedAt and invalid or non-finite fontScale fail closed`() {
        val futureCtx = freshContext().copy(observedAtEpochMs = 5000L)
        val resFuture = service.bind(UniAerRuntimeInput(sampleReport(), futureCtx, nowEpochMs = 1000L), stateWithTask())
        assertEquals(RuntimeFailureClass.CONTEXT_STALE, (resFuture as ContextBindingResult.Rejected).failureClass)

        val nanFont = service.bind(UniAerRuntimeInput(sampleReport(), freshContext(fontScale = Float.NaN), nowEpochMs = 1000L), stateWithTask())
        assertEquals(RuntimeFailureClass.CONTEXT_STALE, (nanFont as ContextBindingResult.Rejected).failureClass)

        val hugeFont = service.bind(UniAerRuntimeInput(sampleReport(), freshContext(fontScale = 4.0f), nowEpochMs = 1000L), stateWithTask())
        assertEquals(RuntimeFailureClass.CONTEXT_STALE, (hugeFont as ContextBindingResult.Rejected).failureClass)
    }

    @Test
    fun `large fontScale blocks Compact variant and reducedMotion blocks L2 expand`() {
        val compactOp = NormalizedOperation("op-c", OperationType.VARIANT, "UniMetricCard", "m-1", variant = "Compact")
        val fontInput = UniAerRuntimeInput(sampleReport(ops = listOf(compactOp)), freshContext(fontScale = 1.6f), nowEpochMs = 1000L)
        assertTrue(service.bind(fontInput, stateWithTask()) is ContextBindingResult.Rejected)

        val expandOp = NormalizedOperation("op-e", OperationType.EXPAND, "UniPanel", "p-1", expanded = true)
        val motionInput = UniAerRuntimeInput(sampleReport(level = ExperienceLevel.L2, ops = listOf(expandOp)), freshContext(reducedMotion = true), nowEpochMs = 1000L)
        assertTrue(service.bind(motionInput, stateWithTask()) is ContextBindingResult.Rejected)
    }
}
