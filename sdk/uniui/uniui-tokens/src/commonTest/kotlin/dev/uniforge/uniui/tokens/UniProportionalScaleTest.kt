package dev.uniforge.uniui.tokens

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class UniProportionalScaleTest {

    @Test
    fun goldenLayoutRatios_sumToUnity_andPreserveAspect() {
        assertEquals(1.0f, UniLayoutRatios.GOLDEN_MAJOR + UniLayoutRatios.GOLDEN_MINOR, 0.0001f)
        assertEquals(1.618f, UniLayoutRatios.GOLDEN_ASPECT, 0.0001f)
    }

    @Test
    fun spacingTokens_enforceStrictGestaltProximityMonotonicity() {
        assertTrue(UniSpacing.SpaceXs < UniSpacing.SpaceSm)
        assertTrue(UniSpacing.SpaceSm < UniSpacing.SpaceMd)
        assertTrue(UniSpacing.SpaceMd < UniSpacing.SpaceLg)
        assertTrue(UniSpacing.SpaceLg < UniSpacing.SpaceXl)

        assertTrue(UniPosterSpacing.SPACE_XS < UniPosterSpacing.SPACE_SM)
        assertTrue(UniPosterSpacing.SPACE_SM < UniPosterSpacing.SPACE_MD)
        assertTrue(UniPosterSpacing.SPACE_MD < UniPosterSpacing.SPACE_LG)
        assertTrue(UniPosterSpacing.SPACE_LG < UniPosterSpacing.SPACE_XL)
    }

    @Test
    fun typeScales_matchPosterGoldenChain_andAppMajorThirdFloor() {
        assertEquals(listOf(110, 68, 42, 26), UniTypeScale.posterScale(110f))
        val app = UniTypeScale.appScale(16f)
        assertTrue(app.first() >= 11)
        assertEquals(listOf(13, 16, 20, 25, 31), app)
    }
}
