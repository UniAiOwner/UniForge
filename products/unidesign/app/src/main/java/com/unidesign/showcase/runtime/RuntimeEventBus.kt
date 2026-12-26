package com.unidesign.showcase.runtime

import com.unidesign.showcase.ui.adaptation.ExperienceLevel

/**
 * P4.7 thread-safe in-memory event sink recording [UniAerEvent] lifecycle transitions
 * and generating concise, PII-free user explanations.
 */
class RuntimeEventBus {

    private val lock = Any()
    private val recordedEvents = mutableListOf<UniAerEvent>()

    fun emitProposed(
        proposalId: String,
        taskReference: String,
        level: ExperienceLevel,
        detail: String,
        timestampEpochMs: Long
    ): UniAerEvent = record(
        UniAerEvent(
            eventType = RuntimeEventType.PROPOSED,
            proposalId = proposalId,
            taskReference = taskReference,
            level = level,
            detail = detail,
            timestampEpochMs = timestampEpochMs
        )
    )

    fun emitApproved(
        proposalId: String,
        taskReference: String,
        level: ExperienceLevel,
        detail: String,
        timestampEpochMs: Long
    ): UniAerEvent = record(
        UniAerEvent(
            eventType = RuntimeEventType.APPROVED,
            proposalId = proposalId,
            taskReference = taskReference,
            level = level,
            detail = detail,
            timestampEpochMs = timestampEpochMs
        )
    )

    fun emitRendered(
        proposalId: String,
        taskReference: String,
        level: ExperienceLevel,
        detail: String,
        timestampEpochMs: Long
    ): UniAerEvent = record(
        UniAerEvent(
            eventType = RuntimeEventType.RENDERED,
            proposalId = proposalId,
            taskReference = taskReference,
            level = level,
            detail = detail,
            timestampEpochMs = timestampEpochMs
        )
    )

    fun emitFailed(
        proposalId: String,
        taskReference: String,
        detail: String,
        timestampEpochMs: Long,
        level: ExperienceLevel = ExperienceLevel.L0
    ): UniAerEvent = record(
        UniAerEvent(
            eventType = RuntimeEventType.FAILED,
            proposalId = proposalId,
            taskReference = taskReference,
            level = level,
            detail = detail,
            timestampEpochMs = timestampEpochMs
        )
    )

    fun emitReverted(
        proposalId: String,
        taskReference: String,
        detail: String,
        timestampEpochMs: Long,
        level: ExperienceLevel = ExperienceLevel.L0
    ): UniAerEvent = record(
        UniAerEvent(
            eventType = RuntimeEventType.REVERTED,
            proposalId = proposalId,
            taskReference = taskReference,
            level = level,
            detail = detail,
            timestampEpochMs = timestampEpochMs
        )
    )

    fun emitHostConfirmed(
        proposalId: String,
        taskReference: String,
        level: ExperienceLevel,
        detail: String,
        timestampEpochMs: Long
    ): UniAerEvent = record(
        UniAerEvent(
            eventType = RuntimeEventType.HOST_CONFIRMED,
            proposalId = proposalId,
            taskReference = taskReference,
            level = level,
            detail = detail,
            timestampEpochMs = timestampEpochMs
        )
    )

    fun snapshot(): List<UniAerEvent> = synchronized(lock) {
        recordedEvents.toList()
    }

    fun buildUserExplanation(state: UniAerRuntimeState): String {
        val proposalId = state.activeProposalId
        return if (state.activeLevel == ExperienceLevel.L0 || proposalId.isNullOrBlank()) {
            "Level L0 active (proposal: none). Standard layout is active; no revert needed."
        } else {
            "Level ${state.activeLevel.name} active (proposal: $proposalId). Revert to L0 at any time."
        }
    }

    private fun record(event: UniAerEvent): UniAerEvent {
        synchronized(lock) {
            recordedEvents.add(event)
        }
        return event
    }
}
