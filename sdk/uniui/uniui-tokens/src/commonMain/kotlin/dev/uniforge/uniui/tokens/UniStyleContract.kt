package dev.uniforge.uniui.tokens

import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shape

enum class UniElevationMode {
    FLAT_TONAL,
    DUAL_SOFT_BEVEL,
    CONTROLLED_GLASS_BLUR,
    HAIRLINE_BORDER,
    HARD_OFFSET_BORDER,
    TONAL_CONTAINER,
}

enum class UniCompositionMode {
    BENTO_GRID,
    POS_SPLIT,
    MASTER_DETAIL,
    SINGLE_COLUMN,
    DENSE_TABLE,
}

enum class UniSurfaceTier {
    L0_CANVAS,
    L1_CARD,
    L2_HERO,
    L3_FLOATING_CHROME,
}

@Immutable
data class UniColorTokens(
    val primary: Color,
    val onPrimary: Color,
    val surface: Color,
    val onSurface: Color,
    val surfaceContainer: Color,
    val outline: Color,
    val error: Color,
    val success: Color,
    val warning: Color,
    val scrimFallback: Color,
    val surfaceSubtle: Color = surfaceContainer,
    val chartSeriesLight: List<Color> = DefaultChartSeriesLight,
    val chartSeriesDark: List<Color> = DefaultChartSeriesDark,
) {
    companion object {
        val DefaultChartSeriesLight: List<Color> = listOf(
            Color(0xFFB86B00),
            Color(0xFF0072B2),
            Color(0xFF007A58),
            Color(0xFF8F6500),
            Color(0xFF005A8D),
            Color(0xFFC24521),
            Color(0xFF9E3B75),
            Color(0xFF172033),
        )
        val DefaultChartSeriesDark: List<Color> = listOf(
            Color(0xFFE69F00),
            Color(0xFF56B4E9),
            Color(0xFF009E73),
            Color(0xFFF0E442),
            Color(0xFF4DA6FF),
            Color(0xFFFF7A45),
            Color(0xFFCC79A7),
            Color(0xFFE6EDF3),
        )
        val DefaultObsidianStepped: List<Color> = listOf(
            Color(0xFF0E1116),
            Color(0xFF141922),
            Color(0xFF1B212C),
            Color(0xFF232A36),
        )
    }
}

@Immutable
data class UniSurfacePhysics(
    val elevationMode: UniElevationMode,
    val cardRadiusDp: Int,
    val borderWidthDp: Int,
    val blurRadiusDp: Int,
    val shadowOffsetDp: Int,
    val minTouchTargetDp: Int,
    val budgetNoBlur: Boolean = false,
) {
    val blurDp: Float
        get() = blurRadiusDp.toFloat()

    val borderStrokeDp: Float
        get() = borderWidthDp.toFloat()
}

@Immutable
data class UniMotionTokens(
    val springStiffness: Float,
    val springDampingRatio: Float,
    val reducedMotionMs: Int = 90,
)

@Immutable
data class UniStyleContract(
    val schemaVersion: String = "2.0",
    val stylePackId: String,
    val compositionMode: UniCompositionMode,
    val colors: UniColorTokens,
    val surfacePhysics: UniSurfacePhysics,
    val motion: UniMotionTokens,
    val tabularNumerals: Boolean = true,
    val territoryId: String = "T1_WARM_EDITORIAL",
    val obsidianStepped: List<Color> = UniColorTokens.DefaultObsidianStepped,
)

val LocalUniStyle = staticCompositionLocalOf<UniStyleContract> {
    error("UniStyleContract not provided. Wrap UI in UniDesignTheme(style = GeneratedUniStyleContract).")
}

/**
 * Platform-isolated surface effect (Android 33+ AGSL/RenderEffect, Skiko on Desktop/Wasm,
 * or solid elevated scrim fallback on Android < 33 / budget_no_blur).
 */
@Composable
expect fun Modifier.platformSurfaceEffect(
    tier: UniSurfaceTier,
    shape: Shape,
    style: UniStyleContract,
): Modifier
