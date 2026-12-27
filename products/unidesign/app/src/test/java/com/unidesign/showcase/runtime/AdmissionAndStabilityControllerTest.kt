package com.unidesign.showcase.runtime

import dev.uniforge.uniui.runtime.*

import dev.uniforge.uniui.runtime.adaptation.Arrangement
import dev.uniforge.uniui.runtime.adaptation.ContinuityState
import dev.uniforge.uniui.runtime.adaptation.ExperienceLevel
import java.io.File
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class AdmissionAndStabilityControllerTest {

    private fun loadCanonicalCatalogue(): TrustedComponentRegistry {
        val candidates = listOf(
            File("specs/catalogue/p2_component_catalogue.json"),
            File("../specs/catalogue/p2_component_catalogue.json")
        )
        val file = candidates.firstOrNull { it.exists() }
            ?: error("Could not locate specs/catalogue/p2_component_catalogue.json from ${File(".").absolutePath}")
        return TrustedComponentRegistry.fromCatalogueJson(file.readText())
    }

    private fun controller(cooldownMs: Long = 3000L): AdmissionAndStabilityController =
        AdmissionAndStabilityController(
            registry = loadCanonicalCatalogue(),
            contextBindingService = ContextBindingService(),
            cooldownMs = cooldownMs
        )

    private fun freshContext(taskRef: String = "task-01", expiresAt: Long = 50_000L) =
        RuntimeContextBinding(
            taskReference = taskRef,
            contextRevision = 1L,
            observedAtEpochMs = 100L,
            expiresAtEpochMs = expiresAt,
            windowClass = WindowClass.COMPACT
        )

    private fun sampleState(
        activeProposalId: String? = null,
        lastTransitionEpochMs: Long = 0L,
        taskRef: String = "task-01"
    ) = UniAerRuntimeState(
        activeLevel = if (activeProposalId == null) ExperienceLevel.L0 else ExperienceLevel.L1,
        activeArrangement = Arrangement.Workbench,
        activeProposalId = activeProposalId,
        continuity = ContinuityState(taskRef, null, "", 0, 0f),
        lastTransitionEpochMs = lastTransitionEpochMs
    )

    private fun sampleReport(
        proposalId: String = "prop-01",
        disposition: RuntimeDisposition = RuntimeDisposition.ACCEPT,
        level: ExperienceLevel = ExperienceLevel.L2,
        arrangement: Arrangement = Arrangement.Focus,
        ops: List<NormalizedOperation> = listOf(
            NormalizedOperation("op-1", OperationType.PRIORITIZE, "UniPanel", "rec-1", variant = "Elevated", priorityRank = 1)
        )
    ) = TrustedValidatorBoundary.signValidatedReport(
        RuntimeValidationReport(
            schemaVersion = "0.1.0",
            proposalId = proposalId,
            proposalVersion = "0.1.0",
            catalogueVersion = "0.1.0",
            policyVersion = "0.1.0",
            targetLevel = level,
            targetArrangement = arrangement,
            disposition = disposition,
            fallbackLevel = ExperienceLevel.L0,
            normalizedOperations = ops
        )
    )

    @Test
    fun `admissible dispositions ACCEPT and ACCEPT_WITH_RESTRICTIONS are admitted`() {
        val ctrl = controller()
        val state = sampleState()

        val acceptResult = ctrl.evaluate(
            UniAerRuntimeInput(sampleReport(disposition = RuntimeDisposition.ACCEPT), freshContext(), nowEpochMs = 1000L),
            state
        )
        assertTrue(acceptResult is AdmissionResult.Admitted)
        val admitted = acceptResult as AdmissionResult.Admitted
        assertEquals(ExperienceLevel.L2, admitted.level)
        assertEquals(Arrangement.Focus, admitted.arrangement)
        assertEquals(1, admitted.operations.size)

        val restrictedResult = ctrl.evaluate(
            UniAerRuntimeInput(
                sampleReport(disposition = RuntimeDisposition.ACCEPT_WITH_RESTRICTIONS),
                freshContext(),
                nowEpochMs = 1000L
            ),
            state
        )
        assertTrue(restrictedResult is AdmissionResult.Admitted)
    }

    @Test
    fun `non admissible dispositions fail closed with UNVALIDATED_DISPOSITION`() {
        val ctrl = controller()
        val state = sampleState()

        listOf(
            RuntimeDisposition.REJECT,
            RuntimeDisposition.NEEDS_CLARIFICATION,
            RuntimeDisposition.VALIDATOR_UNAVAILABLE
        ).forEach { disposition ->
            val res = ctrl.evaluate(
                UniAerRuntimeInput(sampleReport(disposition = disposition), freshContext(), nowEpochMs = 1000L),
                state
            )
            assertTrue("Expected Rejected for $disposition", res is AdmissionResult.Rejected)
            assertEquals(RuntimeFailureClass.UNVALIDATED_DISPOSITION, (res as AdmissionResult.Rejected).failureClass)
        }
    }

    @Test
    fun `anti thrash cooldown suppresses rapid proposal switching with STABILITY_SUPPRESSED`() {
        val ctrl = controller(cooldownMs = 3000L)
        val activeState = sampleState(activeProposalId = "prop-01", lastTransitionEpochMs = 5000L)

        // Different proposal within cooldown window (6500 - 5000 = 1500 < 3000) -> suppressed
        val suppressed = ctrl.evaluate(
            UniAerRuntimeInput(sampleReport(proposalId = "prop-02"), freshContext(), nowEpochMs = 6500L),
            activeState
        )
        assertTrue(suppressed is AdmissionResult.Rejected)
        assertEquals(RuntimeFailureClass.STABILITY_SUPPRESSED, (suppressed as AdmissionResult.Rejected).failureClass)

        // Same proposal within cooldown window -> allowed
        val sameProposal = ctrl.evaluate(
            UniAerRuntimeInput(sampleReport(proposalId = "prop-01"), freshContext(), nowEpochMs = 6500L),
            activeState
        )
        assertTrue(sameProposal is AdmissionResult.Admitted)

        // Different proposal at or after cooldown window (8000 - 5000 = 3000 >= 3000) -> allowed
        val afterCooldown = ctrl.evaluate(
            UniAerRuntimeInput(sampleReport(proposalId = "prop-02"), freshContext(), nowEpochMs = 8000L),
            activeState
        )
        assertTrue(afterCooldown is AdmissionResult.Admitted)
    }

    @Test
    fun `reordered and duplicate operations produce identical deterministic admitted list`() {
        val ctrl = controller()
        val state = sampleState()

        val opPrioritizeA = NormalizedOperation("op-b", OperationType.PRIORITIZE, "UniPanel", "rec-2", variant = "Elevated", priorityRank = 1)
        val opPrioritizeB = NormalizedOperation("op-a", OperationType.PRIORITIZE, "UniPanel", "rec-1", variant = "Elevated", priorityRank = 2)
        val opExpand = NormalizedOperation("op-c", OperationType.EXPAND, "UniPanel", "rec-1", expanded = true)

        val order1 = listOf(opExpand, opPrioritizeA, opPrioritizeB, opExpand)
        val order2 = listOf(opPrioritizeB, opExpand, opPrioritizeA, opPrioritizeB)

        val res1 = ctrl.evaluate(
            UniAerRuntimeInput(sampleReport(ops = order1), freshContext(), nowEpochMs = 1000L),
            state
        ) as AdmissionResult.Admitted
        val res2 = ctrl.evaluate(
            UniAerRuntimeInput(sampleReport(ops = order2), freshContext(), nowEpochMs = 1000L),
            state
        ) as AdmissionResult.Admitted

        assertEquals(res1.operations, res2.operations)
        assertEquals(listOf(opPrioritizeB, opPrioritizeA, opExpand), res1.operations)
    }

    @Test
    fun `unreceipted or forged report fails closed in controller`() {
        val unreceipted = RuntimeValidationReport(
            schemaVersion = "0.1.0",
            proposalId = "prop-forged",
            proposalVersion = "0.1.0",
            catalogueVersion = "0.1.0",
            policyVersion = "0.1.0",
            targetLevel = ExperienceLevel.L2,
            targetArrangement = Arrangement.Focus,
            disposition = RuntimeDisposition.ACCEPT,
            normalizedOperations = listOf(
                NormalizedOperation("op-1", OperationType.PRIORITIZE, "UniPanel", "rec-1", variant = "Elevated", priorityRank = 1)
            )
        )
        val res = controller().evaluate(UniAerRuntimeInput(unreceipted, freshContext(), nowEpochMs = 5000L), sampleState())
        assertEquals(RuntimeFailureClass.UNVALIDATED_DISPOSITION, (res as AdmissionResult.Rejected).failureClass)
    }

    @Test
    fun `conflicting duplicate operations fail closed regardless of input order`() {
        val opA = NormalizedOperation("op-1", OperationType.PRIORITIZE, "UniPanel", "rec-1", variant = "Elevated", priorityRank = 1)
        val opB = NormalizedOperation("op-1", OperationType.PRIORITIZE, "UniPanel", "rec-1", variant = "Standard", priorityRank = 2)
        val ctrl = controller()

        val res1 = ctrl.evaluate(UniAerRuntimeInput(sampleReport(ops = listOf(opA, opB)), freshContext(), nowEpochMs = 5000L), sampleState())
        val res2 = ctrl.evaluate(UniAerRuntimeInput(sampleReport(ops = listOf(opB, opA)), freshContext(), nowEpochMs = 5000L), sampleState())

        assertEquals(RuntimeFailureClass.UNVALIDATED_DISPOSITION, (res1 as AdmissionResult.Rejected).failureClass)
        assertEquals(RuntimeFailureClass.UNVALIDATED_DISPOSITION, (res2 as AdmissionResult.Rejected).failureClass)
    }
}
