package dev.uniforge.uniui.tokens

import android.graphics.RenderEffect as AndroidRenderEffect
import android.graphics.Shader
import android.os.Build
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.graphics.asComposeRenderEffect
import androidx.compose.ui.graphics.drawOutline
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.unit.dp

@Composable
actual fun Modifier.platformSurfaceEffect(
    tier: UniSurfaceTier,
    shape: Shape,
    style: UniStyleContract,
): Modifier {
    val physics = style.surfacePhysics
    val surfaceColor = style.colors.surface
    val useTier1Blur = tier == UniSurfaceTier.L3_FLOATING_CHROME &&
        Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
        !physics.budgetNoBlur &&
        physics.blurDp > 0f

    val bgColor = when (tier) {
        UniSurfaceTier.L0_CANVAS -> style.colors.surfaceContainer
        UniSurfaceTier.L1_CARD, UniSurfaceTier.L2_HERO -> when (physics.elevationMode) {
            UniElevationMode.TONAL_CONTAINER -> style.colors.surfaceContainer
            else -> surfaceColor
        }
        UniSurfaceTier.L3_FLOATING_CHROME -> {
            if (useTier1Blur) {
                surfaceColor.copy(alpha = 0.88f)
            } else {
                style.colors.scrimFallback
            }
        }
    }

    val elevationModifier = when (physics.elevationMode) {
        UniElevationMode.HARD_OFFSET_BORDER -> {
            if (physics.shadowOffsetDp > 0) {
                Modifier.drawWithCache {
                    val offsetPx = physics.shadowOffsetDp.dp.toPx()
                    val outline = shape.createOutline(size, layoutDirection, this)
                    val shadowColor = style.colors.outline
                    onDrawBehind {
                        translate(left = offsetPx, top = offsetPx) {
                            drawOutline(outline = outline, color = shadowColor)
                        }
                    }
                }
            } else {
                Modifier
            }
        }
        UniElevationMode.DUAL_SOFT_BEVEL -> {
            Modifier.shadow(
                elevation = physics.shadowOffsetDp.coerceAtLeast(2).dp,
                shape = shape,
                clip = false,
            )
        }
        UniElevationMode.CONTROLLED_GLASS_BLUR -> {
            if (tier != UniSurfaceTier.L3_FLOATING_CHROME && physics.shadowOffsetDp > 0) {
                Modifier.shadow(
                    elevation = physics.shadowOffsetDp.dp,
                    shape = shape,
                    clip = false,
                )
            } else {
                Modifier
            }
        }
        UniElevationMode.FLAT_TONAL,
        UniElevationMode.HAIRLINE_BORDER,
        UniElevationMode.TONAL_CONTAINER -> Modifier
    }

    val blurModifier = if (useTier1Blur && Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
        Modifier.graphicsLayer {
            val blurPx = physics.blurDp.dp.toPx()
            if (blurPx > 0f) {
                renderEffect = AndroidRenderEffect
                    .createBlurEffect(blurPx, blurPx, Shader.TileMode.CLAMP)
                    .asComposeRenderEffect()
            }
            clip = true
            this.shape = shape
        }
    } else {
        Modifier
    }

    val bevelInnerModifier = if (physics.elevationMode == UniElevationMode.DUAL_SOFT_BEVEL) {
        Modifier.drawWithCache {
            val strokePx = 1.dp.toPx()
            val highlightColor = Color.White.copy(alpha = 0.22f)
            val shadeColor = style.colors.outline.copy(alpha = 0.14f)
            onDrawBehind {
                drawLine(
                    color = highlightColor,
                    start = Offset(0f, strokePx * 0.5f),
                    end = Offset(size.width, strokePx * 0.5f),
                    strokeWidth = strokePx,
                )
                drawLine(
                    color = shadeColor,
                    start = Offset(0f, size.height - strokePx * 0.5f),
                    end = Offset(size.width, size.height - strokePx * 0.5f),
                    strokeWidth = strokePx,
                )
            }
        }
    } else {
        Modifier
    }

    val borderWidth = physics.borderStrokeDp.coerceAtLeast(0f).dp
    return this
        .then(elevationModifier)
        .then(blurModifier)
        .clip(shape)
        .background(bgColor, shape)
        .then(bevelInnerModifier)
        .then(
            if (borderWidth > 0.dp) {
                Modifier.border(borderWidth, style.colors.outline, shape)
            } else {
                Modifier
            }
        )
}
