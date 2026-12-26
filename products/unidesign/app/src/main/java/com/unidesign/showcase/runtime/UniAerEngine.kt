package com.unidesign.showcase.runtime

import com.unidesign.showcase.ui.adaptation.ExperienceLevel

/**
 * End-to-end UniAER Adaptive Runtime Engine (P4.1-P4.7).
 * Single-writer deterministic pipeline:
 *   Report + Context -> AdmissionAndStabilityController -> HostAuthorizationGateway ->
 *   SafeAdaptiveRenderer.buildRenderPlan -> ExperienceStateStore -> RuntimeEventBus
 */
class UniAerEngine(
    private val admissionController: AdmissionAndStabilityController,
    private val authorizationGateway: HostAuthorizationGateway = StrictHostAuthorizationGateway(),
    val eventBus: RuntimeEventBus = RuntimeEventBus()
) {

    fun process(
        input: UniAerRuntimeInput,
        currentState: UniAerRuntimeState,
        requiredScope: String = DEFAULT_SCOPE,
        usesInferredSignals: Boolean = false
    ): UniAerDecision {
        val report = input.report
        val taskRef = input.context.taskReference

        eventBus.emitProposed(
            proposalId = report.proposalId,
            taskReference = taskRef,
            level = report.targetLevel,
            detail = "Received report disposition=${report.disposition.name}",
            timestampEpochMs = input.nowEpochMs
        )

        return when (val admission = admissionController.evaluate(input, currentState, usesInferredSignals)) {
            is AdmissionResult.Rejected -> {
                eventBus.emitFailed(
                    proposalId = report.proposalId,
                    taskReference = taskRef,
                    level = ExperienceLevel.L0,
                    detail = "${admission.failureClass.name}: ${admission.reason}",
                    timestampEpochMs = input.nowEpochMs
                )
                UniAerContracts.failClosedToL0(
                    current = currentState,
                    proposalId = report.proposalId,
                    taskReference = taskRef,
                    failureClass = admission.failureClass,
                    reason = admission.reason,
                    nowEpochMs = input.nowEpochMs
                )
            }

            is AdmissionResult.Admitted -> {
                when (val auth = authorizationGateway.verifyConfirmation(input.confirmation, report, requiredScope, input.nowEpochMs)) {
                    is AuthorizationResult.Denied -> {
                        eventBus.emitFailed(
                            proposalId = report.proposalId,
                            taskReference = taskRef,
                            level = ExperienceLevel.L0,
                            detail = "${auth.failureClass.name}: ${auth.reason}",
                            timestampEpochMs = input.nowEpochMs
                        )
                        UniAerContracts.failClosedToL0(
                            current = currentState,
                            proposalId = report.proposalId,
                            taskReference = taskRef,
                            failureClass = auth.failureClass,
                            reason = auth.reason,
                            nowEpochMs = input.nowEpochMs
                        )
                    }

                    AuthorizationResult.Authorized -> {
                        if (input.confirmation != null) {
                            eventBus.emitHostConfirmed(
                                proposalId = report.proposalId,
                                taskReference = taskRef,
                                level = admission.level,
                                detail = "Host confirmed scope '$requiredScope'",
                                timestampEpochMs = input.nowEpochMs
                            )
                        }
                        eventBus.emitApproved(
                            proposalId = report.proposalId,
                            taskReference = taskRef,
                            level = admission.level,
                            detail = "Admitted ${admission.operations.size} operations",
                            timestampEpochMs = input.nowEpochMs
                        )
                        val planResult = buildRenderPlan(
                            targetLevel = admission.level,
                            targetArrangement = admission.arrangement,
                            ops = admission.operations
                        )
                        if (planResult.isFailure) {
                            val errMsg = planResult.exceptionOrNull()?.message ?: "Render plan failed"
                            eventBus.emitFailed(
                                proposalId = report.proposalId,
                                taskReference = taskRef,
                                level = ExperienceLevel.L0,
                                detail = "${RuntimeFailureClass.RENDER_FAILED.name}: $errMsg",
                                timestampEpochMs = input.nowEpochMs
                            )
                            return UniAerContracts.failClosedToL0(
                                current = currentState,
                                proposalId = report.proposalId,
                                taskReference = taskRef,
                                failureClass = RuntimeFailureClass.RENDER_FAILED,
                                reason = errMsg,
                                nowEpochMs = input.nowEpochMs
                            )
                        }

                        val nextState = ExperienceStateStore.applyAdmitted(
                            state = currentState,
                            proposalId = report.proposalId,
                            level = admission.level,
                            arrangement = admission.arrangement,
                            ops = admission.operations,
                            nowEpochMs = input.nowEpochMs
                        )
                        val renderedEvent = eventBus.emitRendered(
                            proposalId = report.proposalId,
                            taskReference = taskRef,
                            level = admission.level,
                            detail = "Rendered ${admission.arrangement.name} at ${admission.level.name}",
                            timestampEpochMs = input.nowEpochMs
                        )
                        UniAerDecision.Applied(
                            state = nextState,
                            admittedOperations = admission.operations,
                            events = listOf(renderedEvent)
                        )
                    }
                }
            }
        }
    }

    fun revertToL0(currentState: UniAerRuntimeState, nowEpochMs: Long, reason: String = "User reverted to L0"): UniAerRuntimeState {
        val next = ExperienceStateStore.revertToL0(currentState, nowEpochMs, reason)
        eventBus.emitReverted(
            proposalId = currentState.activeProposalId ?: "none",
            taskReference = currentState.continuity.taskReference,
            level = ExperienceLevel.L0,
            detail = reason,
            timestampEpochMs = nowEpochMs
        )
        return next
    }

    companion object {
        const val DEFAULT_SCOPE: String = "panel_focus"
    }
}
