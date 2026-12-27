package dev.uniforge.uniui.runtime

import dev.uniforge.uniui.runtime.adaptation.Arrangement
import dev.uniforge.uniui.runtime.adaptation.ExperienceLevel
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNotNull
import kotlin.test.assertTrue

class UniRuntimeTest {
    @Test
    fun trustedComponentRegistryParsesGeneratedCatalogue() {
        val registry = TrustedComponentRegistry.fromCatalogueJson(GeneratedSharedContracts.CATALOGUE_JSON)
        assertEquals("0.1.0", registry.schemaVersion)
        assertEquals("0.1.0", registry.catalogueVersion)
        assertNotNull(registry.find("UniActionButton"))
        assertNotNull(registry.find("UniPanel"))
        assertTrue(registry.allComponentIds().contains("ContinuitySurface"))
    }

    @Test
    fun sha256ProducesDeterministic32ByteDigest() {
        val digest = sha256("uniui-aer".encodeToByteArray())
        assertEquals(32, digest.size)
        assertTrue(digest.contentEquals(sha256("uniui-aer".encodeToByteArray())))
        assertFalse(digest.contentEquals(sha256("other".encodeToByteArray())))
    }

    @Test
    fun validatorBoundarySignsAndVerifiesReport() {
        val unsigned = RuntimeValidationReport(
            schemaVersion = "0.1.0",
            proposalId = "prop-1",
            proposalVersion = "1",
            catalogueVersion = "0.1.0",
            policyVersion = "0.1.0",
            targetLevel = ExperienceLevel.L1,
            targetArrangement = Arrangement.Focus,
            disposition = RuntimeDisposition.ACCEPT,
            fallbackLevel = ExperienceLevel.L0,
            normalizedOperations = listOf(
                NormalizedOperation(
                    operationId = "op-1",
                    opType = OperationType.VARIANT,
                    targetComponentId = "UniActionButton",
                    targetRecordId = "btn-1",
                    variant = "Primary",
                    reversible = true
                )
            )
        )
        assertFalse(UniAerContracts.canAdmit(unsigned))
        val signed = TrustedValidatorBoundary.signValidatedReport(unsigned)
        assertTrue(UniAerContracts.canAdmit(signed))
    }
}
