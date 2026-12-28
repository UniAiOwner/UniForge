package com.unidesign.showcase.runtime

import dev.uniforge.uniui.runtime.*

import dev.uniforge.uniui.runtime.adaptation.Arrangement
import dev.uniforge.uniui.runtime.adaptation.ExperienceLevel
import java.io.File
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class TrustedComponentRegistryTest {

    private fun loadCanonicalCatalogue(): TrustedComponentRegistry {
        val candidates = listOf(
            File("specs/catalogue/p2_component_catalogue.json"),
            File("../specs/catalogue/p2_component_catalogue.json")
        )
        val file = candidates.firstOrNull { it.exists() }
            ?: error("Could not locate specs/catalogue/p2_component_catalogue.json from ${File(".").absolutePath}")
        return TrustedComponentRegistry.fromCatalogueJson(file.readText())
    }

    private fun reportFor(
        op: NormalizedOperation,
        schemaVer: String = "0.1.0",
        catalogueVer: String = "0.1.0",
        level: ExperienceLevel = ExperienceLevel.L2
    ) = RuntimeValidationReport(
        schemaVersion = schemaVer,
        proposalId = "prop-01",
        proposalVersion = "0.1.0",
        catalogueVersion = catalogueVer,
        policyVersion = "0.1.0",
        targetLevel = level,
        targetArrangement = Arrangement.Focus,
        disposition = RuntimeDisposition.ACCEPT,
        normalizedOperations = listOf(op)
    )

    @Test
    fun `canonical P2 catalogue loads all 11 components and resolves valid UniPanel op`() {
        val registry = loadCanonicalCatalogue()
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
            registry.allComponentIds()
        )
        val op = NormalizedOperation(
            operationId = "op-1",
            opType = OperationType.PRIORITIZE,
            targetComponentId = "UniPanel",
            targetRecordId = "panel-1",
            variant = "Elevated",
            priorityRank = 1
        )
        val res = registry.resolveForReport(reportFor(op), "android_compose")
        assertTrue(res is RegistryResolutionResult.Resolved)
    }

    @Test
    fun `unknown component and unsupported platform fail closed`() {
        val registry = loadCanonicalCatalogue()
        val unknown = NormalizedOperation("op-1", OperationType.PRIORITIZE, "UnknownWidget", "rec-1")
        val res1 = registry.resolveForReport(reportFor(unknown), "android_compose")
        assertEquals(RuntimeFailureClass.REGISTRY_REJECTED, (res1 as RegistryResolutionResult.Rejected).failureClass)

        val valid = NormalizedOperation("op-2", OperationType.PRIORITIZE, "UniPanel", "rec-1", variant = "Elevated")
        val res2 = registry.resolveForReport(reportFor(valid), "web_react")
        assertEquals(RuntimeFailureClass.REGISTRY_REJECTED, (res2 as RegistryResolutionResult.Rejected).failureClass)
    }

    @Test
    fun `major version mismatch fails closed with VERSION_MISMATCH`() {
        val registry = loadCanonicalCatalogue()
        val valid = NormalizedOperation("op-1", OperationType.PRIORITIZE, "UniPanel", "rec-1", variant = "Elevated")
        val res = registry.resolveForReport(reportFor(valid, catalogueVer = "2.0.0"), "android_compose")
        assertEquals(RuntimeFailureClass.VERSION_MISMATCH, (res as RegistryResolutionResult.Rejected).failureClass)
    }

    @Test
    fun `capability escalation on variant level or dimension fails closed`() {
        val registry = loadCanonicalCatalogue()
        val badVariant = NormalizedOperation("op-1", OperationType.VARIANT, "UniPanel", "rec-1", variant = "NeonFlash")
        val resVar = registry.resolveForReport(reportFor(badVariant), "android_compose")
        assertEquals(RuntimeFailureClass.REGISTRY_REJECTED, (resVar as RegistryResolutionResult.Rejected).failureClass)

        val badLevel = NormalizedOperation("op-2", OperationType.VARIANT, "UniActionButton", "btn-1", variant = "Primary")
        val resLvl = registry.resolveForReport(reportFor(badLevel, level = ExperienceLevel.L2), "android_compose")
        assertEquals(RuntimeFailureClass.REGISTRY_REJECTED, (resLvl as RegistryResolutionResult.Rejected).failureClass)

        val badReorder = NormalizedOperation("op-3", OperationType.PRIORITIZE, "ContinuitySurface", "cs-1", variant = "Focus")
        val resReo = registry.resolveForReport(reportFor(badReorder), "android_compose")
        assertEquals(RuntimeFailureClass.REGISTRY_REJECTED, (resReo as RegistryResolutionResult.Rejected).failureClass)
    }

    @Test
    fun `deprecated component is rejected`() {
        val base = loadCanonicalCatalogue()
        val panel = base.find("UniPanel")!!.copy(lifecycleStatus = ComponentLifecycleStatus.DEPRECATED)
        val deprecatedRegistry = TrustedComponentRegistry("0.1.0", "0.1.0", mapOf("UniPanel" to panel))
        val op = NormalizedOperation("op-1", OperationType.VARIANT, "UniPanel", "rec-1", variant = "Elevated")
        val res = deprecatedRegistry.resolveForReport(reportFor(op), "android_compose")
        assertEquals(RuntimeFailureClass.REGISTRY_REJECTED, (res as RegistryResolutionResult.Rejected).failureClass)
    }
}
