package dev.uniforge.uniui.tokens

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.asComposeRenderEffect
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.unit.dp
import org.jetbrains.skia.FilterTileMode
import org.jetbrains.skia.ImageFilter

@Composable
actual fun Modifier.platformSurfaceEffect(
    tier: UniSurfaceTier,
    shape: Shape,
    style: UniStyleContract,
): Modifier {
    val physics = style.surfacePhysics
    val surfaceColor = style.colors.surface
    val useTier2Blur = tier == UniSurfaceTier.L3_FLOATING_CHROME &&
        !physics.budgetNoBlur &&
        physics.blurDp > 0f

    val bgColor = when (tier) {
        UniSurfaceTier.L0_CANVAS -> style.colors.surfaceContainer
        UniSurfaceTier.L1_CARD -> surfaceColor
        UniSurfaceTier.L2_HERO -> surfaceColor
        UniSurfaceTier.L3_FLOATING_CHROME -> {
            if (useTier2Blur) {
                surfaceColor.copy(alpha = 0.88f)
            } else if (physics.elevationMode == UniElevationMode.CONTROLLED_GLASS_BLUR || physics.budgetNoBlur) {
                surfaceColor.copy(alpha = 0.96f)
            } else {
                style.colors.scrimFallback
            }
        }
    }

    val blurModifier = if (useTier2Blur) {
        Modifier.graphicsLayer {
            val blurPx = physics.blurDp.dp.toPx()
            if (blurPx > 0f) {
                renderEffect = ImageFilter
                    .makeBlur(blurPx, blurPx, FilterTileMode.CLAMP)
                    .asComposeRenderEffect()
            }
            clip = true
            this.shape = shape
        }
    } else {
        Modifier
    }

    val borderWidth = physics.borderStrokeDp.coerceAtLeast(0f).dp
    return this
        .then(blurModifier)
        .clip(shape)
        .background(bgColor, shape)
        .then(
            if (borderWidth > 0.dp) {
                Modifier.border(borderWidth, style.colors.outline, shape)
            } else {
                Modifier
            }
        )
}
