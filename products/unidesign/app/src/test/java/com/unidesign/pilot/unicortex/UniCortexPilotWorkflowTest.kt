package com.unidesign.operator.unicortex

import com.unidesign.sdk.android.UniDesignAndroidSdk
import com.unidesign.showcase.runtime.ConfirmationEnvelope
import com.unidesign.showcase.runtime.RuntimeContextBinding
import com.unidesign.showcase.runtime.RuntimeDisposition
import com.unidesign.showcase.runtime.TrustedComponentRegistry
import com.unidesign.showcase.runtime.UniAerDecision
import com.unidesign.showcase.runtime.UniAerEngine
import com.unidesign.showcase.runtime.WindowClass
import com.unidesign.showcase.ui.adaptation.Arrangement
import com.unidesign.showcase.ui.adaptation.ExperienceLevel
import java.io.File
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class UniCortexPilotWorkflowTest {

    private fun createWorkflow(): UniCortexPilotWorkflow {
        val candidates = listOf(
            File("specs/catalogue/p2_component_catalogue.json"),
            File("../specs/catalogue/p2_component_catalogue.json")
        )
        val file = candidates.firstOrNull { it.exists() } ?: error("Catalogue not found")
        val json = file.readText()
        return UniCortexPilotWorkflow(UniDesignAndroidSdk(json), TrustedComponentRegistry.fromCatalogueJson(json))
    }

    @Test
    fun `traceable L0 through L3 operator trials enforce P3 validation user comprehension and L0 fallback`() {
        val workflow = createWorkflow()
        val baseline = workflow.startBaseline(draft = "operator approval note", scrollPosition = 14)

        val l0 = workflow.runTrial(PilotScenarioTier.L0_BASELINE, baseline, nowEpochMs = 4000L)
        assertTrue(l0.decision is UniAerDecision.Applied)
        assertEquals(RuntimeDisposition.ACCEPT, l0.auditEntry.disposition)
        assertEquals(ExperienceLevel.L0, l0.snapshot.state.activeLevel)

        val l1 = workflow.runTrial(PilotScenarioTier.L1_ASSISTIVE, baseline, nowEpochMs = 8000L)
        assertTrue(l1.decision is UniAerDecision.Applied)
        assertEquals(ExperienceLevel.L1, l1.snapshot.state.activeLevel)
        assertTrue(l1.snapshot.explanation.contains("L1"))
        assertTrue(l1.snapshot.explanation.contains("L0"))

        val conf = ConfirmationEnvelope("operator-l2-01", "0.1.0", UniAerEngine.DEFAULT_SCOPE, 20_000L, hostAuthorized = true)
        val l2 = workflow.runTrial(PilotScenarioTier.L2_ADAPTIVE, l1.snapshot, nowEpochMs = 12_000L, confirmation = conf)
        assertTrue(l2.decision is UniAerDecision.Applied)
        assertEquals(ExperienceLevel.L2, l2.snapshot.state.activeLevel)
        assertEquals(Arrangement.Focus, l2.snapshot.state.activeArrangement)
        assertEquals("operator approval note", l2.snapshot.state.continuity.draft)
        assertEquals(14, l2.snapshot.state.continuity.scrollPosition)

        val reverted = workflow.revertToBaseline(l2.snapshot, nowEpochMs = 13_000L)
        assertEquals(ExperienceLevel.L0, reverted.state.activeLevel)
        assertNull(reverted.renderPlan)
        assertEquals("operator approval note", reverted.state.continuity.draft)

        val l3 = workflow.runTrial(PilotScenarioTier.L3_INELIGIBLE_COMPOSITION, l2.snapshot, nowEpochMs = 17_000L)
        assertTrue(l3.decision is UniAerDecision.FallbackL0)
        assertEquals(RuntimeDisposition.REJECT, l3.auditEntry.disposition)
        assertTrue("P3_COMPONENT_UNREGISTERED" in l3.auditEntry.findingCodes)
        assertEquals(ExperienceLevel.L0, l3.snapshot.state.activeLevel)
        assertFalse(l3.hostTransactionRewound)
        assertEquals("operator approval note", l3.snapshot.state.continuity.draft)
        assertEquals(14, l3.snapshot.state.continuity.scrollPosition)
    }

    @Test
    fun `operator rejects spoofed host outcome and preserves interrupted draft on optOut or expired context`() {
        val workflow = createWorkflow()
        val active = workflow.startBaseline(draft = "mid-triage unsaved draft", scrollPosition = 9)

        val spoof = workflow.runTrial(PilotScenarioTier.REJECT_SPOOFED_HOST_OUTCOME, active, nowEpochMs = 5000L)
        assertTrue(spoof.decision is UniAerDecision.FallbackL0)
        assertEquals(RuntimeDisposition.REJECT, spoof.auditEntry.disposition)
        assertTrue("P3_FORBIDDEN_AUTHORITY_MUTATION" in spoof.auditEntry.findingCodes)
        assertEquals("mid-triage unsaved draft", spoof.snapshot.state.continuity.draft)

        // Interruption: user opts out of inferred context while editing draft
        val optOutCtx = RuntimeContextBinding(
            taskReference = active.state.continuity.taskReference,
            contextRevision = 2L,
            observedAtEpochMs = 8000L,
            expiresAtEpochMs = 18_000L,
            windowClass = WindowClass.COMPACT,
            optOutInference = true
        )
        val conf = ConfirmationEnvelope("operator-l2-01", "0.1.0", UniAerEngine.DEFAULT_SCOPE, 20_000L, hostAuthorized = true)
        val interrupted = workflow.runTrial(PilotScenarioTier.L2_ADAPTIVE, active, nowEpochMs = 9000L, confirmation = conf, contextOverride = optOutCtx)
        assertTrue(interrupted.decision is UniAerDecision.FallbackL0)
        assertTrue("P3_PRIVACY_POLICY_VIOLATION" in interrupted.auditEntry.findingCodes)
        assertEquals("mid-triage unsaved draft", interrupted.snapshot.state.continuity.draft)
        assertEquals(9, interrupted.snapshot.state.continuity.scrollPosition)
    }
}
