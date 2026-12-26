package com.unidesign.showcase.runtime

import com.unidesign.showcase.ui.adaptation.Arrangement
import com.unidesign.showcase.ui.adaptation.ContinuityState
import com.unidesign.showcase.ui.adaptation.ExperienceLevel
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class UniAerContractsTest {

    private fun sampleOp(reversible: Boolean = true) = NormalizedOperation(
        operationId = "op-focus-01",
        opType = OperationType.PRIORITIZE,
        targetComponentId = "UniPanel",
        targetRecordId = "rec-01",
        variant = "Elevated",
        priorityRank = 1,
        reversible = reversible
    )

    private fun sampleReport(
        disposition: RuntimeDisposition = RuntimeDisposition.ACCEPT,
        ops: List<NormalizedOperation> = listOf(sampleOp()),
        withReceipt: Boolean = true
    ): RuntimeValidationReport {
        val base = RuntimeValidationReport(
            schemaVersion = "0.1.0",
            proposalId = "prop-01",
            proposalVersion = "0.1.0",
            catalogueVersion = "0.1.0",
            policyVersion = "0.1.0",
            targetLevel = ExperienceLevel.L2,
            targetArrangement = Arrangement.Focus,
            disposition = disposition,
            fallbackLevel = ExperienceLevel.L0,
            normalizedOperations = ops
        )
        return if (withReceipt) TrustedValidatorBoundary.signValidatedReport(base) else base
    }

    @Test
    fun `only ACCEPT and ACCEPT_WITH_RESTRICTIONS are admissible`() {
        assertTrue(UniAerContracts.canAdmit(sampleReport(RuntimeDisposition.ACCEPT)))
        assertTrue(UniAerContracts.canAdmit(sampleReport(RuntimeDisposition.ACCEPT_WITH_RESTRICTIONS)))
        assertFalse(UniAerContracts.canAdmit(sampleReport(RuntimeDisposition.REJECT)))
        assertFalse(UniAerContracts.canAdmit(sampleReport(RuntimeDisposition.NEEDS_CLARIFICATION)))
        assertFalse(UniAerContracts.canAdmit(sampleReport(RuntimeDisposition.VALIDATOR_UNAVAILABLE)))
    }

    @Test
    fun `non reversible operation fails admission check`() {
        assertFalse(UniAerContracts.canAdmit(sampleReport(ops = listOf(sampleOp(reversible = false)))))
    }

    @Test
    fun `confirmation envelope requires exact proposal version scope and non-expiry`() {
        val report = sampleReport()
        val valid = ConfirmationEnvelope("prop-01", "0.1.0", "panel_focus", 2000L, hostAuthorized = true)
        assertTrue(UniAerContracts.isConfirmationValid(valid, report, "panel_focus", 1000L))

        assertFalse(UniAerContracts.isConfirmationValid(valid.copy(proposalId = "prop-02"), report, "panel_focus", 1000L))
        assertFalse(UniAerContracts.isConfirmationValid(valid.copy(proposalVersion = "0.2.0"), report, "panel_focus", 1000L))
        assertFalse(UniAerContracts.isConfirmationValid(valid.copy(targetScope = "other"), report, "panel_focus", 1000L))
        assertFalse(UniAerContracts.isConfirmationValid(valid.copy(expiresAtEpochMs = 900L), report, "panel_focus", 1000L))
        assertFalse(UniAerContracts.isConfirmationValid(valid.copy(hostAuthorized = false), report, "panel_focus", 1000L))
    }

    @Test
    fun `missing forged or wrong-authority validator receipt fails admission`() {
        val noReceipt = sampleReport(withReceipt = false)
        assertFalse(UniAerContracts.canAdmit(noReceipt))

        val forged = sampleReport(withReceipt = true).copy(
            validatorReceipt = ValidatorReceipt("0.1.0", "deadbeef")
        )
        assertFalse(UniAerContracts.canAdmit(forged))

        val wrongAuthority = ValidatorReceiptAuthority()
        val signedByUntrustedCaller = wrongAuthority.sign(sampleReport(withReceipt = false))
        assertFalse(UniAerContracts.canAdmit(signedByUntrustedCaller))

        val tampered = sampleReport(withReceipt = true).copy(proposalId = "prop-tampered")
        assertFalse(UniAerContracts.canAdmit(tampered))
        assertFalse(TrustedValidatorBoundary.verifier() is ValidatorReceiptAuthority)
    }

    @Test
    fun `delimiter collision mutation across operation fields is rejected`() {
        val opOriginal = NormalizedOperation(
            operationId = "op-delim",
            opType = OperationType.ANNOTATE,
            targetComponentId = "UniStatusBadge",
            targetRecordId = "rec-1",
            groupKey = "a:b",
            annotationText = "c"
        )
        val signed = sampleReport(ops = listOf(opOriginal), withReceipt = true)
        assertTrue(UniAerContracts.canAdmit(signed))

        val opColliding = opOriginal.copy(groupKey = "a", annotationText = "b:c")
        val mutatedWithSameReceipt = signed.copy(normalizedOperations = listOf(opColliding))
        assertFalse(UniAerContracts.canAdmit(mutatedWithSameReceipt))

        val mutatedExplanation = signed.copy(explanationReason = "tampered explanation")
        assertFalse(UniAerContracts.canAdmit(mutatedExplanation))

        val opEmptyGroup = opOriginal.copy(groupKey = "", annotationText = "a|b")
        val signedEmpty = sampleReport(ops = listOf(opEmptyGroup), withReceipt = true)
        assertTrue(UniAerContracts.canAdmit(signedEmpty))
        val opNullGroup = opEmptyGroup.copy(groupKey = null)
        assertFalse(UniAerContracts.canAdmit(signedEmpty.copy(normalizedOperations = listOf(opNullGroup))))

        // Nullable Int (null vs 0) and Nullable Boolean (null vs false)
        val opZeroFalse = opOriginal.copy(priorityRank = 0, expanded = false)
        val signedZeroFalse = sampleReport(ops = listOf(opZeroFalse), withReceipt = true)
        assertTrue(UniAerContracts.canAdmit(signedZeroFalse))
        assertFalse(UniAerContracts.canAdmit(signedZeroFalse.copy(normalizedOperations = listOf(opZeroFalse.copy(priorityRank = null)))))
        assertFalse(UniAerContracts.canAdmit(signedZeroFalse.copy(normalizedOperations = listOf(opZeroFalse.copy(expanded = null)))))
    }

    @Test
    fun `failClosedToL0 resets presentation to L0 while preserving continuity draft`() {
        val continuity = ContinuityState(
            taskReference = "task-123",
            selectedItemId = "item-9",
            draft = "unsaved user note",
            scrollPosition = 42,
            progress = 0.65f,
            criticalInputActive = true
        )
        val activeState = UniAerRuntimeState(
            activeLevel = ExperienceLevel.L2,
            activeArrangement = Arrangement.Focus,
            activeProposalId = "prop-01",
            activeOperations = listOf(sampleOp()),
            continuity = continuity
        )
        val decision = UniAerContracts.failClosedToL0(
            current = activeState,
            proposalId = "prop-01",
            taskReference = "task-123",
            failureClass = RuntimeFailureClass.UNVALIDATED_DISPOSITION,
            reason = "Rejected report",
            nowEpochMs = 5000L
        )

        assertEquals(ExperienceLevel.L0, decision.state.activeLevel)
        assertEquals(Arrangement.Workbench, decision.state.activeArrangement)
        assertNull(decision.state.activeProposalId)
        assertTrue(decision.state.activeOperations.isEmpty())
        assertEquals(continuity, decision.state.continuity)
        assertEquals(RuntimeEventType.FAILED, decision.events.single().eventType)
    }
}
