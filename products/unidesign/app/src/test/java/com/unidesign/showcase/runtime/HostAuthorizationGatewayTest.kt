package com.unidesign.showcase.runtime

import dev.uniforge.uniui.runtime.*

import dev.uniforge.uniui.runtime.adaptation.Arrangement
import dev.uniforge.uniui.runtime.adaptation.ExperienceLevel
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class HostAuthorizationGatewayTest {

    private val gateway: HostAuthorizationGateway = StrictHostAuthorizationGateway()

    private fun sampleReport(level: ExperienceLevel = ExperienceLevel.L2) = RuntimeValidationReport(
        schemaVersion = "0.1.0",
        proposalId = "prop-01",
        proposalVersion = "0.1.0",
        catalogueVersion = "0.1.0",
        policyVersion = "0.1.0",
        targetLevel = level,
        targetArrangement = Arrangement.Focus,
        disposition = RuntimeDisposition.ACCEPT
    )

    private fun validEnvelope() = ConfirmationEnvelope(
        proposalId = "prop-01",
        proposalVersion = "0.1.0",
        targetScope = "panel_focus",
        expiresAtEpochMs = 5000L,
        hostAuthorized = true
    )

    @Test
    fun `L2 adaptation without confirmation envelope is denied with AUTH_INVALID`() {
        val result = gateway.verifyConfirmation(
            envelope = null,
            report = sampleReport(ExperienceLevel.L2),
            requiredScope = "panel_focus",
            nowEpochMs = 1000L
        )
        assertTrue(result is AuthorizationResult.Denied)
        assertEquals(RuntimeFailureClass.AUTH_INVALID, (result as AuthorizationResult.Denied).failureClass)
    }

    @Test
    fun `expired or mismatched confirmation envelope is denied with AUTH_INVALID`() {
        val report = sampleReport(ExperienceLevel.L2)

        val expired = gateway.verifyConfirmation(validEnvelope().copy(expiresAtEpochMs = 1000L), report, "panel_focus", 1000L)
        assertEquals(RuntimeFailureClass.AUTH_INVALID, (expired as AuthorizationResult.Denied).failureClass)

        val wrongProposal = gateway.verifyConfirmation(validEnvelope().copy(proposalId = "prop-99"), report, "panel_focus", 1000L)
        assertEquals(RuntimeFailureClass.AUTH_INVALID, (wrongProposal as AuthorizationResult.Denied).failureClass)

        val wrongVersion = gateway.verifyConfirmation(validEnvelope().copy(proposalVersion = "0.9.0"), report, "panel_focus", 1000L)
        assertEquals(RuntimeFailureClass.AUTH_INVALID, (wrongVersion as AuthorizationResult.Denied).failureClass)

        val wrongScope = gateway.verifyConfirmation(validEnvelope().copy(targetScope = "other_scope"), report, "panel_focus", 1000L)
        assertEquals(RuntimeFailureClass.AUTH_INVALID, (wrongScope as AuthorizationResult.Denied).failureClass)

        val unauthorized = gateway.verifyConfirmation(validEnvelope().copy(hostAuthorized = false), report, "panel_focus", 1000L)
        assertEquals(RuntimeFailureClass.AUTH_INVALID, (unauthorized as AuthorizationResult.Denied).failureClass)
    }

    @Test
    fun `valid confirmation envelope authorizes L2 adaptation`() {
        val result = gateway.verifyConfirmation(
            envelope = validEnvelope(),
            report = sampleReport(ExperienceLevel.L2),
            requiredScope = "panel_focus",
            nowEpochMs = 1000L
        )
        assertTrue(result is AuthorizationResult.Authorized)
    }

    @Test
    fun `non L2 adaptation without envelope is authorized but invalid envelope is still denied`() {
        val l1Authorized = gateway.verifyConfirmation(
            envelope = null,
            report = sampleReport(ExperienceLevel.L1),
            requiredScope = "panel_focus",
            nowEpochMs = 1000L
        )
        assertTrue(l1Authorized is AuthorizationResult.Authorized)

        val l0Authorized = gateway.verifyConfirmation(
            envelope = null,
            report = sampleReport(ExperienceLevel.L0),
            requiredScope = "panel_focus",
            nowEpochMs = 1000L
        )
        assertTrue(l0Authorized is AuthorizationResult.Authorized)

        val l1InvalidEnvelope = gateway.verifyConfirmation(
            envelope = validEnvelope().copy(hostAuthorized = false),
            report = sampleReport(ExperienceLevel.L1),
            requiredScope = "panel_focus",
            nowEpochMs = 1000L
        )
        assertEquals(RuntimeFailureClass.AUTH_INVALID, (l1InvalidEnvelope as AuthorizationResult.Denied).failureClass)
    }
}
