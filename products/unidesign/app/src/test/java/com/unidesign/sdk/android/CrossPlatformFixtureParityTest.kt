package com.unidesign.sdk.android

import com.unidesign.operator.unicortex.IntentLifecycleStatus
import com.unidesign.operator.unicortex.P3PilotProposalValidator
import com.unidesign.operator.unicortex.PilotIntent
import dev.uniforge.uniui.runtime.ConfirmationEnvelope
import dev.uniforge.uniui.runtime.GeneratedSharedContracts
import dev.uniforge.uniui.runtime.RuntimeContextBinding
import dev.uniforge.uniui.runtime.RuntimeDisposition
import dev.uniforge.uniui.runtime.TrustedComponentRegistry
import dev.uniforge.uniui.runtime.UniAerDecision
import dev.uniforge.uniui.runtime.UniAerEngine
import dev.uniforge.uniui.runtime.UniAerRuntimeInput
import dev.uniforge.uniui.runtime.WindowClass
import dev.uniforge.uniui.runtime.adaptation.ContinuityState
import dev.uniforge.uniui.runtime.adaptation.ExperienceLevel
import java.io.File
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * P5.5 Cross-Platform Conformance Parity (Kotlin/Android side).
 * Discovers every valid and adversarial raw proposal fixture from disk and executes
 * it through P3PilotProposalValidator.validateRawProposalJson -> UniDesignAndroidSdk.
 */
class CrossPlatformFixtureParityTest {

    private fun rootDir(): File =
        if (File("specs").exists()) File(".") else File("..")

    @Test
    fun `generated kotlin contracts match canonical catalogue and tokens`() {
        val catJson = File(rootDir(), "specs/catalogue/p2_component_catalogue.json").readText()
        val registry = TrustedComponentRegistry.fromCatalogueJson(catJson)
        assertEquals(GeneratedSharedContracts.CONTRACT_SCHEMA_VERSION, registry.schemaVersion)
        assertEquals(GeneratedSharedContracts.CATALOGUE_VERSION, registry.catalogueVersion)
        assertEquals(GeneratedSharedContracts.REGISTERED_COMPONENT_IDS.toSet(), registry.allComponentIds())
        val catalogue = JSONObject(GeneratedSharedContracts.CATALOGUE_JSON)
        assertEquals(registry.allComponentIds().size, catalogue.getJSONArray("components").length())
        val tokens = JSONObject(GeneratedSharedContracts.DESIGN_TOKENS_JSON)
        assertTrue(tokens.getJSONObject("themes").getJSONObject("light").getJSONObject("color").has("primary"))
        assertTrue(tokens.getJSONObject("themes").getJSONObject("dark").getJSONObject("color").has("primary"))
        assertTrue(tokens.getJSONObject("shape").getJSONObject("radiusDp").has("lg"))
        assertTrue(tokens.getJSONObject("typography").getJSONObject("roles").has("bodyMedium"))
    }

    @Test
    fun `android sdk defaults to the generated canonical catalogue`() {
        val sdk = UniDesignAndroidSdk()
        assertEquals(GeneratedSharedContracts.REGISTERED_COMPONENT_IDS.toSet(), sdk.supportedComponentsForAndroid())
    }

