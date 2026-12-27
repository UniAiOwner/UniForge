package com.unidesign.showcase.ui.adaptation

import dev.uniforge.uniui.runtime.adaptation.*

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ExperienceAdaptationTest {
    private val base = AdaptationState(
        contextRevision = 4,
        continuity = ContinuityState("task-42", "item-7", "draft note", 128, 0.6f)
    )

    private fun proposal(
        level: ExperienceLevel = ExperienceLevel.L2,
        target: Arrangement = Arrangement.Focus,
        revision: Long = base.contextRevision,
        confidence: Float = 0.92f,
        id: String = "proposal-1",
        reason: String = "Focus on the selected task",
        evidence: String = "Synthetic workload fixture"
    ) = AdaptationProposal(id, level, target, revision, confidence, reason, evidence)

    @Test fun validL2ProposalExplainsEvidenceAcceptsAndPreservesAllContinuityFields() {
        val pending = (ExperienceAdaptation.propose(base, proposal()) as AdaptationResult.Applied).state
        assertTrue(pending.explanation!!.contains("Synthetic workload fixture"))
        val accepted = (ExperienceAdaptation.accept(pending) as AdaptationResult.Applied).state
        assertEquals(Arrangement.Focus, accepted.arrangement)
        assertEquals(base.continuity, accepted.continuity)
        assertEquals(base.continuity.taskReference, accepted.continuity.taskReference)
        assertEquals(base.continuity.selectedItemId, accepted.continuity.selectedItemId)
        assertEquals(base.continuity.draft, accepted.continuity.draft)
        assertEquals(base.continuity.scrollPosition, accepted.continuity.scrollPosition)
        assertEquals(base.continuity.progress, accepted.continuity.progress, 0f)
        assertEquals(ProposalStatus.Accepted, accepted.proposalStatus)
        assertTrue(ExperienceAdaptation.accept(accepted) is AdaptationResult.Blocked)
    }

    @Test fun staleUnsupportedAndMalformedProposalsFailClosed() {
        assertTrue(ExperienceAdaptation.propose(base, proposal(revision = 3)) is AdaptationResult.Blocked)
        assertTrue(ExperienceAdaptation.propose(base, proposal(level = ExperienceLevel.L0, target = Arrangement.Focus)) is AdaptationResult.Blocked)
        assertTrue(ExperienceAdaptation.propose(base, proposal(id = " ")) is AdaptationResult.Blocked)
        assertTrue(ExperienceAdaptation.propose(base, proposal(reason = " ")) is AdaptationResult.Blocked)
        assertTrue(ExperienceAdaptation.propose(base, proposal(evidence = " ")) is AdaptationResult.Blocked)
        assertTrue(ExperienceAdaptation.propose(base, proposal(confidence = Float.NaN)) is AdaptationResult.Blocked)
        assertTrue(ExperienceAdaptation.propose(base, proposal(confidence = 1.01f)) is AdaptationResult.Blocked)
    }

    @Test fun l0RemainsStableAndL1MayOnlyExplainCurrentArrangement() {
        val l0 = (ExperienceAdaptation.propose(base, proposal(level = ExperienceLevel.L0, target = base.arrangement)) as AdaptationResult.Applied).state
        assertEquals(base.arrangement, (ExperienceAdaptation.accept(l0) as AdaptationResult.Applied).state.arrangement)
        val l1 = (ExperienceAdaptation.propose(base, proposal(level = ExperienceLevel.L1, target = base.arrangement)) as AdaptationResult.Applied).state
        val acceptedL1 = (ExperienceAdaptation.accept(l1) as AdaptationResult.Applied).state
        assertEquals(base.arrangement, acceptedL1.arrangement)
        assertEquals(ExperienceLevel.L1, acceptedL1.level)
        assertTrue(ExperienceAdaptation.propose(base, proposal(level = ExperienceLevel.L1, target = Arrangement.Focus)) is AdaptationResult.Blocked)
    }

    @Test fun pinnedAndCriticalInputBlockL2LayoutChange() {
        val pinned = ExperienceAdaptation.pin(base, true)
        val pendingPinned = (ExperienceAdaptation.propose(pinned, proposal()) as AdaptationResult.Applied).state
        assertTrue(ExperienceAdaptation.accept(pendingPinned) is AdaptationResult.Blocked)
        val critical = base.copy(continuity = base.continuity.copy(criticalInputActive = true))
        val pendingCritical = (ExperienceAdaptation.propose(critical, proposal()) as AdaptationResult.Applied).state
        assertTrue(ExperienceAdaptation.accept(pendingCritical) is AdaptationResult.Blocked)
    }

    @Test fun dismissAndRejectCannotBeAccepted() {
        val pending = (ExperienceAdaptation.propose(base, proposal()) as AdaptationResult.Applied).state
        val dismissed = ExperienceAdaptation.dismiss(pending)
        assertEquals(ProposalStatus.Dismissed, dismissed.proposalStatus)
        assertEquals(base.arrangement, dismissed.arrangement)
        assertEquals(base.continuity, dismissed.continuity)
        assertTrue(ExperienceAdaptation.accept(dismissed) is AdaptationResult.Blocked)
        val rejected = ExperienceAdaptation.reject(pending, "Policy declined")
        assertEquals(ProposalStatus.Rejected, rejected.proposalStatus)
        assertEquals(base.arrangement, rejected.arrangement)
        assertEquals(base.continuity, rejected.continuity)
        assertTrue(ExperienceAdaptation.accept(rejected) is AdaptationResult.Blocked)
    }

    @Test fun revertRestoresPreviousArrangementWithoutLosingContinuity() {
        val pending = (ExperienceAdaptation.propose(base, proposal()) as AdaptationResult.Applied).state
        val accepted = (ExperienceAdaptation.accept(pending) as AdaptationResult.Applied).state
        val reverted = (ExperienceAdaptation.revert(accepted) as AdaptationResult.Applied).state
        assertEquals(base.arrangement, reverted.arrangement)
        assertEquals(base.continuity, reverted.continuity)
        assertEquals(ProposalStatus.Reverted, reverted.proposalStatus)
        assertEquals(null, reverted.previousArrangement)
    }

    @Test fun contextChangeInvalidatesProposalAndPreservesNewContinuity() {
        val pending = (ExperienceAdaptation.propose(base, proposal()) as AdaptationResult.Applied).state
        val updatedContinuity = base.continuity.copy(draft = "new draft")
        val changed = ExperienceAdaptation.contextChanged(pending, updatedContinuity)
        assertTrue(ExperienceAdaptation.accept(changed) is AdaptationResult.Blocked)
        assertEquals(updatedContinuity, changed.continuity)
    }
}
