package com.unidesign.sdk.android

import dev.uniforge.uniui.runtime.*
import dev.uniforge.uniui.runtime.adaptation.*
import java.io.File
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class UniDesignAndroidSdkTest {

    private fun loadCatalogueJson(): String {
        val candidates = listOf(
            File("specs/catalogue/p2_component_catalogue.json"),
            File("../specs/catalogue/p2_component_catalogue.json")
        )
        val file = candidates.firstOrNull { it.exists() }
            ?: error("Could not locate specs/catalogue/p2_component_catalogue.json from ${File(".").absolutePath}")
        return file.readText()
    }

    private fun createSdk(): UniDesignAndroidSdk =
        UniDesignAndroidSdk(catalogueJson = loadCatalogueJson())

    private fun sampleContinuity() = ContinuityState(
        taskReference = "task-sdk-01",
        selectedItemId = "item-99",
        draft = "unsaved host draft text",
        scrollPosition = 24,
        progress = 0.75f,
        criticalInputActive = true
    )

    private fun validReport(
        disposition: RuntimeDisposition = RuntimeDisposition.ACCEPT,
        proposalId: String = "prop-sdk-01"
    ) = TrustedValidatorBoundary.signValidatedReport(
        RuntimeValidationReport(
            schemaVersion = "0.1.0",
            proposalId = proposalId,
            proposalVersion = "0.1.0",
            catalogueVersion = "0.1.0",
            policyVersion = "0.1.0",
            targetLevel = ExperienceLevel.L2,
            targetArrangement = Arrangement.Focus,
            disposition = disposition,
            normalizedOperations = listOf(
                NormalizedOperation(
                    operationId = "op-sdk-1",
                    opType = OperationType.PRIORITIZE,
                    targetComponentId = "UniPanel",
                    targetRecordId = "panel-primary",
                    variant = "Elevated",
                    priorityRank = 1
                )
            )
        )
    )

    private fun validContext() = RuntimeContextBinding(
        taskReference = "task-sdk-01",
        contextRevision = 1L,
        observedAtEpochMs = 1000L,
        expiresAtEpochMs = 20000L,
        windowClass = WindowClass.COMPACT
    )

    private fun validConfirmation(proposalId: String = "prop-sdk-01") = ConfirmationEnvelope(
        proposalId = proposalId,
        proposalVersion = "0.1.0",
        targetScope = UniAerEngine.DEFAULT_SCOPE,
        expiresAtEpochMs = 15000L,
        hostAuthorized = true
    )

    @Test
    fun `supportedComponentsForAndroid loads all canonical android_compose components`() {
        val sdk = createSdk()
        assertEquals(
            setOf(
                "UniActionButton",
                "UniStatusBadge",
                "UniPanel",
                "UniMetricCard",
                "UniAttentionItem",
                "UniDataRow",
                "ContinuitySurface",
                "UniBentoGrid",
                "UniPosSplitPane",
                "UniOrb",
                "UniCortexIntentDock"
            ),
            sdk.supportedComponentsForAndroid()
        )
    }

    @Test
    fun `initialSession starts at L0 with null renderPlan and preserves continuity`() {
        val sdk = createSdk()
        val continuity = sampleContinuity()

        val initial = sdk.initialSession(continuity)

        assertEquals(ExperienceLevel.L0, initial.state.activeLevel)
        assertEquals(Arrangement.Workbench, initial.state.activeArrangement)
        assertNull(initial.renderPlan)
        assertEquals(continuity, initial.state.continuity)
        assertTrue(initial.explanation.contains("L0"))
    }

    @Test
    fun `applyProposal admits L2 with RenderPlan and revertToL0 restores L0 preserving continuity`() {
        val sdk = createSdk()
        val continuity = sampleContinuity()
        val initial = sdk.initialSession(continuity)

        val input = UniAerRuntimeInput(
            report = validReport(),
            context = validContext(),
            confirmation = validConfirmation(),
            nowEpochMs = 5000L
        )

        val (decision, appliedSnapshot) = sdk.applyProposal(initial, input)

        assertTrue(decision is UniAerDecision.Applied)
        assertEquals(ExperienceLevel.L2, appliedSnapshot.state.activeLevel)
        assertEquals(Arrangement.Focus, appliedSnapshot.state.activeArrangement)
        assertEquals(continuity, appliedSnapshot.state.continuity)
        val plan = appliedSnapshot.renderPlan
        assertNotNull(plan)
        assertEquals(ExperienceLevel.L2, plan?.level)
        assertEquals(Arrangement.Focus, plan?.arrangement)
        assertEquals(listOf("panel-primary"), plan?.prioritizedRecordIds)
        assertEquals("Elevated", plan?.componentVariants?.get("UniPanel"))
        assertTrue(appliedSnapshot.explanation.contains("L2"))
        assertTrue(appliedSnapshot.explanation.contains("prop-sdk-01"))

        val revertedSnapshot = sdk.revertToL0(appliedSnapshot, nowEpochMs = 6000L)

        assertEquals(ExperienceLevel.L0, revertedSnapshot.state.activeLevel)
        assertEquals(Arrangement.Workbench, revertedSnapshot.state.activeArrangement)
        assertNull(revertedSnapshot.renderPlan)
        assertEquals(continuity, revertedSnapshot.state.continuity)
        assertTrue(revertedSnapshot.explanation.contains("L0"))
    }

    @Test
    fun `applyProposal fails closed to L0 with null renderPlan on rejected report`() {
        val sdk = createSdk()
        val continuity = sampleContinuity()
        val initial = sdk.initialSession(continuity)

        val rejectedInput = UniAerRuntimeInput(
            report = validReport(disposition = RuntimeDisposition.REJECT, proposalId = "prop-sdk-rejected"),
            context = validContext(),
            confirmation = validConfirmation(proposalId = "prop-sdk-rejected"),
            nowEpochMs = 5000L
        )

        val (decision, fallbackSnapshot) = sdk.applyProposal(initial, rejectedInput)

        assertTrue(decision is UniAerDecision.FallbackL0)
        val fallback = decision as UniAerDecision.FallbackL0
        assertEquals(RuntimeFailureClass.UNVALIDATED_DISPOSITION, fallback.failureClass)
        assertEquals(ExperienceLevel.L0, fallbackSnapshot.state.activeLevel)
        assertEquals(Arrangement.Workbench, fallbackSnapshot.state.activeArrangement)
        assertNull(fallbackSnapshot.renderPlan)
        assertEquals(continuity, fallbackSnapshot.state.continuity)
        assertTrue(fallbackSnapshot.explanation.contains("L0"))
    }
}
