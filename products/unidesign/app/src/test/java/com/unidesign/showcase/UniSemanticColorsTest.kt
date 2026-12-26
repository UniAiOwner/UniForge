package com.unidesign.showcase

import com.unidesign.showcase.ui.theme.DarkUniSemanticColors
import com.unidesign.showcase.ui.theme.LightUniSemanticColors
import com.unidesign.showcase.ui.theme.UniColors
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Test

class UniSemanticColorsTest {
    @Test fun lightSemanticColors_matchCanonicalUniColors() {
        assertEquals(UniColors.Success, LightUniSemanticColors.success)
        assertEquals(UniColors.Warning, LightUniSemanticColors.warning)
        assertEquals(UniColors.Danger, LightUniSemanticColors.danger)
        assertEquals(UniColors.Info, LightUniSemanticColors.info)
        assertEquals(UniColors.SurfaceSubtleLight, LightUniSemanticColors.neutral)
        assertEquals(UniColors.Ink, LightUniSemanticColors.onNeutral)
    }

    @Test fun darkSemanticColors_matchCanonicalUniColors() {
        assertEquals(UniColors.SuccessDark, DarkUniSemanticColors.success)
        assertEquals(UniColors.OnSuccessDark, DarkUniSemanticColors.onSuccess)
        assertEquals(UniColors.WarningDark, DarkUniSemanticColors.warning)
        assertEquals(UniColors.OnWarningDark, DarkUniSemanticColors.onWarning)
        assertEquals(UniColors.ErrorDark, DarkUniSemanticColors.danger)
        assertEquals(UniColors.OnErrorDark, DarkUniSemanticColors.onDanger)
        assertEquals(UniColors.InfoDark, DarkUniSemanticColors.info)
        assertEquals(UniColors.OnInfoDark, DarkUniSemanticColors.onInfo)
        assertEquals(UniColors.SurfaceSubtleDark, DarkUniSemanticColors.neutral)
        assertEquals(UniColors.InkDark, DarkUniSemanticColors.onNeutral)
    }

    @Test fun brandPrimary_remainsDistinctFromStatusRoles() {
        assertNotEquals(UniColors.Primary, LightUniSemanticColors.success)
        assertNotEquals(UniColors.Primary, LightUniSemanticColors.warning)
        assertNotEquals(UniColors.Primary, LightUniSemanticColors.danger)
        assertNotEquals(UniColors.Primary, LightUniSemanticColors.info)
        assertNotEquals(UniColors.PrimaryDark, DarkUniSemanticColors.success)
        assertNotEquals(UniColors.PrimaryDark, DarkUniSemanticColors.warning)
        assertNotEquals(UniColors.PrimaryDark, DarkUniSemanticColors.danger)
        assertNotEquals(UniColors.PrimaryDark, DarkUniSemanticColors.info)
    }

    @Test fun atmosphericAndSoftTones_matchLightAndDarkRegistries() {
        assertEquals(UniColors.AtmosphericPeachLight, LightUniSemanticColors.atmosphericPeach)
        assertEquals(UniColors.AtmosphericLavenderLight, LightUniSemanticColors.atmosphericLavender)
        assertEquals(UniColors.CoralSoftLight, LightUniSemanticColors.coralSoft)
        assertEquals(UniColors.EmeraldSoftLight, LightUniSemanticColors.emeraldSoft)
        assertEquals(UniColors.SkeletonBaseLight, LightUniSemanticColors.skeletonBase)

        assertEquals(UniColors.AtmosphericPeachDark, DarkUniSemanticColors.atmosphericPeach)
        assertEquals(UniColors.AtmosphericLavenderDark, DarkUniSemanticColors.atmosphericLavender)
        assertEquals(UniColors.CoralSoftDark, DarkUniSemanticColors.coralSoft)
        assertEquals(UniColors.EmeraldSoftDark, DarkUniSemanticColors.emeraldSoft)
        assertEquals(UniColors.SkeletonBaseDark, DarkUniSemanticColors.skeletonBase)
    }
}
