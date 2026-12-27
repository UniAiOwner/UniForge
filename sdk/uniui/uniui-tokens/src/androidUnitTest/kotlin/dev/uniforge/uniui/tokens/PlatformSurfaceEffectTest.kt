package dev.uniforge.uniui.tokens

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.platform.InspectableValue
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.test.assertTextEquals
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.unit.dp
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
class PlatformSurfaceEffectTest {

    @get:Rule
    val composeTestRule = createComposeRule()

    private fun glassStyle(budgetNoBlur: Boolean): UniStyleContract = UniStyleContract(
        stylePackId = "glass-test",
        compositionMode = UniCompositionMode.BENTO_GRID,
        colors = UniColorTokens(
            primary = Color(0xFF1D4ED8),
            onPrimary = Color.White,
            surface = Color(0xFFFFFFFF),
            onSurface = Color(0xFF0F172A),
            surfaceContainer = Color(0xFFF1F5F9),
            outline = Color(0xFFCBD5E1),
            error = Color(0xFFDC2626),
            success = Color(0xFF16A34A),
            warning = Color(0xFFD97706),
            scrimFallback = Color(0xFFE2E8F0),
        ),
        surfacePhysics = UniSurfacePhysics(
            elevationMode = UniElevationMode.CONTROLLED_GLASS_BLUR,
            cardRadiusDp = 16,
            borderWidthDp = 1,
            blurRadiusDp = 16,
            shadowOffsetDp = 4,
            minTouchTargetDp = 48,
            budgetNoBlur = budgetNoBlur,
        ),
        motion = UniMotionTokens(
            springStiffness = 380f,
            springDampingRatio = 0.9f,
        ),
    )

    private fun inspectModifierChain(modifier: Modifier): List<String> {
        val elements = mutableListOf<String>()
        modifier.foldIn(Unit) { _, element ->
            val inspectable = element as? InspectableValue
            val name = inspectable?.nameFallback ?: element::class.simpleName.orEmpty()
            val details = inspectable?.inspectableElements
                ?.joinToString(",") { "${it.name}=${it.value}" }
                .orEmpty()
            elements.add(if (details.isNotEmpty()) "$name($details)" else name)
        }
        return elements
    }

    @Test
    @Config(sdk = [31])
    fun sdk31UsesScrimFallbackWithoutRenderEffectBlur() {
        val style = glassStyle(budgetNoBlur = false)
        var capturedModifier: Modifier = Modifier

        composeTestRule.setContent {
            val effectModifier = Modifier.platformSurfaceEffect(
                tier = UniSurfaceTier.L3_FLOATING_CHROME,
                shape = RoundedCornerShape(16.dp),
                style = style,
            )
            capturedModifier = effectModifier
            Box(
                modifier = Modifier
                    .size(120.dp)
                    .testTag("l3-sdk31")
                    .then(effectModifier)
            )
        }

        composeTestRule.onNodeWithTag("l3-sdk31").assertExists()
        val chain = inspectModifierChain(capturedModifier)
        assertFalse(
            "SDK 31 must not attach block graphicsLayer RenderEffect blur: $chain",
            chain.any { it.startsWith("graphicsLayer(block=") }
        )
        assertTrue(
            "SDK 31 L3 must attach BackgroundElement scrim fallback: $chain",
            chain.any { it.contains("BackgroundElement") }
        )
    }

    @Test
    @Config(sdk = [34])
    fun sdk34AppliesRenderEffectBlurOnL3WhenBudgetAllows() {
        val style = glassStyle(budgetNoBlur = false)
        var capturedModifier: Modifier = Modifier

        composeTestRule.setContent {
            val effectModifier = Modifier.platformSurfaceEffect(
                tier = UniSurfaceTier.L3_FLOATING_CHROME,
                shape = RoundedCornerShape(16.dp),
                style = style,
            )
            capturedModifier = effectModifier
            Box(
                modifier = Modifier
                    .size(120.dp)
                    .testTag("l3-sdk34-blur")
                    .then(effectModifier)
            )
        }

        composeTestRule.onNodeWithTag("l3-sdk34-blur").assertExists()
        val chain = inspectModifierChain(capturedModifier)
        assertTrue(
            "SDK 34 L3 must attach block graphicsLayer RenderEffect blur: $chain",
            chain.any { it.startsWith("graphicsLayer(block=") }
        )
    }

