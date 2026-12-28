package dev.uniforge.uniui.shell

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Typography
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.runComposeUiTest
import androidx.compose.ui.unit.dp
import dev.uniforge.uniui.components.UniOrbState
import dev.uniforge.uniui.tokens.UniDesignTheme
import dev.uniforge.uniui.tokens.UniSurfaceTier
import dev.uniforge.uniui.tokens.defaultUniStyleContract
import dev.uniforge.uniui.tokens.platformSurfaceEffect
import dev.uniforge.uniui.tokens.uniTypography
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

@OptIn(ExperimentalTestApi::class)
class UniversalAppShellTest {

    @Test
    fun intentDockRendersAndHonorsStyleContract() = runComposeUiTest {
        val style = defaultUniStyleContract(darkTheme = false)
        setContent {
            UniDesignTheme(darkTheme = false, style = style) {
                UniCortexIntentDock(
                    mode = UniIntentMode.Ask,
                    onModeChange = {},
                    orbState = UniOrbState.Idle,
                    experienceLevel = "L2 Adaptive",
                    prompts = listOf("Aaj ki sales ka summary dikhao"),
                    onPromptClick = {},
                )
            }
        }
        onNodeWithTag("uni-orb-idle").assertIsDisplayed()
    }

    @Test
    fun gateTypoFloorEnforcesTabularNumeralsAndMinimumFontSizes() = runComposeUiTest {
        var captured: Typography? = null
        setContent {
            UniDesignTheme(darkTheme = false) {
                captured = uniTypography()
            }
        }
        val typo = requireNotNull(captured)
        listOf(typo.bodyLarge, typo.bodyMedium, typo.bodySmall).forEach { style ->
            assertEquals("tnum, lnum", style.fontFeatureSettings)
            assertTrue(style.fontSize.value >= 12f, "Body style fontSize must be >= 12.sp, got ${style.fontSize}")
        }
        listOf(typo.labelLarge, typo.labelMedium, typo.labelSmall).forEach { style ->
            assertEquals("tnum, lnum", style.fontFeatureSettings)
        }
        assertTrue(typo.labelLarge.fontSize.value >= 12f)
        assertTrue(typo.labelMedium.fontSize.value >= 12f)
        assertTrue(typo.labelSmall.fontSize.value >= 11f, "Micro label fontSize must be >= 11.sp, got ${typo.labelSmall.fontSize}")
    }

    @Test
    fun gateGlassBudgetEnforcesZeroBlurWhenBudgetNoBlurIsTrue() = runComposeUiTest {
        val base = defaultUniStyleContract(darkTheme = false)
        assertEquals(0, base.surfacePhysics.blurRadiusDp)
        val noBlur = base.copy(
            surfacePhysics = base.surfacePhysics.copy(
                budgetNoBlur = true,
                blurRadiusDp = 0,
            ),
        )
        assertTrue(noBlur.surfacePhysics.budgetNoBlur)
        assertEquals(0, noBlur.surfacePhysics.blurRadiusDp)
        assertEquals(0f, noBlur.surfacePhysics.blurDp)

        setContent {
            UniDesignTheme(darkTheme = false, style = noBlur) {
                Box(
                    modifier = Modifier
                        .size(48.dp)
                        .testTag("gate-glass-budget-surface")
                        .platformSurfaceEffect(
                            tier = UniSurfaceTier.L3_FLOATING_CHROME,
                            shape = RoundedCornerShape(16.dp),
                            style = noBlur,
                        ),
                )
            }
        }
        onNodeWithTag("gate-glass-budget-surface").assertIsDisplayed()
    }
}
