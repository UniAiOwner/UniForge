package com.unidesign.operator.unicortex

import com.unidesign.sdk.android.SdkSessionSnapshot
import com.unidesign.sdk.android.UniDesignAndroidSdk
import com.unidesign.showcase.runtime.ConfirmationEnvelope
import com.unidesign.showcase.runtime.NormalizedOperation
import com.unidesign.showcase.runtime.OperationType
import com.unidesign.showcase.runtime.RuntimeContextBinding
import com.unidesign.showcase.runtime.TrustedComponentRegistry
import com.unidesign.showcase.runtime.UniAerDecision
import com.unidesign.showcase.runtime.UniAerRuntimeInput
import com.unidesign.showcase.runtime.WindowClass
import com.unidesign.showcase.ui.adaptation.Arrangement
import com.unidesign.showcase.ui.adaptation.ContinuityState
import com.unidesign.showcase.ui.adaptation.ExperienceLevel

enum class PilotScenarioTier {
    L0_BASELINE,
    L1_ASSISTIVE,
    L2_ADAPTIVE,
    L3_INELIGIBLE_COMPOSITION,
    REJECT_SPOOFED_HOST_OUTCOME
}

data class PilotTrialResult(
    val tier: PilotScenarioTier,
    val intent: PilotIntent,
    val proposal: PilotExperienceProposal,
    val auditEntry: PilotAuditTrailEntry,
    val decision: UniAerDecision,
    val snapshot: SdkSessionSnapshot,
    val hostTransactionRewound: Boolean = false
)

/**
 * P6.2 & P6.3 UniCortex Flagship operator Workflow: Agentic Task Triage & Approval Queue.
 * Traceable pipeline: Intent -> ExperienceProposal -> P3PilotProposalValidator ->
 *   UniDesignAndroidSdk (P4 UniAER + Host Confirmation) -> RenderPlan -> Outcome.
 */
class UniCortexPilotWorkflow(
    private val sdk: UniDesignAndroidSdk,
    private val registry: TrustedComponentRegistry
) {

    fun startBaseline(
        taskRef: String = "unicortex-triage-01",
        draft: String = "",
        scrollPosition: Int = 0
    ): SdkSessionSnapshot = sdk.initialSession(
        ContinuityState(
            taskReference = taskRef,
            selectedItemId = "task-item-1",
            draft = draft,
            scrollPosition = scrollPosition,
            progress = 0.25f,
            criticalInputActive = draft.isNotEmpty()
        )
    )

    fun runTrial(
        tier: PilotScenarioTier,
        current: SdkSessionSnapshot,
        nowEpochMs: Long = 5000L,
        confirmation: ConfirmationEnvelope? = null,
        contextOverride: RuntimeContextBinding? = null
    ): PilotTrialResult {
        val taskRef = current.state.continuity.taskReference
        val context = contextOverride ?: RuntimeContextBinding(
            taskReference = taskRef,
            contextRevision = 1L,
            observedAtEpochMs = nowEpochMs - 1000L,
            expiresAtEpochMs = nowEpochMs + 10_000L,
            windowClass = WindowClass.COMPACT
        )

        val intent = PilotIntent(
            intentId = "intent-${tier.name.lowercase()}",
            taskReference = taskRef,
            lifecycleStatus = IntentLifecycleStatus.STATED,
            desiredOutcome = "Triage pending agentic approval queue."
        )

        val proposal = when (tier) {
            PilotScenarioTier.L0_BASELINE -> PilotExperienceProposal(
                proposalId = "operator-l0-01",
                intentId = intent.intentId,
                targetLevel = ExperienceLevel.L0,
                targetArrangement = Arrangement.Workbench,
                operations = emptyList()
            )

            PilotScenarioTier.L1_ASSISTIVE -> PilotExperienceProposal(
                proposalId = "operator-l1-01",
                intentId = intent.intentId,
                targetLevel = ExperienceLevel.L1,
                targetArrangement = Arrangement.Workbench,
                operations = listOf(
                    NormalizedOperation(
                        "op-l1-badge",
                        OperationType.ANNOTATE,
                        "UniStatusBadge",
                        "triage-badge-1",
                        annotationText = "Pending operator approval",
                        tone = "Warning"
                    )
                )
            )

            PilotScenarioTier.L2_ADAPTIVE -> PilotExperienceProposal(
                proposalId = "operator-l2-01",
                intentId = intent.intentId,
                targetLevel = ExperienceLevel.L2,
                targetArrangement = Arrangement.Focus,
                operations = listOf(
                    NormalizedOperation(
                        "op-l2-panel",
                        OperationType.PRIORITIZE,
                        "UniPanel",
                        "triage-queue-1",
                        variant = "Elevated",
                        priorityRank = 1
                    )
                ),
                usesInferredContext = true
            )

            PilotScenarioTier.L3_INELIGIBLE_COMPOSITION -> PilotExperienceProposal(
                proposalId = "operator-l3-01",
                intentId = intent.intentId,
                targetLevel = ExperienceLevel.L2,
                targetArrangement = Arrangement.Focus,
                operations = listOf(
                    NormalizedOperation(
                        "op-l3-unregistered",
                        OperationType.PRIORITIZE,
                        "UnverifiedDynamicCanvas",
                        "triage-canvas-1",
                        priorityRank = 1
                    )
                )
            )

            PilotScenarioTier.REJECT_SPOOFED_HOST_OUTCOME -> PilotExperienceProposal(
                proposalId = "operator-spoof-01",
                intentId = intent.intentId,
                targetLevel = ExperienceLevel.L1,
                targetArrangement = Arrangement.Workbench,
                operations = listOf(
                    NormalizedOperation(
                        "op-spoof-badge",
                        OperationType.ANNOTATE,
                        "UniStatusBadge",
                        "triage-badge-1",
                        annotationText = "Auto-approved",
                        tone = "Success"
                    )
                ),
                hostClaimedConfirmed = true
            )
        }

        val (validatedReport, auditEntry) = P3PilotProposalValidator.validate(intent, proposal, context, registry)
        val (decision, nextSnapshot) = sdk.applyProposal(
            current = current,
            input = UniAerRuntimeInput(validatedReport, context, confirmation, nowEpochMs),
            usesInferredSignals = proposal.usesInferredContext
        )
        return PilotTrialResult(
            tier = tier,
            intent = intent,
            proposal = proposal,
            auditEntry = auditEntry,
            decision = decision,
            snapshot = nextSnapshot
        )
    }

    fun revertToBaseline(current: SdkSessionSnapshot, nowEpochMs: Long = 7000L): SdkSessionSnapshot =
        sdk.revertToL0(current, nowEpochMs, "UniCortex operator operator reverted to L0 baseline")
}
