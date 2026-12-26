package com.unidesign.showcase

import com.unidesign.showcase.ui.components.UniComponentCatalog
import com.unidesign.showcase.ui.components.UniComponentId
import com.unidesign.showcase.ui.components.UniComponentDefinition
import com.unidesign.showcase.ui.components.UniComponentLifecycle
import com.unidesign.showcase.ui.components.UniComponentResolution
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class UniComponentCatalogTest {
    @Test
    fun catalogHasStableIdsAndExplicitComponentVersions() {
        assertEquals("0.1.0", UniComponentCatalog.CATALOG_VERSION)
        assertEquals(6, UniComponentCatalog.definitions.size)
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
