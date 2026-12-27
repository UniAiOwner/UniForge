package com.unidesign.showcase.runtime

import dev.uniforge.uniui.runtime.*

import dev.uniforge.uniui.runtime.adaptation.Arrangement
import dev.uniforge.uniui.runtime.adaptation.ContinuityState
import dev.uniforge.uniui.runtime.adaptation.ExperienceLevel
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors

class RuntimeEventBusTest {

    @Test
    fun `distinct helpers record all six RuntimeEventType variants in order`() {
        val bus = RuntimeEventBus()

        bus.emitProposed("prop-1", "task-1", ExperienceLevel.L2, "Proposal received", 100L)
        bus.emitApproved("prop-1", "task-1", ExperienceLevel.L2, "Proposal admitted", 200L)
        bus.emitRendered("prop-1", "task-1", ExperienceLevel.L2, "RenderPlan applied", 300L)
        bus.emitHostConfirmed("prop-1", "task-1", ExperienceLevel.L2, "Host confirmed", 400L)
        bus.emitReverted("prop-1", "task-1", "User reverted", 500L)
        bus.emitFailed("prop-2", "task-1", "Validation failed", 600L)

        val snapshot = bus.snapshot()
        assertEquals(
            listOf(
                RuntimeEventType.PROPOSED,
                RuntimeEventType.APPROVED,
                RuntimeEventType.RENDERED,
                RuntimeEventType.HOST_CONFIRMED,
                RuntimeEventType.REVERTED,
                RuntimeEventType.FAILED
            ),
            snapshot.map { it.eventType }
        )
        assertEquals(listOf(100L, 200L, 300L, 400L, 500L, 600L), snapshot.map { it.timestampEpochMs })
    }

    @Test
    fun `concurrent emissions are thread-safe and snapshot is isolated`() {
        val bus = RuntimeEventBus()
        val threads = 8
        val perThread = 25
        val pool = Executors.newFixedThreadPool(threads)
        val latch = CountDownLatch(threads)

        for (t in 0 until threads) {
            pool.submit {
                try {
                    for (i in 0 until perThread) {
                        bus.emitProposed("prop-$t-$i", "task-concurrent", ExperienceLevel.L1, "Concurrent", i.toLong())
                    }
                } finally {
                    latch.countDown()
                }
            }
        }
        latch.await()
        pool.shutdown()

        val snapshot = bus.snapshot()
        assertEquals(threads * perThread, snapshot.size)
    }

    @Test
    fun `buildUserExplanation references only level proposalId and reversal path without raw PII`() {
        val bus = RuntimeEventBus()
        val piiDraft = "Patient John Doe Aadhaar 1234-5678-9012 phone +919876543210"
        val activeState = UniAerRuntimeState(
            activeLevel = ExperienceLevel.L2,
            activeArrangement = Arrangement.Focus,
            activeProposalId = "prop-safe-42",
            continuity = ContinuityState(
                taskReference = "secret-task-id-999",
                selectedItemId = "secret-item-77",
                draft = piiDraft,
                scrollPosition = 10,
                progress = 0.5f
            )
        )

        val activeExplanation = bus.buildUserExplanation(activeState)
        assertTrue(activeExplanation.contains("L2"))
        assertTrue(activeExplanation.contains("prop-safe-42"))
        assertTrue(activeExplanation.contains("L0"))
        assertFalse(activeExplanation.contains("John Doe"))
        assertFalse(activeExplanation.contains("1234-5678-9012"))
        assertFalse(activeExplanation.contains("secret-task-id-999"))
        assertFalse(activeExplanation.contains("secret-item-77"))

        val l0State = activeState.copy(
            activeLevel = ExperienceLevel.L0,
            activeArrangement = Arrangement.Workbench,
            activeProposalId = null
        )
        val l0Explanation = bus.buildUserExplanation(l0State)
        assertTrue(l0Explanation.contains("L0"))
        assertFalse(l0Explanation.contains("John Doe"))
    }
}
