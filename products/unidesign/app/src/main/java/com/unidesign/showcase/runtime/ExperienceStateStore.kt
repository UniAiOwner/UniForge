package com.unidesign.showcase.runtime

import com.unidesign.showcase.ui.adaptation.Arrangement
import com.unidesign.showcase.ui.adaptation.ContinuityState
import com.unidesign.showcase.ui.adaptation.ExperienceLevel

/**
 * P4.6 immutable state-holder / reducer managing [UniAerRuntimeState].
 * Strictly preserves [ContinuityState] across all adaptive transitions and L0 reversions,
 * and never touches any host transaction state.
 */
object ExperienceStateStore {

    fun preserveContinuity(
        state: UniAerRuntimeState,
        continuity: ContinuityState
    ): UniAerRuntimeState = state.copy(continuity = continuity)

    fun applyAdmitted(
        state: UniAerRuntimeState,
        proposalId: String,
        level: ExperienceLevel,
        arrangement: Arrangement,
        ops: List<NormalizedOperation>,
        nowEpochMs: Long
    ): UniAerRuntimeState {
        val event = UniAerEvent(
            eventType = RuntimeEventType.RENDERED,
            proposalId = proposalId,
            taskReference = state.continuity.taskReference,
            level = level,
            detail = "Applied ${arrangement.name} at ${level.name} with ${ops.size} operations",
            timestampEpochMs = nowEpochMs
        )
        return state.copy(
            activeLevel = level,
            activeArrangement = arrangement,
            activeProposalId = proposalId,
            activeOperations = ops.toList(),
            lastTransitionEpochMs = nowEpochMs,
            events = state.events + event
        )
    }

    fun revertToL0(
        state: UniAerRuntimeState,
        nowEpochMs: Long,
        reason: String = "User reverted to L0"
    ): UniAerRuntimeState {
        val event = UniAerEvent(
            eventType = RuntimeEventType.REVERTED,
            proposalId = state.activeProposalId ?: "none",
            taskReference = state.continuity.taskReference,
            level = ExperienceLevel.L0,
            detail = reason,
            timestampEpochMs = nowEpochMs
        )
        return state.copy(
            activeLevel = ExperienceLevel.L0,
            activeArrangement = Arrangement.Workbench,
            activeProposalId = null,
            activeOperations = emptyList(),
            lastTransitionEpochMs = nowEpochMs,
            events = state.events + event
        )
    }
}
