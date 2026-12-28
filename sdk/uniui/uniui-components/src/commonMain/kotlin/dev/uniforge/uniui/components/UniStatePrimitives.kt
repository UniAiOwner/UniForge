package dev.uniforge.uniui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawBehind
import dev.uniforge.uniui.tokens.LocalUniStyle
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import dev.uniforge.uniui.tokens.UniDimensions
import dev.uniforge.uniui.tokens.UniTheme

/**
 * Canonical system state archetypes for Part 11 (Empty, Offline, Error).
 */
enum class UniStateKind {
    Empty,
    Offline,
    Error,
    Success
}

enum class UniFeatureIllustrationKind {
    BrandPrism,
    AiAnalytics,
    CloudSync
}

/**
 * Custom crisp geometric Canvas illustration matching UniDesign tokens in Light & Dark mode.
 */
@Composable
fun UniStateIllustration(
    kind: UniStateKind,
    modifier: Modifier = Modifier
) {
    val semantic = UniTheme.semanticColors
    val bgContainer: Color
    val strokeColor: Color
    when (kind) {
        UniStateKind.Empty -> {
            bgContainer = semantic.indigoSoft
            strokeColor = semantic.indigo
        }
        UniStateKind.Offline -> {
            bgContainer = semantic.amberSoft
            strokeColor = semantic.warning
        }
        UniStateKind.Error -> {
            bgContainer = semantic.roseSoft
            strokeColor = semantic.rose
        }
        UniStateKind.Success -> {
            bgContainer = semantic.emeraldSoft
            strokeColor = semantic.success
        }
    }

    Canvas(modifier = modifier.size(64.dp)) {
        val strokePx = 2.25.dp.toPx()
        val center = Offset(size.width / 2f, size.height / 2f)
        drawCircle(
            color = bgContainer,
            radius = size.minDimension * 0.46f,
            center = center
        )
        when (kind) {
            UniStateKind.Empty -> {
                val boxLeft = size.width * 0.28f
                val boxTop = size.height * 0.32f
                val boxW = size.width * 0.44f
                val boxH = size.height * 0.36f
                drawRoundRect(
                    color = strokeColor,
                    topLeft = Offset(boxLeft, boxTop),
                    size = Size(boxW, boxH),
                    cornerRadius = CornerRadius(6.dp.toPx(), 6.dp.toPx()),
                    style = Stroke(width = strokePx, cap = StrokeCap.Round, join = StrokeJoin.Round)
                )
                val trayPath = Path().apply {
                    moveTo(boxLeft, size.height * 0.52f)
                    lineTo(size.width * 0.40f, size.height * 0.52f)
                    lineTo(size.width * 0.45f, size.height * 0.58f)
                    lineTo(size.width * 0.55f, size.height * 0.58f)
                    lineTo(size.width * 0.60f, size.height * 0.52f)
                    lineTo(boxLeft + boxW, size.height * 0.52f)
                }
                drawPath(
                    path = trayPath,
                    color = strokeColor,
                    style = Stroke(width = strokePx, cap = StrokeCap.Round, join = StrokeJoin.Round)
                )
            }
            UniStateKind.Offline -> {
                val yMid = size.height * 0.54f
                drawArc(
                    color = strokeColor,
                    startAngle = 210f,
                    sweepAngle = 120f,
                    useCenter = false,
                    topLeft = Offset(size.width * 0.26f, size.height * 0.32f),
                    size = Size(size.width * 0.48f, size.height * 0.40f),
                    style = Stroke(width = strokePx, cap = StrokeCap.Round)
                )
                drawArc(
                    color = strokeColor,
                    startAngle = 215f,
                    sweepAngle = 110f,
                    useCenter = false,
                    topLeft = Offset(size.width * 0.36f, size.height * 0.43f),
                    size = Size(size.width * 0.28f, size.height * 0.24f),
                    style = Stroke(width = strokePx, cap = StrokeCap.Round)
                )
                drawCircle(
                    color = strokeColor,
                    radius = 2.5.dp.toPx(),
                    center = Offset(center.x, yMid + 8.dp.toPx())
                )
                drawLine(
                    color = strokeColor,
                    start = Offset(size.width * 0.28f, size.height * 0.72f),
                    end = Offset(size.width * 0.72f, size.height * 0.28f),
                    strokeWidth = strokePx,
                    cap = StrokeCap.Round
                )
            }
            UniStateKind.Error -> {
                val tri = Path().apply {
                    moveTo(center.x, size.height * 0.26f)
                    lineTo(size.width * 0.74f, size.height * 0.68f)
                    lineTo(size.width * 0.26f, size.height * 0.68f)
                    close()
                }
                drawPath(
                    path = tri,
                    color = strokeColor,
                    style = Stroke(width = strokePx, cap = StrokeCap.Round, join = StrokeJoin.Round)
                )
                drawLine(
                    color = strokeColor,
                    start = Offset(center.x, size.height * 0.41f),
                    end = Offset(center.x, size.height * 0.54f),
                    strokeWidth = strokePx,
                    cap = StrokeCap.Round
                )
                drawCircle(
                    color = strokeColor,
                    radius = 1.6.dp.toPx(),
                    center = Offset(center.x, size.height * 0.61f)
                )
            }
            UniStateKind.Success -> {
                drawCircle(
                    color = strokeColor,
                    radius = size.minDimension * 0.24f,
                    center = center,
                    style = Stroke(width = strokePx)
                )
                val check = Path().apply {
                    moveTo(size.width * 0.37f, size.height * 0.51f)
                    lineTo(size.width * 0.47f, size.height * 0.61f)
                    lineTo(size.width * 0.65f, size.height * 0.40f)
                }
                drawPath(
                    path = check,
                    color = strokeColor,
                    style = Stroke(width = strokePx, cap = StrokeCap.Round, join = StrokeJoin.Round)
                )
            }
        }
    }
}

