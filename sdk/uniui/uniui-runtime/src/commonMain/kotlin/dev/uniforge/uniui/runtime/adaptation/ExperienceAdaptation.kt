package dev.uniforge.uniui.runtime.adaptation

import androidx.compose.runtime.saveable.Saver
import androidx.compose.runtime.saveable.mapSaver

/** A presentation arrangement. This type cannot describe or change host business state. */
enum class Arrangement { Focus, Workbench, Review }
enum class ExperienceLevel { L0, L1, L2 }
enum class ProposalStatus { Proposed, Accepted, Dismissed, Stale, Reverted, Rejected }

/** State that the showcase must retain while changing only its presentation arrangement. */
data class ContinuityState(
    val taskReference: String,
    val selectedItemId: String?,
    val draft: String,
    val scrollPosition: Int,
    val progress: Float,
    val criticalInputActive: Boolean = false
)

data class AdaptationProposal(
    val id: String,
    val level: ExperienceLevel,
    val target: Arrangement,
    val contextRevision: Long,
    val confidence: Float,
    val reason: String,
    val evidence: String
)

data class AdaptationState(
    val arrangement: Arrangement = Arrangement.Workbench,
    val level: ExperienceLevel = ExperienceLevel.L0,
    val contextRevision: Long = 0,
    val pinned: Boolean = false,
    val continuity: ContinuityState = ContinuityState("showcase-task", null, "", 0, 0f),
    val proposal: AdaptationProposal? = null,
    val proposalStatus: ProposalStatus? = null,
    val explanation: String? = null,
    val previousArrangement: Arrangement? = null
) {
    companion object {
        /** Saves all presentation/continuity fields for Activity or process recreation. */
        val Saver: Saver<AdaptationState, *> = mapSaver(
            save = { state ->
                val proposal = state.proposal
                mapOf(
                    "arrangement" to state.arrangement.name,
                    "level" to state.level.name,
                    "contextRevision" to state.contextRevision,
                    "pinned" to state.pinned,
                    "taskReference" to state.continuity.taskReference,
                    "selectedItemId" to state.continuity.selectedItemId,
                    "draft" to state.continuity.draft,
                    "scrollPosition" to state.continuity.scrollPosition,
                    "progress" to state.continuity.progress,
                    "criticalInputActive" to state.continuity.criticalInputActive,
                    "proposalId" to proposal?.id,
                    "proposalLevel" to proposal?.level?.name,
                    "proposalTarget" to proposal?.target?.name,
                    "proposalRevision" to proposal?.contextRevision,
                    "proposalConfidence" to proposal?.confidence,
                    "proposalReason" to proposal?.reason,
                    "proposalEvidence" to proposal?.evidence,
                    "proposalStatus" to state.proposalStatus?.name,
                    "explanation" to state.explanation,
                    "previousArrangement" to state.previousArrangement?.name
                )
            },
            restore = { saved ->
                val arrangement = saved["arrangement"] as? String ?: Arrangement.Workbench.name
                val level = saved["level"] as? String ?: ExperienceLevel.L0.name
                val proposalId = saved["proposalId"] as? String
                val proposal = proposalId?.let { id ->
                    val proposalLevel = saved["proposalLevel"] as? String
                    val proposalTarget = saved["proposalTarget"] as? String
                    val revision = saved["proposalRevision"] as? Long
                    val confidence = saved["proposalConfidence"] as? Float
                    val reason = saved["proposalReason"] as? String
                    val evidence = saved["proposalEvidence"] as? String
                    if (proposalLevel != null && proposalTarget != null && revision != null &&
                        confidence != null && reason != null && evidence != null
                    ) AdaptationProposal(
                        id, ExperienceLevel.valueOf(proposalLevel), Arrangement.valueOf(proposalTarget),
                        revision, confidence, reason, evidence
                    ) else null
                }
                AdaptationState(
                    arrangement = Arrangement.valueOf(arrangement),
                    level = ExperienceLevel.valueOf(level),
                    contextRevision = saved["contextRevision"] as? Long ?: 0,
                    pinned = saved["pinned"] as? Boolean ?: false,
                    continuity = ContinuityState(
                        taskReference = saved["taskReference"] as? String ?: "showcase-task",
                        selectedItemId = saved["selectedItemId"] as? String,
                        draft = saved["draft"] as? String ?: "",
                        scrollPosition = saved["scrollPosition"] as? Int ?: 0,
                        progress = saved["progress"] as? Float ?: 0f,
                        criticalInputActive = saved["criticalInputActive"] as? Boolean ?: false
                    ),
                    proposal = proposal,
                    proposalStatus = (saved["proposalStatus"] as? String)?.let(ProposalStatus::valueOf),
                    explanation = saved["explanation"] as? String,
                    previousArrangement = (saved["previousArrangement"] as? String)?.let(Arrangement::valueOf)
                )
            }
        )
    }
}

