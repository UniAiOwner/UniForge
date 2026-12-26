package com.unidesign.showcase.runtime

import com.unidesign.showcase.ui.adaptation.ExperienceLevel

sealed interface AuthorizationResult {
    object Authorized : AuthorizationResult
    data class Denied(
        val failureClass: RuntimeFailureClass,
        val reason: String
    ) : AuthorizationResult
}

/**
 * P4.4 Host Authorization Gateway.
 * Verifies host confirmation envelopes for high-impact adaptations before execution.
 */
interface HostAuthorizationGateway {
    fun verifyConfirmation(
        envelope: ConfirmationEnvelope?,
        report: RuntimeValidationReport,
        requiredScope: String,
        nowEpochMs: Long
    ): AuthorizationResult
}

class StrictHostAuthorizationGateway : HostAuthorizationGateway {
    override fun verifyConfirmation(
        envelope: ConfirmationEnvelope?,
        report: RuntimeValidationReport,
        requiredScope: String,
        nowEpochMs: Long
    ): AuthorizationResult {
        if (report.targetLevel == ExperienceLevel.L2 && envelope == null) {
            return AuthorizationResult.Denied(
                RuntimeFailureClass.AUTH_INVALID,
                "Missing host confirmation envelope for L2 adaptation"
            )
        }
        if (envelope != null && !UniAerContracts.isConfirmationValid(envelope, report, requiredScope, nowEpochMs)) {
            return AuthorizationResult.Denied(
                RuntimeFailureClass.AUTH_INVALID,
                "Confirmation envelope invalid, mismatched, or expired"
            )
        }
        return AuthorizationResult.Authorized
    }
}