    @Test
    fun `all valid and adversarial raw proposal fixtures satisfy Kotlin P3-P4 parity`() {
        val root = rootDir()
        val catJson = File(root, "specs/catalogue/p2_component_catalogue.json").readText()
        val registry = TrustedComponentRegistry.fromCatalogueJson(catJson)
        val sdk = UniDesignAndroidSdk(catJson)
        val session = sdk.initialSession(ContinuityState("synth-task-retail-01", null, "keep-draft", 0, 0f))
        val context = RuntimeContextBinding("synth-task-retail-01", 1L, 1000L, 10_000L, WindowClass.COMPACT)
        val intent = PilotIntent("intent-synthetic-retail-01", "synth-task-retail-01", IntentLifecycleStatus.STATED, "Review items")

        val validFiles = File(root, "specs/fixtures/valid")
            .listFiles { _, name -> name.startsWith("proposal_") && name.endsWith(".json") }
            ?.sortedBy { it.name }
            .orEmpty()
        assertTrue("Expected at least 1 valid proposal fixture", validFiles.isNotEmpty())

        for (vf in validFiles) {
            val raw = vf.readText()
            val (rep, audit) = P3PilotProposalValidator.validateRawProposalJson(raw, intent, context, registry)
            assertEquals("Expected ACCEPT for ${vf.name}", RuntimeDisposition.ACCEPT, rep.disposition)
            assertTrue(audit.findingCodes.isEmpty())
            val conf = ConfirmationEnvelope(rep.proposalId, "0.1.0", UniAerEngine.DEFAULT_SCOPE, 9000L, hostAuthorized = true)
            val (dec, snap) = sdk.applyProposal(session, UniAerRuntimeInput(rep, context, conf, 5000L))
            assertTrue("Expected Applied for ${vf.name}", dec is UniAerDecision.Applied)
            assertEquals("keep-draft", snap.state.continuity.draft)
        }

        val advFiles = File(root, "specs/fixtures/adversarial")
            .listFiles { _, name -> name.startsWith("proposal_") && name.endsWith(".json") }
            ?.sortedBy { it.name }
            .orEmpty()
        assertTrue("Expected at least 4 adversarial proposal fixtures, got ${advFiles.size}", advFiles.size >= 4)

        for (af in advFiles) {
            val raw = af.readText()
            val (rep, audit) = P3PilotProposalValidator.validateRawProposalJson(raw, intent, context, registry)
            assertEquals("Expected REJECT for ${af.name}", RuntimeDisposition.REJECT, rep.disposition)
            assertTrue("Expected non-empty findings for ${af.name}", audit.findingCodes.isNotEmpty())
            assertEquals(ExperienceLevel.L0, rep.fallbackLevel)
            assertTrue(rep.normalizedOperations.isEmpty())
            val conf = ConfirmationEnvelope(rep.proposalId, "0.1.0", UniAerEngine.DEFAULT_SCOPE, 9000L, hostAuthorized = true)
            val (dec, snap) = sdk.applyProposal(session, UniAerRuntimeInput(rep, context, conf, 5000L))
            assertTrue("Expected FallbackL0 for ${af.name}", dec is UniAerDecision.FallbackL0)
            assertEquals(ExperienceLevel.L0, snap.state.activeLevel)
            assertEquals("keep-draft", snap.state.continuity.draft)
        }
    }

    @Test
    fun malformedTargetExperienceLevelFailsClosedWithSchemaInvalid() {
        val root = rootDir()
        val catJson = File(root, "specs/catalogue/p2_component_catalogue.json").readText()
        val registry = TrustedComponentRegistry.fromCatalogueJson(catJson)
        val sdk = UniDesignAndroidSdk(catJson)
        val session = sdk.initialSession(ContinuityState("synth-task-retail-01", null, "keep-draft", 0, 0f))
        val context = RuntimeContextBinding("synth-task-retail-01", 1L, 1000L, 10_000L, WindowClass.COMPACT)
        val intent = PilotIntent("intent-synthetic-retail-01", "synth-task-retail-01", IntentLifecycleStatus.STATED, "Review items")

        val malformedRaw = """
            {
              "proposal_id": "prop-malformed-level",
              "proposal_version": "0.1.0",
              "intent_id": "intent-synthetic-retail-01",
              "target_experience_level": "L9",
              "impact_class": "medium",
              "fallback_level": "L0",
              "reversibility": { "reversible": true, "revert_mode": "revert_to_l0" },
              "explanation": { "summary": "Invalid level", "reason": "Malformed level test" },
              "operations": []
            }
        """.trimIndent()

        val (rep, audit) = P3PilotProposalValidator.validateRawProposalJson(malformedRaw, intent, context, registry)
        assertEquals(RuntimeDisposition.REJECT, rep.disposition)
        assertTrue("Expected P3_SCHEMA_INVALID finding", audit.findingCodes.contains("P3_SCHEMA_INVALID"))
        assertEquals(ExperienceLevel.L0, rep.fallbackLevel)
        assertTrue(rep.normalizedOperations.isEmpty())

        val conf = ConfirmationEnvelope(rep.proposalId, "0.1.0", UniAerEngine.DEFAULT_SCOPE, 9000L, hostAuthorized = true)
        val (dec, snap) = sdk.applyProposal(session, UniAerRuntimeInput(rep, context, conf, 5000L))
        assertTrue("Expected FallbackL0 for malformed level", dec is UniAerDecision.FallbackL0)
        assertEquals(ExperienceLevel.L0, snap.state.activeLevel)
        assertEquals("keep-draft", snap.state.continuity.draft)
    }
}