sealed interface AdaptationResult {
    data class Applied(val state: AdaptationState) : AdaptationResult
    data class Blocked(val state: AdaptationState, val reason: String) : AdaptationResult
}

/** Deterministic, local-only policy/reducer for the P2.5 showcase. */
object ExperienceAdaptation {
    private const val MIN_CONFIDENCE = 0.70f

    fun propose(state: AdaptationState, proposal: AdaptationProposal): AdaptationResult {
        val block = validate(state, proposal)
        if (block != null) return AdaptationResult.Blocked(state, block)
        return AdaptationResult.Applied(state.copy(
            proposal = proposal,
            proposalStatus = ProposalStatus.Proposed,
            explanation = "${proposal.reason} Evidence: ${proposal.evidence}"
        ))
    }

    fun accept(state: AdaptationState): AdaptationResult {
        val proposal = state.proposal ?: return AdaptationResult.Blocked(state, "No proposal is available.")
        if (state.proposalStatus != ProposalStatus.Proposed) {
            return AdaptationResult.Blocked(state, "Only a pending proposal can be accepted.")
        }
        val block = validate(state, proposal)
        if (block != null) return AdaptationResult.Blocked(state.copy(proposalStatus = ProposalStatus.Stale), block)
        if (proposal.level == ExperienceLevel.L0 && proposal.target != state.arrangement) {
            return AdaptationResult.Blocked(state, "L0 is the stable baseline and cannot change arrangement.")
        }
        if (proposal.level == ExperienceLevel.L1 && proposal.target != state.arrangement) {
            return AdaptationResult.Blocked(state, "L1 may highlight or explain, but cannot change arrangement.")
        }
        if (proposal.level == ExperienceLevel.L2 && state.continuity.criticalInputActive) {
            return AdaptationResult.Blocked(state, "Adaptation is paused during a critical input step.")
        }
        if (state.pinned && proposal.target != state.arrangement) {
            return AdaptationResult.Blocked(state, "The current arrangement is pinned.")
        }
        return AdaptationResult.Applied(state.copy(
            arrangement = if (proposal.level == ExperienceLevel.L0) state.arrangement else proposal.target,
            level = proposal.level,
            proposalStatus = ProposalStatus.Accepted,
            previousArrangement = state.arrangement
        ))
    }

    fun dismiss(state: AdaptationState): AdaptationState = state.copy(
        proposalStatus = ProposalStatus.Dismissed,
        explanation = "Proposal dismissed by the user."
    )

    fun reject(state: AdaptationState, reason: String): AdaptationState = state.copy(
        proposalStatus = ProposalStatus.Rejected,
        explanation = reason.takeIf { it.isNotBlank() } ?: "Proposal rejected by policy."
    )

    fun revert(state: AdaptationState): AdaptationResult {
        val previous = state.previousArrangement
            ?: return AdaptationResult.Blocked(state, "There is no accepted arrangement to undo.")
        return AdaptationResult.Applied(state.copy(
            arrangement = previous,
            level = ExperienceLevel.L0,
            proposalStatus = ProposalStatus.Reverted,
            previousArrangement = null,
            proposal = null
        ))
    }

    fun pin(state: AdaptationState, pinned: Boolean): AdaptationState = state.copy(pinned = pinned)

    /** Increment on any context change that should invalidate a pending proposal. */
    fun contextChanged(state: AdaptationState, continuity: ContinuityState = state.continuity): AdaptationState =
        state.copy(contextRevision = state.contextRevision + 1, continuity = continuity)

    private fun validate(state: AdaptationState, proposal: AdaptationProposal): String? = when {
        proposal.id.isBlank() -> "Proposal identity is missing."
        proposal.reason.isBlank() || proposal.evidence.isBlank() -> "Proposal needs a reason and evidence."
        proposal.contextRevision != state.contextRevision -> "Proposal context is stale. Review a fresh proposal."
        !proposal.confidence.isFinite() || proposal.confidence !in MIN_CONFIDENCE..1f -> "Proposal confidence is below the safe threshold."
        proposal.target !in supportedTargets[proposal.level].orEmpty() -> "This arrangement is unsupported by the UniDesign policy."
        proposal.level == ExperienceLevel.L1 && proposal.target != state.arrangement -> "L1 may highlight or explain, but cannot change arrangement."
        else -> null
    }

    /** Policy-owned capability matrix; proposal payloads cannot grant themselves support. */
    private val supportedTargets = mapOf(
        ExperienceLevel.L0 to setOf(Arrangement.Workbench),
        ExperienceLevel.L1 to Arrangement.entries.toSet(),
        ExperienceLevel.L2 to Arrangement.entries.toSet()
    )
}