/**
 * Part 4.2 Feature & Brand geometric vector illustrations.
 */
@Composable
fun UniFeatureIllustration(
    kind: UniFeatureIllustrationKind,
    modifier: Modifier = Modifier
) {
    val semantic = UniTheme.semanticColors
    val primary = MaterialTheme.colorScheme.primary
    Canvas(
        modifier = modifier
            .size(88.dp)
            .testTag("uni-feature-illustration-${kind.name.lowercase()}")
    ) {
        val strokePx = 2.25.dp.toPx()
        val cx = size.width / 2f
        val cy = size.height / 2f
        drawCircle(color = semantic.coralSoft.copy(alpha = 0.7f), radius = size.minDimension * 0.44f, center = Offset(cx, cy))
        when (kind) {
            UniFeatureIllustrationKind.BrandPrism -> {
                val prism = Path().apply {
                    moveTo(cx, size.height * 0.20f)
                    lineTo(size.width * 0.78f, size.height * 0.72f)
                    lineTo(size.width * 0.22f, size.height * 0.72f)
                    close()
                }
                drawPath(prism, color = primary, style = Stroke(width = strokePx, join = StrokeJoin.Round))
                drawCircle(color = semantic.indigo, radius = 6.dp.toPx(), center = Offset(cx, size.height * 0.53f))
            }
            UniFeatureIllustrationKind.AiAnalytics -> {
                val bars = listOf(0.32f, 0.52f, 0.68f)
                bars.forEachIndexed { idx, hRatio ->
                    val x = size.width * (0.28f + idx * 0.18f)
                    val top = size.height * (0.76f - hRatio * 0.48f)
                    drawRoundRect(
                        color = if (idx == 2) primary else semantic.indigo,
                        topLeft = Offset(x, top),
                        size = Size(size.width * 0.10f, size.height * 0.76f - top),
                        cornerRadius = CornerRadius(4.dp.toPx(), 4.dp.toPx())
                    )
                }
            }
            UniFeatureIllustrationKind.CloudSync -> {
                drawArc(
                    color = semantic.indigo,
                    startAngle = 30f,
                    sweepAngle = 140f,
                    useCenter = false,
                    topLeft = Offset(size.width * 0.24f, size.height * 0.24f),
                    size = Size(size.width * 0.52f, size.height * 0.52f),
                    style = Stroke(width = strokePx, cap = StrokeCap.Round)
                )
                drawArc(
                    color = primary,
                    startAngle = 210f,
                    sweepAngle = 140f,
                    useCenter = false,
                    topLeft = Offset(size.width * 0.24f, size.height * 0.24f),
                    size = Size(size.width * 0.52f, size.height * 0.52f),
                    style = Stroke(width = strokePx, cap = StrokeCap.Round)
                )
            }
        }
    }
}

