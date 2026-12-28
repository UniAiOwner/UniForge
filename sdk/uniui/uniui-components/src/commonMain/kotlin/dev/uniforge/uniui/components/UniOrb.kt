package dev.uniforge.uniui.components

import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import dev.uniforge.uniui.tokens.LocalUniStyle
import dev.uniforge.uniui.tokens.UniSurfaceTier
import dev.uniforge.uniui.tokens.platformSurfaceEffect

enum class UniOrbState {
    Idle,
    Listening,
    Thinking,
    Acting,
}

/**
 * UniUI 2.0 Signature AI Orb (`UniOrb`).
 * Style-reactive across Light/Dark/T1-T4, respects `reducedMotionMs` and `budgetNoBlur`.
 */
@Composable
fun UniOrb(
    state: UniOrbState = UniOrbState.Idle,
    modifier: Modifier = Modifier,
    size: Dp = 64.dp,
    reducedMotion: Boolean = false,
) {
    val style = LocalUniStyle.current
    val disableMotion = reducedMotion || style.motion.reducedMotionMs <= 0
    val pulse = if (disableMotion) {
        1f
    } else {
        val duration = when (state) {
            UniOrbState.Idle -> 2400
            UniOrbState.Listening -> 1100
            UniOrbState.Thinking -> 800
            UniOrbState.Acting -> 600
        }
        val transition = rememberInfiniteTransition(label = "uniOrbPulse")
        val animated by transition.animateFloat(
            initialValue = 0.88f,
            targetValue = 1.06f,
            animationSpec = infiniteRepeatable(
                animation = tween(durationMillis = duration, easing = LinearEasing),
                repeatMode = RepeatMode.Reverse,
            ),
            label = "uniOrbScale",
        )
        animated
    }

    val coreColor = when (state) {
        UniOrbState.Idle -> style.colors.primary
        UniOrbState.Listening -> style.colors.success
        UniOrbState.Thinking -> style.colors.warning
        UniOrbState.Acting -> style.colors.primary
    }

    Box(
        modifier = modifier
            .size(size)
            .platformSurfaceEffect(UniSurfaceTier.L3_FLOATING_CHROME, CircleShape, style)
            .testTag("uni-orb-${state.name.lowercase()}")
            .semantics { contentDescription = "UniCortex Orb ${state.name}" },
        contentAlignment = Alignment.Center,
    ) {
        Canvas(modifier = Modifier.size(size)) {
            val radius = (this.size.minDimension * 0.42f) * pulse
            if (style.surfacePhysics.budgetNoBlur) {
                drawCircle(color = coreColor, radius = radius * 0.85f)
            } else {
                drawCircle(
                    brush = Brush.radialGradient(
                        colors = listOf(
                            coreColor.copy(alpha = 0.95f),
                            coreColor.copy(alpha = 0.45f),
                            Color.Transparent,
                        ),
                        center = Offset(this.size.width / 2f, this.size.height / 2f),
                        radius = radius,
                    ),
                    radius = radius,
                )
            }
        }
    }
}
