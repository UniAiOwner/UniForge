package com.unidesign.showcase.runtime

import dev.uniforge.uniui.runtime.*

import dev.uniforge.uniui.runtime.adaptation.Arrangement
import dev.uniforge.uniui.runtime.adaptation.ContinuityState
import dev.uniforge.uniui.runtime.adaptation.ExperienceLevel
import java.io.File
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class UniAerEngineTest {

    private fun loadEngine(): UniAerEngine {
        val candidates = listOf(
            File("specs/catalogue/p2_component_catalogue.json"),
            File("../specs/catalogue/p2_component_catalogue.json")
        )
        val file = candidates.firstOrNull { it.exists() }
            ?: error("Could not locate specs/catalogue/p2_component_catalogue.json")
        val registry = TrustedComponentRegistry.fromCatalogueJson(file.readText())
        return UniAerEngine(AdmissionAndStabilityController(registry, cooldownMs = 3000L))
    }

    private fun baseState() = UniAerRuntimeState(
        continuity = ContinuityState(
            taskReference = "task-e2e-01",
            selectedItemId = "row-42",
            draft = "important unsaved draft",
            scrollPosition = 18,
            progress = 0.5f,
            criticalInputActive = true
        )
    )

    private fun validReport(
        disposition: RuntimeDisposition = RuntimeDisposition.ACCEPT,
        ops: List<NormalizedOperation> = listOf(
            NormalizedOperation("op-1", OperationType.PRIORITIZE, "UniPanel", "panel-1", variant = "Elevated", priorityRank = 1)
        )
    ) = TrustedValidatorBoundary.signValidatedReport(
        RuntimeValidationReport(
            schemaVersion = "0.1.0",
            proposalId = "prop-e2e-01",
            proposalVersion = "0.1.0",
            catalogueVersion = "0.1.0",
            policyVersion = "0.1.0",
            targetLevel = ExperienceLevel.L2,
            targetArrangement = Arrangement.Focus,
            disposition = disposition,
            normalizedOperations = ops
        )
    )

    private fun validContext() = RuntimeContextBinding(
        taskReference = "task-e2e-01",
        contextRevision = 1L,
        observedAtEpochMs = 1000L,
        expiresAtEpochMs = 10000L,
        windowClass = WindowClass.COMPACT
    )

    private fun validConfirmation() = ConfirmationEnvelope(
        proposalId = "prop-e2e-01",
        proposalVersion = "0.1.0",
        targetScope = UniAerEngine.DEFAULT_SCOPE,
        expiresAtEpochMs = 9000L,
        hostAuthorized = true
    )

    @Test
    fun `end to end L2 admission applies render plan and revert preserves continuity`() {
        val engine = loadEngine()
        val initial = baseState()
        val input = UniAerRuntimeInput(validReport(), validContext(), validConfirmation(), nowEpochMs = 5000L)

        val decision = engine.process(input, initial)
        assertTrue(decision is UniAerDecision.Applied)
        val applied = decision as UniAerDecision.Applied
        assertEquals(ExperienceLevel.L2, applied.state.activeLevel)
        assertEquals(Arrangement.Focus, applied.state.activeArrangement)
        assertEquals(initial.continuity, applied.state.continuity)

        val reverted = engine.revertToL0(applied.state, nowEpochMs = 6000L)
        assertEquals(ExperienceLevel.L0, reverted.activeLevel)
        assertEquals(Arrangement.Workbench, reverted.activeArrangement)
        assertEquals(initial.continuity, reverted.continuity)

        val eventTypes = engine.eventBus.snapshot().map { it.eventType }
        assertEquals(
            listOf(
                RuntimeEventType.PROPOSED,
                RuntimeEventType.HOST_CONFIRMED,
                RuntimeEventType.APPROVED,
                RuntimeEventType.RENDERED,
                RuntimeEventType.REVERTED
            ),
            eventTypes
        )
    }

    @Test
    fun `missing confirmation or malformed operation fails closed to L0 preserving draft`() {
        val engine = loadEngine()
        val initial = baseState()

        val noAuth = UniAerRuntimeInput(validReport(), validContext(), confirmation = null, nowEpochMs = 5000L)
        val res1 = engine.process(noAuth, initial)
        assertTrue(res1 is UniAerDecision.FallbackL0)
        assertEquals(RuntimeFailureClass.AUTH_INVALID, (res1 as UniAerDecision.FallbackL0).failureClass)
        assertEquals(initial.continuity, res1.state.continuity)

        val badOp = NormalizedOperation("op-bad", OperationType.PRIORITIZE, "UniPanel", "panel-1", variant = "Elevated", priorityRank = -5)
        val badRender = UniAerRuntimeInput(validReport(ops = listOf(badOp)), validContext(), validConfirmation(), nowEpochMs = 5000L)
        val res2 = engine.process(badRender, initial)
        assertTrue(res2 is UniAerDecision.FallbackL0)
        assertEquals(RuntimeFailureClass.RENDER_FAILED, (res2 as UniAerDecision.FallbackL0).failureClass)
        assertEquals(initial.continuity, res2.state.continuity)
    }
}
