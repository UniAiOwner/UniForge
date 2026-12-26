package com.unidesign.showcase.runtime

import com.unidesign.showcase.ui.adaptation.Arrangement
import com.unidesign.showcase.ui.adaptation.ExperienceLevel

sealed interface AdmissionResult {
    data class Admitted(
        val operations: List<NormalizedOperation>,
        val level: ExperienceLevel,
        val arrangement: Arrangement
    ) : AdmissionResult

    data class Rejected(
        val failureClass: RuntimeFailureClass,
        val reason: String
    ) : AdmissionResult
}

/**
 * P4.3 Admission & Stability Controller.
 * Enforces contract admissibility, context binding, trusted registry bounds,
 * anti-thrash cooldown suppression, and deterministic operation ordering.
 */
class AdmissionAndStabilityController(
    private val registry: TrustedComponentRegistry,
    private val contextBindingService: ContextBindingService = ContextBindingService(),
    private val cooldownMs: Long = DEFAULT_COOLDOWN_MS
) {
    init {
        require(cooldownMs >= 0L) { "cooldownMs must be non-negative" }
    }

    fun evaluate(
        input: UniAerRuntimeInput,
        currentState: UniAerRuntimeState,
        usesInferredSignals: Boolean = false
    ): AdmissionResult {
        val report = input.report

        if (!UniAerContracts.canAdmit(report)) {
            return AdmissionResult.Rejected(
                RuntimeFailureClass.UNVALIDATED_DISPOSITION,
                "Report disposition '${report.disposition.name}' or admission invariants failed."
            )
        }

        val bindingResult = contextBindingService.bind(input, currentState, usesInferredSignals)
        if (bindingResult is ContextBindingResult.Rejected) {
            return AdmissionResult.Rejected(bindingResult.failureClass, bindingResult.reason)
        }

        val registryResult = registry.resolveForReport(report, input.context.platformId)
        if (registryResult is RegistryResolutionResult.Rejected) {
            return AdmissionResult.Rejected(registryResult.failureClass, registryResult.reason)
        }

        val elapsedSinceTransition = input.nowEpochMs - currentState.lastTransitionEpochMs
        if (currentState.activeProposalId != null &&
            report.proposalId != currentState.activeProposalId &&
            elapsedSinceTransition < cooldownMs
        ) {
            return AdmissionResult.Rejected(
                RuntimeFailureClass.STABILITY_SUPPRESSED,
                "Transition suppressed during ${cooldownMs}ms cooldown (elapsed=${elapsedSinceTransition}ms, active=${currentState.activeProposalId}, incoming=${report.proposalId})."
            )
        }

        val grouped = report.normalizedOperations.groupBy {
            OperationKey(
                opTypeOrdinal = it.opType.ordinal,
                targetComponentId = it.targetComponentId,
                targetRecordId = it.targetRecordId,
                operationId = it.operationId
            )
        }
        for ((key, items) in grouped) {
            if (items.distinct().size > 1) {
                return AdmissionResult.Rejected(
                    RuntimeFailureClass.UNVALIDATED_DISPOSITION,
                    "Conflicting duplicate operations for key ${key.operationId}:${key.targetComponentId}:${key.targetRecordId}."
                )
            }
        }

        val canonicalOperations = report.normalizedOperations
            .sortedWith(OPERATION_COMPARATOR)
            .distinctBy {
                OperationKey(
                    opTypeOrdinal = it.opType.ordinal,
                    targetComponentId = it.targetComponentId,
                    targetRecordId = it.targetRecordId,
                    operationId = it.operationId
                )
            }

        return AdmissionResult.Admitted(
            operations = canonicalOperations,
            level = report.targetLevel,
            arrangement = report.targetArrangement
        )
    }

    private data class OperationKey(
        val opTypeOrdinal: Int,
        val targetComponentId: String,
        val targetRecordId: String,
        val operationId: String
    )

    companion object {
        const val DEFAULT_COOLDOWN_MS: Long = 3000L

        private val OPERATION_COMPARATOR: Comparator<NormalizedOperation> = compareBy(
            { it.opType.ordinal },
            { it.targetComponentId },
            { it.targetRecordId },
            { it.operationId },
            { it.variant ?: "" },
            { it.priorityRank ?: Int.MAX_VALUE },
            { it.expanded ?: false },
            { it.groupKey ?: "" },
            { it.annotationText ?: "" },
            { it.tone ?: "" }
        )
    }
}