/**
 * Part 3.6 Dashed-border container for drop zones, drafts, and empty placeholders.
 */
@Composable
fun UniDashedBorderCard(
    modifier: Modifier = Modifier,
    content: @Composable () -> Unit
) {
    val style = LocalUniStyle.current
    val semantic = UniTheme.semanticColors
    val radiusDp = style.surfacePhysics.cardRadiusDp.coerceAtLeast(0).dp
    val dashColor = style.colors.outline
    Surface(
        modifier = modifier
            .fillMaxWidth()
            .testTag("uni-dashed-border-card")
            .drawBehind {
                val stroke = Stroke(
                    width = 1.5.dp.toPx(),
                    pathEffect = PathEffect.dashPathEffect(floatArrayOf(12f, 10f), 0f)
                )
                val radius = radiusDp.toPx()
                drawRoundRect(
                    color = dashColor,
                    cornerRadius = CornerRadius(radius, radius),
                    style = stroke
                )
            },
        shape = RoundedCornerShape(radiusDp),
        color = Color.Transparent
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(UniDimensions.SpaceMd)
        ) {
            content()
        }
    }
}

/**
 * Complete Part 11 system state card (Empty, Offline, Error) with 48dp recovery action.
 */
@Composable
fun UniStateCard(
    kind: UniStateKind,
    title: String,
    description: String,
    modifier: Modifier = Modifier,
    primaryActionLabel: String? = null,
    onPrimaryAction: (() -> Unit)? = null,
    secondaryActionLabel: String? = null,
    onSecondaryAction: (() -> Unit)? = null
) {
    val style = LocalUniStyle.current
    val semantic = UniTheme.semanticColors
    val compactScale = LocalDensity.current.fontScale < 1.4f
    val borderColor = when (kind) {
        UniStateKind.Empty -> style.colors.outline
        UniStateKind.Offline -> style.colors.warning.copy(alpha = 0.55f)
        UniStateKind.Error -> style.colors.error.copy(alpha = 0.55f)
        UniStateKind.Success -> style.colors.success.copy(alpha = 0.55f)
    }

    Surface(
        modifier = modifier
            .fillMaxWidth()
            .testTag("uni-state-card-${kind.name.lowercase()}")
            .semantics {
                if (kind != UniStateKind.Empty) {
                    liveRegion = LiveRegionMode.Polite
                }
            },
        shape = RoundedCornerShape(style.surfacePhysics.cardRadiusDp.coerceAtLeast(0).dp),
        color = style.colors.surface,
        contentColor = style.colors.onSurface,
        border = BorderStroke(1.dp, borderColor)
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(UniDimensions.SpaceLg),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
        ) {
            UniStateIllustration(kind = kind)
            Spacer(Modifier.height(UniDimensions.SpaceXs))
            Text(
                text = title,
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.SemiBold,
                color = MaterialTheme.colorScheme.onSurface,
                textAlign = TextAlign.Center,
                maxLines = if (compactScale) 2 else 4,
                overflow = TextOverflow.Ellipsis
            )
            Text(
                text = description,
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                textAlign = TextAlign.Center,
                maxLines = if (compactScale) 3 else 6,
                overflow = TextOverflow.Ellipsis
            )
            if (primaryActionLabel != null && onPrimaryAction != null) {
                Spacer(Modifier.height(UniDimensions.SpaceXs))
                Row(
                    horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    UniActionButton(
                        label = primaryActionLabel,
                        onClick = onPrimaryAction,
                        variant = if (kind == UniStateKind.Error) UniActionVariant.Primary else UniActionVariant.Secondary
                    )
                    if (secondaryActionLabel != null && onSecondaryAction != null) {
                        UniActionButton(
                            label = secondaryActionLabel,
                            onClick = onSecondaryAction,
                            variant = UniActionVariant.Tertiary
                        )
                    }
                }
            }
        }
    }
}