    @Test
    @Config(sdk = [34])
    fun sdk34WithBudgetNoBlurFallsBackToScrim() {
        val style = glassStyle(budgetNoBlur = true)
        var capturedModifier: Modifier = Modifier

        composeTestRule.setContent {
            val effectModifier = Modifier.platformSurfaceEffect(
                tier = UniSurfaceTier.L3_FLOATING_CHROME,
                shape = RoundedCornerShape(16.dp),
                style = style,
            )
            capturedModifier = effectModifier
            Box(
                modifier = Modifier
                    .size(120.dp)
                    .testTag("l3-sdk34-nobudget")
                    .then(effectModifier)
            )
        }

        composeTestRule.onNodeWithTag("l3-sdk34-nobudget").assertExists()
        val chain = inspectModifierChain(capturedModifier)
        assertFalse(
            "budgetNoBlur=true must disable block graphicsLayer RenderEffect blur even on SDK 34: $chain",
            chain.any { it.startsWith("graphicsLayer(block=") }
        )
        assertTrue(
            "budgetNoBlur=true must attach BackgroundElement scrim fallback: $chain",
            chain.any { it.contains("BackgroundElement") }
        )
    }

    @Test
    @Config(sdk = [34])
    fun uniDesignThemeSwitchesColorSchemeShapesAndSemanticColorsDynamically() {
        val editorialStyle = defaultUniStyleContract(darkTheme = false)
        val brutalistStyle = UniStyleContract(
            stylePackId = "neo-brutalism",
            compositionMode = UniCompositionMode.DENSE_TABLE,
            colors = UniColorTokens(
                primary = Color(0xFF0055FF),
                onPrimary = Color.White,
                surface = Color(0xFFFFFBEB),
                onSurface = Color.Black,
                surfaceContainer = Color(0xFFFEF3C7),
                outline = Color.Black,
                error = Color(0xFFB91C1C),
                success = Color(0xFF15803D),
                warning = Color(0xFFB45309),
                scrimFallback = Color(0xFFFDE68A),
            ),
            surfacePhysics = UniSurfacePhysics(
                elevationMode = UniElevationMode.HARD_OFFSET_BORDER,
                cardRadiusDp = 0,
                borderWidthDp = 3,
                blurRadiusDp = 0,
                shadowOffsetDp = 4,
                minTouchTargetDp = 48,
            ),
            motion = UniMotionTokens(
                springStiffness = 500f,
                springDampingRatio = 1.0f,
                reducedMotionMs = 0,
            ),
        )

        var activeStyle by mutableStateOf(editorialStyle)
        var observedPrimary: Color? = null
        var observedOutline: Color? = null
        var observedBorderStrong: Color? = null
        var observedLargeShape: Shape? = null

        composeTestRule.setContent {
            UniDesignTheme(darkTheme = false, style = activeStyle) {
                val style = LocalUniStyle.current
                observedPrimary = MaterialTheme.colorScheme.primary
                observedOutline = MaterialTheme.colorScheme.outline
                observedBorderStrong = UniTheme.semanticColors.borderStrong
                observedLargeShape = MaterialTheme.shapes.large
                Text(
                    text = style.stylePackId,
                    modifier = Modifier.testTag("active-style-id"),
                )
            }
        }

        composeTestRule.onNodeWithTag("active-style-id").assertTextEquals("warm-editorial-light")
        assertEquals(editorialStyle.colors.primary, observedPrimary)
        assertEquals(editorialStyle.colors.outline, observedOutline)
        assertEquals(editorialStyle.colors.outline, observedBorderStrong)
        assertEquals(RoundedCornerShape(20.dp), observedLargeShape)

        composeTestRule.runOnUiThread {
            activeStyle = brutalistStyle
        }
        composeTestRule.waitForIdle()

        composeTestRule.onNodeWithTag("active-style-id").assertTextEquals("neo-brutalism")
        assertEquals(brutalistStyle.colors.primary, observedPrimary)
        assertEquals(Color.Black, observedOutline)
        assertEquals(Color.Black, observedBorderStrong)
        assertEquals(RoundedCornerShape(0.dp), observedLargeShape)
    }
}
