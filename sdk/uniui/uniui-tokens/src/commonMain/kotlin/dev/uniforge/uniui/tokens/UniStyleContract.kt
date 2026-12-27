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
)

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
    val schemaVersion: String = "1.0",
    val stylePackId: String,
    val compositionMode: UniCompositionMode,
    val colors: UniColorTokens,
    val surfacePhysics: UniSurfacePhysics,
    val motion: UniMotionTokens,
    val tabularNumerals: Boolean = true,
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
