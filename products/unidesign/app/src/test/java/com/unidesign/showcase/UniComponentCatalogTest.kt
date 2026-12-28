package com.unidesign.showcase

import dev.uniforge.uniui.components.UniComponentCatalog
import dev.uniforge.uniui.components.UniComponentId
import dev.uniforge.uniui.components.UniComponentDefinition
import dev.uniforge.uniui.components.UniComponentLifecycle
import dev.uniforge.uniui.components.UniComponentResolution
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class UniComponentCatalogTest {
    @Test
    fun catalogHasStableIdsAndExplicitComponentVersions() {
        assertEquals("0.1.0", UniComponentCatalog.CATALOG_VERSION)
        assertEquals(10, UniComponentCatalog.definitions.size)
        assertTrue(UniComponentCatalog.definitions.all { it.version.isNotBlank() })
        assertEquals(
            UniComponentId.entries.map { it.stableId }.toSet().size,
            UniComponentCatalog.definitions.map { it.id.stableId }.toSet().size
        )
    }

    @Test
    fun knownStableComponentResolvesToItsDefinition() {
        val result = UniComponentCatalog.resolve(UniComponentId.DataRow.stableId)
        assertTrue(result is UniComponentResolution.Supported)
        assertEquals(UniComponentId.DataRow, (result as UniComponentResolution.Supported).definition.id)

        listOf(
            UniComponentId.BentoGrid,
            UniComponentId.PosSplitPane,
            UniComponentId.Orb,
            UniComponentId.CortexIntentDock
        ).forEach { id ->
            val resolved = UniComponentCatalog.resolve(id.stableId)
            assertTrue(resolved is UniComponentResolution.Supported)
            assertEquals(id, (resolved as UniComponentResolution.Supported).definition.id)
        }
    }

    @Test
    fun unknownComponentFailsClosedToUnsupportedResolution() {
        val result = UniComponentCatalog.resolve("uni.unknown-widget")
        assertEquals(
            UniComponentResolution.Unsupported("uni.unknown-widget"),
            result
        )
    }
    @Test
    fun deprecatedComponentFailsClosedEvenWhenReplacementIsDeclared() {
        val deprecated = UniComponentDefinition(
            id = UniComponentId.StatusBadge,
            version = "0.9.0",
            lifecycle = UniComponentLifecycle.Deprecated,
            replacementId = UniComponentId.StatusBadge
        )
        val result = UniComponentCatalog.resolve(listOf(deprecated), deprecated.id.stableId)
        assertEquals(UniComponentResolution.Unsupported(deprecated.id.stableId), result)
    }

}
