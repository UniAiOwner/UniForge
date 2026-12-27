package dev.uniforge.uniui.tokens

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class UniTokensTest {
    @Test
    fun defaultStyleContractProvidesLightAndDarkPacks() {
        val light = defaultUniStyleContract(darkTheme = false)
        val dark = defaultUniStyleContract(darkTheme = true)

        assertEquals("warm-editorial-light", light.stylePackId)
        assertEquals("warm-editorial-dark", dark.stylePackId)
        assertTrue(light.surfacePhysics.minTouchTargetDp >= 48)
        assertTrue(dark.tabularNumerals)
    }
}
