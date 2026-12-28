package dev.uniforge.uniui.components

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.keyframes
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.sizeIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.composed
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.onClick
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import dev.uniforge.uniui.tokens.LocalUniStyle
import dev.uniforge.uniui.tokens.UniColors
import dev.uniforge.uniui.tokens.UniCompositionMode
import dev.uniforge.uniui.tokens.UniDimensions
import dev.uniforge.uniui.tokens.UniElevation
import dev.uniforge.uniui.tokens.UniMotion
import dev.uniforge.uniui.tokens.UniSurfaceTier
import dev.uniforge.uniui.tokens.UniTheme
import dev.uniforge.uniui.tokens.platformSurfaceEffect
import kotlin.math.roundToInt
import kotlinx.coroutines.launch

sealed interface UniUiState<out T> {
    data object Loading : UniUiState<Nothing>
    data class Content<T>(val data: T) : UniUiState<T>
    data class Empty(val message: String) : UniUiState<Nothing>
    data class Error(val message: String) : UniUiState<Nothing>
    data class Offline(val queuedCount: Int) : UniUiState<Nothing>
}

@Immutable
data class UniSlotSpec(
    val id: String,
    val spanWeight: Float = 1f,
    val priority: Int = 0,
    val content: @Composable () -> Unit,
)

@Composable
fun UniButton(
    label: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
) {
    val style = LocalUniStyle.current
    val minDp = style.surfacePhysics.minTouchTargetDp.coerceAtLeast(48).dp
    Button(
        onClick = onClick,
        enabled = enabled,
        modifier = modifier.sizeIn(minWidth = minDp, minHeight = minDp),
    ) {
        Text(text = label, maxLines = 1, overflow = TextOverflow.Ellipsis)
    }
}

/** Law ACC-001 compliant integer-paise formatting helper. */
fun formatPaise(paise: Long): String {
    val absPaise = kotlin.math.abs(paise)
    val rupees = absPaise / 100L
    val rem = absPaise % 100L
    val sign = if (paise < 0L) "-" else ""
    return "$sign₹$rupees.${rem.toString().padStart(2, '0')}"
}

/** Law ACC-001 compliant integer-paise monetary display with tabular numerals. */
@Composable
fun UniMoneyText(
    paise: Long,
    modifier: Modifier = Modifier,
    style: TextStyle = MaterialTheme.typography.titleMedium,
) {
    val formatted = remember(paise) { formatPaise(paise) }
    Text(
        text = formatted,
        modifier = modifier,
        maxLines = 1,
        overflow = TextOverflow.Ellipsis,
        style = style.copy(fontFeatureSettings = "tnum, lnum"),
    )
}

/** Anti-starvation horizontal row item enforcing Modifier.weight(1f, fill = false). */
@Composable
fun UniRowBudgetItem(
    title: String,
    trailing: @Composable () -> Unit,
    modifier: Modifier = Modifier,
) {
    Row(
        modifier = modifier.fillMaxWidth().padding(vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text(
            text = title,
            modifier = Modifier.weight(1f, fill = false),
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
        trailing()
    }
}

@Composable
fun <T> UniStateView(
    state: UniUiState<T>,
    onRetry: () -> Unit,
    modifier: Modifier = Modifier,
    content: @Composable (T) -> Unit,
) {
    Box(modifier = modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
        when (state) {
            is UniUiState.Loading -> CircularProgressIndicator()
            is UniUiState.Empty -> Text(text = state.message)
            is UniUiState.Error -> Column(horizontalAlignment = Alignment.CenterHorizontally) {
                Text(text = state.message)
                UniButton(label = "Retry", onClick = onRetry)
            }
            is UniUiState.Offline -> Text(text = "Offline (${state.queuedCount} queued)")
            is UniUiState.Content -> content(state.data)
        }
    }
}

/** Declarative slot container reflowing across single_column, bento_grid, and pos_split with zero screen rewrites. */
@Composable
fun UniAdaptiveContainer(
    slots: List<UniSlotSpec>,
    modifier: Modifier = Modifier,
) {
    val style = LocalUniStyle.current
    val ordered = slots.sortedBy { it.priority }
    val shape = RoundedCornerShape(style.surfacePhysics.cardRadiusDp.coerceAtLeast(0).dp)
    when (style.compositionMode) {
        UniCompositionMode.SINGLE_COLUMN, UniCompositionMode.DENSE_TABLE -> {
            Column(modifier = modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                ordered.forEach { slot -> slot.content() }
            }
        }
        UniCompositionMode.POS_SPLIT -> {
            UniPosSplitPane(
                primary = { ordered.firstOrNull()?.content?.invoke() },
                secondary = {
                    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
                        ordered.drop(1).forEach { it.content() }
                    }
                },
                modifier = modifier,
            )
        }
        UniCompositionMode.BENTO_GRID, UniCompositionMode.MASTER_DETAIL -> {
            Row(modifier = modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                ordered.forEach { slot ->
                    Box(
                        modifier = Modifier
                            .weight(slot.spanWeight.coerceAtLeast(0.5f))
                            .platformSurfaceEffect(UniSurfaceTier.L1_CARD, shape, style),
                    ) {
                        CompositionLocalProvider(LocalContentColor provides style.colors.onSurface) {
                            slot.content()
                        }
                    }
                }
            }
        }
    }
}

/** Reusable Bento Grid container enforcing 12dp gutter rhythm and style-reactive surface physics. */
@Composable
fun UniBentoGrid(
    slots: List<UniSlotSpec>,
    modifier: Modifier = Modifier,
) {
    UniAdaptiveContainer(slots = slots, modifier = modifier)
}

/** Reusable 60/40 POS Split Pane for Retail / Pharmacy counter workspaces. */
@Composable
fun UniPosSplitPane(
    primary: @Composable () -> Unit,
    secondary: @Composable () -> Unit,
    modifier: Modifier = Modifier,
    primaryWeight: Float = 0.6f,
) {
    val style = LocalUniStyle.current
    val shape = RoundedCornerShape(style.surfacePhysics.cardRadiusDp.coerceAtLeast(0).dp)
    Row(
        modifier = modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Box(
            modifier = Modifier
                .weight(primaryWeight.coerceIn(0.3f, 0.8f))
                .platformSurfaceEffect(UniSurfaceTier.L1_CARD, shape, style)
                .padding(UniDimensions.SpaceMd),
        ) {
            CompositionLocalProvider(LocalContentColor provides style.colors.onSurface) {
                primary()
            }
        }
        Box(
            modifier = Modifier
                .weight((1f - primaryWeight).coerceIn(0.2f, 0.7f))
                .platformSurfaceEffect(UniSurfaceTier.L2_HERO, shape, style)
                .padding(UniDimensions.SpaceMd),
        ) {
            CompositionLocalProvider(LocalContentColor provides style.colors.onSurface) {
                secondary()
            }
        }
    }
}

// --- Migrated from showcase/ui/components/UniComponents.kt ---

enum class UniActionVariant { Primary, Secondary, Tertiary, Destructive }
enum class UniSemanticTone { Success, Warning, Danger, Info, Neutral }
enum class UniPanelVariant { Standard, Elevated, Contextual, Interactive }
enum class UniMetricState { Ready, Loading, Unavailable, Error }
enum class UniDataRowVariant { Standard, Selectable, Actionable, Compact }

/** Labelled action emits an intent. The host owns permission checks and execution. */
@Composable
fun UniActionButton(
    label: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    variant: UniActionVariant = UniActionVariant.Primary,
    loading: Boolean = false,
    icon: (@Composable () -> Unit)? = null
) {
    val style = LocalUniStyle.current
    val minDp = style.surfacePhysics.minTouchTargetDp.coerceAtLeast(48).dp
    val shape = RoundedCornerShape(style.surfacePhysics.cardRadiusDp.coerceAtLeast(0).dp)
    val borderWidth = style.surfacePhysics.borderStrokeDp.coerceAtLeast(0f).dp
    val colors = when (variant) {
        UniActionVariant.Primary -> ButtonDefaults.buttonColors(
            containerColor = style.colors.primary,
            contentColor = style.colors.onPrimary
        )
        UniActionVariant.Secondary -> ButtonDefaults.buttonColors(
            containerColor = style.colors.surfaceContainer,
            contentColor = style.colors.onSurface
        )
        UniActionVariant.Tertiary -> ButtonDefaults.textButtonColors(
            contentColor = style.colors.primary
        )
        UniActionVariant.Destructive -> ButtonDefaults.buttonColors(
            containerColor = style.colors.error,
            contentColor = UniTheme.semanticColors.onDanger
        )
    }
    val border = if (variant != UniActionVariant.Tertiary && borderWidth > 0.dp) {
        BorderStroke(borderWidth, style.colors.outline)
    } else {
        null
    }
    Button(
        onClick = onClick,
        modifier = modifier.defaultMinSize(minWidth = minDp, minHeight = minDp)
            .semantics { if (loading) stateDescription = "Loading" },
        enabled = enabled && !loading,
        shape = shape,
        colors = colors,
        border = border
    ) {
        if (loading) {
            CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp)
        } else if (icon != null) {
            icon()
        }
        val compactScale = LocalDensity.current.fontScale < 1.4f
        Text(
            label,
            Modifier.padding(start = if (loading || icon != null) UniDimensions.SpaceSm else 0.dp),
            fontWeight = FontWeight.SemiBold,
            textAlign = TextAlign.Center,
            maxLines = if (compactScale) 1 else 3,
            softWrap = !compactScale,
            overflow = TextOverflow.Ellipsis
        )
    }
}

/** Icon-only action requires an accessible name. */
@Composable
fun UniIconActionButton(
    contentDescription: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    loading: Boolean = false,
    icon: @Composable () -> Unit
) {
    val style = LocalUniStyle.current
    val minDp = style.surfacePhysics.minTouchTargetDp.coerceAtLeast(48).dp
    val shape = if (style.surfacePhysics.cardRadiusDp == 0) RoundedCornerShape(0.dp) else CircleShape
    val borderWidth = style.surfacePhysics.borderStrokeDp.coerceAtLeast(0f).dp
    Button(
        onClick = onClick,
        modifier = modifier.sizeIn(minWidth = minDp, minHeight = minDp)
            .semantics { this.contentDescription = contentDescription; if (loading) stateDescription = "Loading" },
        enabled = enabled && !loading,
        shape = shape,
        colors = ButtonDefaults.buttonColors(
            containerColor = style.colors.primary,
            contentColor = style.colors.onPrimary
        ),
        border = if (borderWidth > 0.dp) BorderStroke(borderWidth, style.colors.outline) else null,
        contentPadding = ButtonDefaults.ContentPadding
    ) {
        if (loading) CircularProgressIndicator(Modifier.size(18.dp), strokeWidth = 2.dp) else icon()
    }
}

/** Status text always carries meaning; semantic tones use verified solid pairs. */
@Composable
fun UniStatusBadge(
    label: String,
    tint: Color = UniColors.Primary,
    modifier: Modifier = Modifier,
    tone: UniSemanticTone? = null
) {
    val semantic = UniTheme.semanticColors
    val colors = when (tone) {
        UniSemanticTone.Success -> semantic.success to semantic.onSuccess
        UniSemanticTone.Warning -> semantic.warning to semantic.onWarning
        UniSemanticTone.Danger -> semantic.danger to semantic.onDanger
        UniSemanticTone.Info -> semantic.info to semantic.onInfo
        UniSemanticTone.Neutral -> semantic.neutral to semantic.onNeutral
        null -> {
            val onTint = when (tint) {
                semantic.success -> semantic.onSuccess
                semantic.warning -> semantic.onWarning
                semantic.danger -> semantic.onDanger
                semantic.info -> semantic.onInfo
                semantic.neutral -> semantic.onNeutral
                MaterialTheme.colorScheme.primary -> MaterialTheme.colorScheme.onPrimary
                MaterialTheme.colorScheme.secondary -> MaterialTheme.colorScheme.onSecondary
                else -> Color.White
            }
            tint to onTint
        }
    }
    val compactScale = LocalDensity.current.fontScale < 1.4f
    Surface(
        modifier = modifier.semantics { contentDescription = "Status: $label" },
        color = colors.first,
        contentColor = colors.second,
        shape = CircleShape
    ) {
        Text(
            label,
            Modifier.padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceXs),
            style = MaterialTheme.typography.labelMedium,
            fontWeight = FontWeight.SemiBold,
            maxLines = if (compactScale) 1 else 3,
            softWrap = !compactScale,
            overflow = TextOverflow.Ellipsis
        )
    }
}

@Composable
fun UniSecondaryButton(label: String, onClick: () -> Unit, modifier: Modifier = Modifier) =
    UniActionButton(label, onClick, modifier, variant = UniActionVariant.Secondary)

@Composable
fun UniStatusBadge(
    label: String,
    detail: String,
    tint: Color = UniColors.Success,
    tone: UniSemanticTone? = null
) {
    val dotColor = when (tone) {
        UniSemanticTone.Success -> UniTheme.semanticColors.success
        UniSemanticTone.Warning -> UniTheme.semanticColors.warning
        UniSemanticTone.Danger -> UniTheme.semanticColors.danger
        UniSemanticTone.Info -> UniTheme.semanticColors.info
        UniSemanticTone.Neutral, null -> tint
    }
    Row(
        modifier = Modifier.semantics(mergeDescendants = true) { contentDescription = "$label. $detail" },
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
    ) {
        Surface(Modifier.size(9.dp), color = dotColor, shape = CircleShape) {}
        Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(label, style = MaterialTheme.typography.labelLarge, fontWeight = FontWeight.Medium)
            Text(detail, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

/** Shared structural surface. It never fetches data or executes business actions. */
@Composable
fun UniPanel(
    title: String? = null,
    modifier: Modifier = Modifier,
    supportingText: String? = null,
    supportingTextModifier: Modifier = Modifier,
    variant: UniPanelVariant = UniPanelVariant.Standard,
    actions: (@Composable () -> Unit)? = null,
    onClick: (() -> Unit)? = null,
    content: @Composable () -> Unit
) {
    val style = LocalUniStyle.current
    val semantic = UniTheme.semanticColors
    val isDarkElevated = variant == UniPanelVariant.Elevated && semantic.isDark
    val interactive = variant == UniPanelVariant.Interactive && onClick != null
    val minDp = style.surfacePhysics.minTouchTargetDp.coerceAtLeast(48).dp
    val shape = RoundedCornerShape(style.surfacePhysics.cardRadiusDp.coerceAtLeast(0).dp)
    val tier = when (variant) {
        UniPanelVariant.Contextual -> UniSurfaceTier.L0_CANVAS
        UniPanelVariant.Elevated -> UniSurfaceTier.L2_HERO
        UniPanelVariant.Standard, UniPanelVariant.Interactive -> UniSurfaceTier.L1_CARD
    }
    val surfaceModifier = modifier
        .fillMaxWidth()
        .then(if (interactive) Modifier.defaultMinSize(minHeight = minDp).clickable(role = Role.Button, onClick = onClick!!) else Modifier)
        .platformSurfaceEffect(tier = tier, shape = shape, style = style)
    val innerGlowModifier = if (isDarkElevated) {
        Modifier.drawWithCache {
            val glowRadius = size.maxDimension * 0.78f
            val emberGlow = Brush.radialGradient(
                colors = listOf(
                    style.colors.primary.copy(alpha = 0.08f),
                    semantic.atmosphericPeach.copy(alpha = 0.14f),
                    Color.Transparent
                ),
                center = Offset(size.width, 0f),
                radius = glowRadius.coerceAtLeast(1f)
            )
            val rimBrush = Brush.horizontalGradient(
                colors = listOf(
                    Color.Transparent,
                    style.colors.primary.copy(alpha = 0.18f),
                    Color.Transparent
                )
            )
            val rimStrokePx = 1.dp.toPx()
            onDrawBehind {
                drawRect(brush = emberGlow)
                drawLine(
                    brush = rimBrush,
                    start = Offset(0f, rimStrokePx * 0.5f),
                    end = Offset(size.width, rimStrokePx * 0.5f),
                    strokeWidth = rimStrokePx
                )
            }
        }
    } else Modifier

    Box(modifier = surfaceModifier) {
        CompositionLocalProvider(LocalContentColor provides style.colors.onSurface) {
            Column(
                Modifier.fillMaxWidth().then(innerGlowModifier).padding(UniDimensions.SpaceLg),
                verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)
            ) {
            if (title != null || supportingText != null || actions != null) {
                Row(
                    Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs)) {
                        if (title != null) {
                            Text(
                                title,
                                Modifier.semantics { heading() },
                                style = MaterialTheme.typography.titleSmall,
                                fontWeight = FontWeight.SemiBold,
                                maxLines = 2,
                                softWrap = true,
                                overflow = TextOverflow.Ellipsis
                            )
                        }
                        if (supportingText != null) {
                            Text(
                                supportingText,
                                modifier = supportingTextModifier,
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                    if (actions != null) actions()
                }
            }
            content()
        }
        }
    }
}

enum class UniMetricGlyph { Grid, Alert, Clock, Layers }

/** Compact informational metric; all values and formatting are supplied by the caller. */
@Composable
fun UniMetricCard(
    label: String,
    value: String,
    supporting: String,
    modifier: Modifier = Modifier,
    accent: Color = LocalUniStyle.current.colors.primary,
    semanticLabel: String = "$label KPI",
    unit: String? = null,
    state: UniMetricState = UniMetricState.Ready,
    variant: UniMetricCardVariant = UniMetricCardVariant.Standard,
    glyph: UniMetricGlyph? = null
) {
    val style = LocalUniStyle.current
    val glyphShape = RoundedCornerShape((style.surfacePhysics.cardRadiusDp / 3).coerceAtLeast(0).dp)
    UniPanel(
        title = label,
        modifier = modifier.semantics(mergeDescendants = true) {},
        variant = if (variant == UniMetricCardVariant.Emphasized) UniPanelVariant.Elevated else UniPanelVariant.Standard,
        actions = glyph?.let { metricGlyph ->
            {
                Surface(
                    modifier = Modifier.size(24.dp),
                    shape = glyphShape,
                    color = accent.copy(alpha = 0.13f)
                ) {
                    Box(contentAlignment = Alignment.Center) {
                        Canvas(Modifier.size(13.dp)) {
                            val stroke = Stroke(width = 1.6.dp.toPx(), cap = StrokeCap.Round)
                            when (metricGlyph) {
                                UniMetricGlyph.Grid -> {
                                    val half = size.width * 0.42f
                                    val gap = size.width * 0.58f
                                    drawRoundRect(accent, Offset.Zero, androidx.compose.ui.geometry.Size(half, half), androidx.compose.ui.geometry.CornerRadius(2.dp.toPx()), style = stroke)
                                    drawRoundRect(accent, Offset(gap, 0f), androidx.compose.ui.geometry.Size(half, half), androidx.compose.ui.geometry.CornerRadius(2.dp.toPx()), style = stroke)
                                    drawRoundRect(accent, Offset(0f, gap), androidx.compose.ui.geometry.Size(half, half), androidx.compose.ui.geometry.CornerRadius(2.dp.toPx()), style = stroke)
                                    drawRoundRect(accent, Offset(gap, gap), androidx.compose.ui.geometry.Size(half, half), androidx.compose.ui.geometry.CornerRadius(2.dp.toPx()), style = stroke)
                                }
                                UniMetricGlyph.Alert -> {
                                    drawLine(accent, Offset(size.width / 2f, size.height * 0.15f), Offset(size.width / 2f, size.height * 0.62f), strokeWidth = stroke.width, cap = StrokeCap.Round)
                                    drawCircle(accent, radius = 1.2.dp.toPx(), center = Offset(size.width / 2f, size.height * 0.84f))
                                }
                                UniMetricGlyph.Clock -> {
                                    drawCircle(accent, radius = size.minDimension * 0.45f, style = stroke)
                                    drawLine(accent, Offset(size.width / 2f, size.height * 0.28f), Offset(size.width / 2f, size.height * 0.52f), strokeWidth = stroke.width, cap = StrokeCap.Round)
                                    drawLine(accent, Offset(size.width / 2f, size.height * 0.52f), Offset(size.width * 0.72f, size.height * 0.62f), strokeWidth = stroke.width, cap = StrokeCap.Round)
                                }
                                UniMetricGlyph.Layers -> {
                                    val w = size.width
                                    val h = size.height
                                    drawLine(accent, Offset(w * 0.15f, h * 0.30f), Offset(w * 0.85f, h * 0.30f), strokeWidth = stroke.width, cap = StrokeCap.Round)
                                    drawLine(accent, Offset(w * 0.15f, h * 0.54f), Offset(w * 0.85f, h * 0.54f), strokeWidth = stroke.width, cap = StrokeCap.Round)
                                    drawLine(accent, Offset(w * 0.15f, h * 0.78f), Offset(w * 0.85f, h * 0.78f), strokeWidth = stroke.width, cap = StrokeCap.Round)
                                }
                            }
                        }
                    }
                }
            }
        }
    ) {
        when (state) {
            UniMetricState.Ready -> {
                Row(
                    Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        listOfNotNull(value, unit).joinToString(" "),
                        modifier = Modifier.semantics { contentDescription = semanticLabel },
                        style = (if (variant == UniMetricCardVariant.Compact) MaterialTheme.typography.titleLarge else MaterialTheme.typography.headlineSmall)
                            .copy(fontFeatureSettings = "tnum"),
                        fontWeight = FontWeight.Bold,
                        color = MaterialTheme.colorScheme.onSurface,
                        maxLines = 1,
                        softWrap = false,
                        overflow = TextOverflow.Ellipsis
                    )
                    Box(
                        Modifier
                            .size(width = 48.dp, height = 22.dp)
                            .drawWithCache {
                                val pts = listOf(0.82f, 0.58f, 0.66f, 0.36f, 0.44f, 0.16f)
                                val stepX = size.width / (pts.size - 1)
                                val linePath = Path().apply {
                                    pts.forEachIndexed { idx, yFrac ->
                                        val x = idx * stepX
                                        val y = size.height * yFrac
                                        if (idx == 0) moveTo(x, y) else lineTo(x, y)
                                    }
                                }
                                val fillPath = Path().apply {
                                    addPath(linePath)
                                    lineTo(size.width, size.height)
                                    lineTo(0f, size.height)
                                    close()
                                }
                                val fillBrush = Brush.verticalGradient(
                                    listOf(accent.copy(alpha = 0.22f), Color.Transparent)
                                )
                                val stroke = Stroke(width = 2.dp.toPx(), cap = StrokeCap.Round)
                                val dotRadius = 2.5.dp.toPx()
                                val dotCenter = Offset(size.width, size.height * pts.last())
                                onDrawBehind {
                                    drawPath(path = fillPath, brush = fillBrush)
                                    drawPath(path = linePath, color = accent, style = stroke)
                                    drawCircle(color = accent, radius = dotRadius, center = dotCenter)
                                }
                            }
                    )
                }
                UniStatusBadge(supporting, tint = accent)
            }
            UniMetricState.Loading -> {
                UniSkeleton(height = 24.dp, modifier = Modifier.fillMaxWidth(0.55f))
                UniSkeleton(height = 14.dp, modifier = Modifier.fillMaxWidth(0.38f))
            }
            UniMetricState.Unavailable -> UniStatusBadge("Unavailable", tone = UniSemanticTone.Neutral)
            UniMetricState.Error -> UniStatusBadge("Could not load", tone = UniSemanticTone.Danger)
        }
    }
}

enum class UniMetricCardVariant { Standard, Compact, Emphasized }
enum class UniAttentionSeverity { Critical, High, Medium, Low, Info }

/** Attention row communicates urgency with text as well as color. */
@Composable
fun UniAttentionItem(
    title: String,
    detail: String,
    severity: String,
    tint: Color = UniColors.Warning,
    modifier: Modifier = Modifier,
    severityLevel: UniAttentionSeverity? = null,
    timestamp: String? = null,
    action: (@Composable () -> Unit)? = null
) {
    val tone = when (severityLevel) {
        UniAttentionSeverity.Critical, UniAttentionSeverity.High -> UniSemanticTone.Danger
        UniAttentionSeverity.Medium -> UniSemanticTone.Warning
        UniAttentionSeverity.Low -> UniSemanticTone.Success
        UniAttentionSeverity.Info, null -> UniSemanticTone.Neutral
    }
    val markerColor = when (severityLevel) {
        UniAttentionSeverity.Critical, UniAttentionSeverity.High -> UniTheme.semanticColors.danger
        UniAttentionSeverity.Medium -> UniTheme.semanticColors.warning
        UniAttentionSeverity.Low -> UniTheme.semanticColors.success
        UniAttentionSeverity.Info -> UniTheme.semanticColors.neutral
        null -> tint
    }
    Row(
        modifier = modifier.fillMaxWidth()
            .semantics(mergeDescendants = true) { contentDescription = listOfNotNull(severity, title, detail, timestamp).joinToString(". ") }
            .padding(vertical = UniDimensions.SpaceXs),
        horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Surface(Modifier.size(10.dp), color = markerColor, shape = CircleShape) {}
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text(title, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.SemiBold)
            Text(detail, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            if (timestamp != null) Text(timestamp, style = MaterialTheme.typography.labelSmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Box(Modifier.clearAndSetSemantics {}) {
            UniStatusBadge(severity, tint = markerColor, tone = if (severityLevel != null) tone else null)
        }
        if (action != null) action()
    }
}

/** Reusable responsive record row. It emits selection/open intent only when configured. */
@Composable
fun UniDataRow(
    title: String,
    supportingText: String,
    value: String,
    status: String,
    modifier: Modifier = Modifier,
    statusTint: Color = LocalUniStyle.current.colors.success,
    variant: UniDataRowVariant = UniDataRowVariant.Standard,
    selected: Boolean = false,
    enabled: Boolean = true,
    onClick: (() -> Unit)? = null
) {
    val style = LocalUniStyle.current
    val minDp = style.surfacePhysics.minTouchTargetDp.coerceAtLeast(48).dp
    val shape = RoundedCornerShape(style.surfacePhysics.cardRadiusDp.coerceAtLeast(0).dp)
    val interactive = variant == UniDataRowVariant.Selectable || variant == UniDataRowVariant.Actionable
    val baseModifier = modifier
        .fillMaxWidth()
        .platformSurfaceEffect(tier = UniSurfaceTier.L1_CARD, shape = shape, style = style)
    val rowModifier = if (interactive && onClick != null) {
        baseModifier.heightIn(min = minDp).clickable(enabled = enabled, role = Role.Button, onClick = onClick)
    } else baseModifier
    Row(
        modifier = rowModifier.semantics(mergeDescendants = true) {
            contentDescription = "$title. $supportingText. $value. $status."
            if (variant == UniDataRowVariant.Selectable) this.selected = selected
        }.padding(
            horizontal = UniDimensions.SpaceMd,
            vertical = if (variant == UniDataRowVariant.Compact) UniDimensions.SpaceXs else UniDimensions.SpaceSm
        ),
        horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs)) {
            Text(title, style = MaterialTheme.typography.bodyLarge, fontWeight = FontWeight.SemiBold)
            Text(supportingText, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Column(horizontalAlignment = Alignment.End, verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs)) {
            Text(value, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
            Box(Modifier.clearAndSetSemantics {}) {
                UniStatusBadge(status, tint = statusTint)
            }
        }
    }
}

/**
 * Warm-sand skeleton placeholder replacing blocking spinners for predictable layouts.
 * Honors reducedMotion by rendering a static surface block.
 */
@Composable
fun UniSkeleton(
    modifier: Modifier = Modifier,
    height: Dp = 16.dp,
    reducedMotion: Boolean = false
) {
    val semantic = UniTheme.semanticColors
    val shape = RoundedCornerShape(UniDimensions.RadiusSm)
    if (reducedMotion) {
        Box(
            modifier = modifier
                .height(height)
                .clip(shape)
                .drawWithCache {
                    val baseColor = semantic.skeletonBase
                    onDrawBehind { drawRect(baseColor) }
                }
                .semantics { contentDescription = "Loading placeholder" }
        )
        return
    }
    val transition = rememberInfiniteTransition(label = "uni-skeleton")
    val shiftState = transition.animateFloat(
        initialValue = 0f,
        targetValue = 600f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 1200, easing = LinearEasing),
            repeatMode = RepeatMode.Restart
        ),
        label = "uni-skeleton-shift"
    )
    Box(
        modifier = modifier
            .height(height)
            .clip(shape)
            .drawWithCache {
                val colors = listOf(semantic.skeletonBase, semantic.skeletonHighlight, semantic.skeletonBase)
                onDrawBehind {
                    val shift = shiftState.value
                    drawRect(
                        Brush.linearGradient(
                            colors = colors,
                            start = Offset(shift - 200f, 0f),
                            end = Offset(shift, 0f)
                        )
                    )
                }
            }
            .semantics { contentDescription = "Loading placeholder" }
    )
}

/** Deterministic 4-phase AI Intent Thread states (L0 offline-safe, zero pulsing orbs). */
enum class UniIntentThreadPhase(val label: String) {
    Parsing("Parsing Intent"),
    CheckingEvidence("Checking Evidence"),
    DraftingPlan("Drafting Plan"),
    AwaitingApproval("Awaiting Approval")
}

@Composable
fun UniIntentThreadCard(
    activePhase: UniIntentThreadPhase,
    modifier: Modifier = Modifier,
    evidenceSummary: String = "Workspace verified",
    reducedMotion: Boolean = false
) {
    val semantic = UniTheme.semanticColors
    UniPanel(title = "AI Intent Thread", modifier = modifier) {
        UniIntentThreadPhase.entries.forEach { phase ->
            val isDone = phase.ordinal < activePhase.ordinal
            val isActive = phase == activePhase
            val containerColor = when {
                isDone -> semantic.emeraldSoft
                isActive -> semantic.coralSoft
                else -> MaterialTheme.colorScheme.surfaceVariant
            }
            val labelColor = when {
                isDone -> semantic.onEmeraldSoft
                isActive -> semantic.onCoralSoft
                else -> MaterialTheme.colorScheme.onSurfaceVariant
            }
            Surface(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(UniDimensions.RadiusSm),
                color = containerColor
            ) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceSm),
                    horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = phase.label,
                        modifier = Modifier.weight(1f, fill = false),
                        style = MaterialTheme.typography.bodyMedium,
                        fontWeight = if (isActive) FontWeight.Bold else FontWeight.Medium,
                        color = labelColor,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                    Text(
                        text = when {
                            isDone -> "Done"
                            isActive -> "Active"
                            else -> "Pending"
                        },
                        style = MaterialTheme.typography.labelMedium,
                        color = labelColor
                    )
                }
            }
        }
        if (activePhase != UniIntentThreadPhase.AwaitingApproval) {
            UniSkeleton(height = 8.dp, modifier = Modifier.fillMaxWidth(), reducedMotion = reducedMotion)
        } else {
            Text(
                text = evidenceSummary,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

data class UniSignalTriageEntry(
    val title: String,
    val detail: String,
    val severity: String,
    val tint: Color,
    val aiHandled: Boolean = false
)

/** Compresses raw alerts into Need You vs AI Handled triage queues with a sleek segmented pill switcher. */
@Composable
fun UniSignalTriageCard(
    entries: List<UniSignalTriageEntry>,
    modifier: Modifier = Modifier,
    onEntryClick: ((UniSignalTriageEntry) -> Unit)? = null
) {
    var showAiHandled by remember { mutableStateOf(false) }
    val needYouCount = remember(entries) { entries.count { !it.aiHandled } }
    val aiHandledCount = remember(entries) { entries.count { it.aiHandled } }
    val visibleEntries = remember(entries, showAiHandled) { entries.filter { it.aiHandled == showAiHandled } }

    UniPanel(
        title = "Signal Triage",
        supportingText = "${entries.size} signals · $needYouCount need you",
        supportingTextModifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite },
        modifier = modifier
    ) {
        Surface(
            modifier = Modifier.fillMaxWidth(),
            shape = CircleShape,
            color = MaterialTheme.colorScheme.surfaceVariant,
            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth().padding(4.dp),
                horizontalArrangement = Arrangement.spacedBy(4.dp)
            ) {
                listOf(
                    false to "Need You ($needYouCount)",
                    true to "AI Handled ($aiHandledCount)"
                ).forEach { (isAiTab, tabLabel) ->
                    val active = showAiHandled == isAiTab
                    val bg by animateColorAsState(
                        targetValue = if (active) MaterialTheme.colorScheme.primary else Color.Transparent,
                        animationSpec = spring(stiffness = UniMotion.PillStiffness, dampingRatio = UniMotion.PillDampingRatio),
                        label = "triage-tab-bg"
                    )
                    val fg by animateColorAsState(
                        targetValue = if (active) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurfaceVariant,
                        animationSpec = spring(stiffness = UniMotion.PillStiffness, dampingRatio = UniMotion.PillDampingRatio),
                        label = "triage-tab-fg"
                    )
                    Surface(
                        modifier = Modifier
                            .weight(1f)
                            .heightIn(min = 48.dp)
                            .clip(CircleShape)
                            .semantics { selected = active }
                            .clickable(role = Role.Tab) { showAiHandled = isAiTab },
                        shape = CircleShape,
                        color = bg
                    ) {
                        Box(contentAlignment = Alignment.Center, modifier = Modifier.padding(horizontal = UniDimensions.SpaceSm)) {
                            Text(
                                text = tabLabel,
                                style = MaterialTheme.typography.labelLarge,
                                color = fg,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                        }
                    }
                }
            }
        }
        visibleEntries.forEach { entry ->
            val cardModifier = if (onEntryClick != null) {
                Modifier
                    .fillMaxWidth()
                    .heightIn(min = 48.dp)
                    .clip(RoundedCornerShape(UniDimensions.RadiusMd))
                    .clickable(role = Role.Button) { onEntryClick(entry) }
            } else {
                Modifier.fillMaxWidth()
            }
            Surface(
                modifier = cardModifier,
                shape = RoundedCornerShape(UniDimensions.RadiusMd),
                color = MaterialTheme.colorScheme.background,
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth().padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceSm),
                    horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Surface(
                        modifier = Modifier.size(width = 3.dp, height = 34.dp),
                        shape = CircleShape,
                        color = entry.tint
                    ) {}
                    Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                        Text(entry.title, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.SemiBold)
                        Text(entry.detail, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    UniStatusBadge(entry.severity, tint = entry.tint)
                }
            }
        }
    }
}

/** Tactile press-squeeze feedback (#054) honoring reducedMotion. */
fun Modifier.uniPressSqueeze(
    pressed: Boolean,
    reducedMotion: Boolean = false,
    targetScale: Float = 0.97f
): Modifier = composed {
    val scale by animateFloatAsState(
        targetValue = if (pressed && !reducedMotion) targetScale else 1f,
        animationSpec = spring(
            stiffness = UniMotion.PillStiffness,
            dampingRatio = UniMotion.PillDampingRatio
        ),
        label = "uni-press-squeeze"
    )
    graphicsLayer {
        scaleX = scale
        scaleY = scale
    }
}

/** Keyframed 240ms horizontal error shake (#026); no-op when reducedMotion is true. */
fun Modifier.errorShake(
    trigger: Int,
    reducedMotion: Boolean = false
): Modifier = composed {
    val offsetX = remember { Animatable(0f) }
    LaunchedEffect(trigger, reducedMotion) {
        if (trigger > 0 && !reducedMotion) {
            offsetX.snapTo(0f)
            offsetX.animateTo(
                targetValue = 0f,
                animationSpec = keyframes {
                    durationMillis = 240
                    -10f at 40
                    10f at 80
                    -8f at 120
                    8f at 160
                    -4f at 200
                    0f at 240
                }
            )
        } else {
            offsetX.snapTo(0f)
        }
    }
    graphicsLayer { translationX = offsetX.value }
}

/**
 * Press-and-hold confirmation control (#070) with 48dp min target, haptic feedback,
 * horizontal fill + circular progress arc, TalkBack semantics action, and instant confirm
 * when [reducedMotion] is true.
 */
@Composable
fun UniHoldToConfirmButton(
    label: String,
    onConfirmed: () -> Unit,
    modifier: Modifier = Modifier,
    holdDurationMs: Int = 900,
    enabled: Boolean = true,
    reducedMotion: Boolean = false,
    tone: UniSemanticTone = UniSemanticTone.Neutral
) {
    val semantic = UniTheme.semanticColors
    val accent = when (tone) {
        UniSemanticTone.Success -> semantic.success
        UniSemanticTone.Warning -> semantic.warning
        UniSemanticTone.Danger -> semantic.danger
        UniSemanticTone.Info -> semantic.info
        UniSemanticTone.Neutral -> MaterialTheme.colorScheme.primary
    }
    val containerColor = when (tone) {
        UniSemanticTone.Success -> semantic.emeraldSoft
        UniSemanticTone.Warning -> semantic.amberSoft
        UniSemanticTone.Danger -> semantic.roseSoft
        UniSemanticTone.Info -> semantic.indigoSoft
        UniSemanticTone.Neutral -> MaterialTheme.colorScheme.primaryContainer
    }
    val contentColor = when (tone) {
        UniSemanticTone.Success -> semantic.onEmeraldSoft
        UniSemanticTone.Warning -> semantic.onAmberSoft
        UniSemanticTone.Danger -> semantic.onRoseSoft
        UniSemanticTone.Info -> semantic.onIndigoSoft
        UniSemanticTone.Neutral -> MaterialTheme.colorScheme.onPrimaryContainer
    }

    val haptic = LocalHapticFeedback.current
    val coroutineScope = rememberCoroutineScope()
    val currentOnConfirmed by rememberUpdatedState(onConfirmed)
    val progress = remember { Animatable(0f) }
    var isPressed by remember { mutableStateOf(false) }

    Surface(
        modifier = modifier
            .defaultMinSize(minHeight = 48.dp)
            .uniPressSqueeze(pressed = isPressed, reducedMotion = reducedMotion, targetScale = 0.97f)
            .clip(MaterialTheme.shapes.medium)
            .semantics(mergeDescendants = true) {
                role = Role.Button
                contentDescription = if (reducedMotion) {
                    "$label. Tap to confirm"
                } else {
                    "$label. Press and hold to confirm"
                }
                onClick(label = label) {
                    if (enabled) {
                        haptic.performHapticFeedback(HapticFeedbackType.LongPress)
                        currentOnConfirmed()
                        true
                    } else {
                        false
                    }
                }
            }
            .pointerInput(enabled, reducedMotion, holdDurationMs) {
                detectTapGestures(
                    onPress = {
                        if (!enabled) return@detectTapGestures
                        if (reducedMotion) {
                            isPressed = true
                            val released = tryAwaitRelease()
                            isPressed = false
                            if (released) {
                                haptic.performHapticFeedback(HapticFeedbackType.LongPress)
                                currentOnConfirmed()
                            }
                            return@detectTapGestures
                        }
                        isPressed = true
                        val holdJob = coroutineScope.launch {
                            progress.snapTo(0f)
                            progress.animateTo(
                                targetValue = 1f,
                                animationSpec = tween(durationMillis = holdDurationMs, easing = LinearEasing)
                            )
                            haptic.performHapticFeedback(HapticFeedbackType.LongPress)
                            currentOnConfirmed()
                            progress.snapTo(0f)
                            isPressed = false
                        }
                        tryAwaitRelease()
                        if (holdJob.isActive) {
                            holdJob.cancel()
                            isPressed = false
                            coroutineScope.launch {
                                progress.animateTo(0f, tween(durationMillis = UniMotion.ShortMs))
                            }
                        }
                    }
                )
            },
        shape = MaterialTheme.shapes.medium,
        color = if (enabled) containerColor else MaterialTheme.colorScheme.surfaceVariant,
        border = BorderStroke(
            width = 1.dp,
            color = if (enabled) accent.copy(alpha = 0.45f) else MaterialTheme.colorScheme.outlineVariant
        )
    ) {
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 48.dp),
            contentAlignment = Alignment.CenterStart
        ) {
            if (progress.value > 0f) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth(progress.value.coerceIn(0f, 1f))
                        .matchParentSize()
                        .background(accent.copy(alpha = 0.22f))
                )
            }
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceSm),
                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm, Alignment.CenterHorizontally),
                verticalAlignment = Alignment.CenterVertically
            ) {
                val trackColor = accent.copy(alpha = 0.28f)
                Canvas(Modifier.size(18.dp)) {
                    val stroke = Stroke(width = 2.dp.toPx(), cap = StrokeCap.Round)
                    drawCircle(color = trackColor, style = stroke)
                    if (progress.value > 0f) {
                        drawArc(
                            color = accent,
                            startAngle = -90f,
                            sweepAngle = 360f * progress.value.coerceIn(0f, 1f),
                            useCenter = false,
                            style = stroke
                        )
                    }
                }
                Text(
                    text = label,
                    style = MaterialTheme.typography.labelLarge,
                    fontWeight = FontWeight.SemiBold,
                    color = if (enabled) contentColor else MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
            }
        }
    }
}

sealed interface UniSyncState {
    data object Idle : UniSyncState
    data object Syncing : UniSyncState
    data object Synced : UniSyncState
    data class Failed(val reason: String? = null) : UniSyncState
}

/** Sync progress row (#032) with anti-starvation layout, LinearProgressIndicator, and 48dp Retry. */
@Composable
fun UniSyncProgressRow(
    title: String,
    state: UniSyncState,
    progress: Float,
    onRetry: () -> Unit,
    modifier: Modifier = Modifier,
    detail: String? = null,
    reducedMotion: Boolean = false
) {
    val clampedProgress = progress.coerceIn(0f, 1f)
    val animatedProgress by animateFloatAsState(
        targetValue = clampedProgress,
        animationSpec = if (reducedMotion) tween(0) else tween(UniMotion.StandardMs),
        label = "sync-progress"
    )
    val resolvedProgress = if (reducedMotion) clampedProgress else animatedProgress

    Surface(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(UniDimensions.RadiusMd),
        color = MaterialTheme.colorScheme.background,
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceSm),
            verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                verticalAlignment = Alignment.CenterVertically
            ) {
                val compactScale = LocalDensity.current.fontScale < 1.4f
                Column(
                    modifier = Modifier.weight(1f, fill = false),
                    verticalArrangement = Arrangement.spacedBy(2.dp)
                ) {
                    Text(
                        text = title,
                        style = MaterialTheme.typography.bodyMedium,
                        fontWeight = FontWeight.SemiBold,
                        maxLines = if (compactScale) 1 else 3,
                        softWrap = !compactScale,
                        overflow = TextOverflow.Ellipsis
                    )
                    val sub = when (state) {
                        is UniSyncState.Failed -> state.reason ?: detail ?: "Sync failed"
                        else -> detail
                    }
                    if (sub != null) {
                        Text(
                            text = sub,
                            style = MaterialTheme.typography.bodySmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            maxLines = if (compactScale) 1 else 3,
                            softWrap = !compactScale,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                }
                Box(Modifier.semantics { liveRegion = LiveRegionMode.Polite }) {
                    when (state) {
                        UniSyncState.Idle -> UniStatusBadge("Idle", tone = UniSemanticTone.Neutral)
                        UniSyncState.Syncing -> UniStatusBadge(
                            "${(resolvedProgress * 100).roundToInt()}%",
                            tone = UniSemanticTone.Info
                        )
                        UniSyncState.Synced -> UniStatusBadge("Synced", tone = UniSemanticTone.Success)
                        is UniSyncState.Failed -> UniActionButton(
                            label = "Retry",
                            onClick = onRetry,
                            variant = UniActionVariant.Secondary,
                            modifier = Modifier.testTag("sync-retry-button")
                        )
                    }
                }
            }
            if (state == UniSyncState.Syncing) {
                LinearProgressIndicator(
                    progress = { resolvedProgress },
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(4.dp)
                        .clip(CircleShape),
                    color = UniTheme.semanticColors.info,
                    trackColor = MaterialTheme.colorScheme.surfaceVariant
                )
            }
        }
    }
}

/** Tabular-numeral count-up text (#054) honoring reducedMotion. */
@Composable
fun UniCountUpText(
    targetValue: Int,
    modifier: Modifier = Modifier,
    format: (Int) -> String = { it.toString() },
    durationMs: Int = 550,
    reducedMotion: Boolean = false,
    style: TextStyle = MaterialTheme.typography.headlineSmall,
    color: Color = MaterialTheme.colorScheme.onSurface
) {
    val anim = remember { Animatable(if (reducedMotion) targetValue.toFloat() else 0f) }
    LaunchedEffect(targetValue, reducedMotion, durationMs) {
        if (reducedMotion) {
            anim.snapTo(targetValue.toFloat())
        } else {
            anim.animateTo(
                targetValue = targetValue.toFloat(),
                animationSpec = tween(durationMillis = durationMs)
            )
        }
    }
    Text(
        text = format(anim.value.roundToInt()),
        modifier = modifier,
        style = style.copy(fontFeatureSettings = "tnum"),
        color = color,
        maxLines = 1,
        softWrap = false,
        overflow = TextOverflow.Ellipsis
    )
}

/** Floating Undo Toast banner with 48dp touch target for Undo action. */
@Composable
fun UniUndoToastBanner(
    message: String,
    onUndo: () -> Unit,
    onDismiss: () -> Unit,
    modifier: Modifier = Modifier
) {
    val compactScale = LocalDensity.current.fontScale < 1.4f
    Surface(
        modifier = modifier
            .fillMaxWidth()
            .testTag("undo-toast-banner")
            .semantics { liveRegion = LiveRegionMode.Polite },
        shape = RoundedCornerShape(UniDimensions.RadiusLg),
        color = MaterialTheme.colorScheme.inverseSurface,
        contentColor = MaterialTheme.colorScheme.inverseOnSurface,
        shadowElevation = UniElevation.Overlay
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceXs),
            horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = message,
                modifier = Modifier.weight(1f, fill = false),
                style = MaterialTheme.typography.bodyMedium,
                fontWeight = FontWeight.Medium,
                maxLines = if (compactScale) 1 else 3,
                softWrap = !compactScale,
                overflow = TextOverflow.Ellipsis
            )
            Surface(
                modifier = Modifier
                    .defaultMinSize(minHeight = 48.dp)
                    .clip(RoundedCornerShape(UniDimensions.RadiusMd))
                    .testTag("undo-toast-action")
                    .clickable(role = Role.Button, onClick = onUndo),
                color = MaterialTheme.colorScheme.primaryContainer,
                shape = RoundedCornerShape(UniDimensions.RadiusMd)
            ) {
                Box(
                    modifier = Modifier.padding(horizontal = UniDimensions.SpaceMd),
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        text = "Undo",
                        style = MaterialTheme.typography.labelLarge,
                        fontWeight = FontWeight.Bold,
                        color = MaterialTheme.colorScheme.onPrimaryContainer,
                        maxLines = if (compactScale) 1 else 3,
                        softWrap = !compactScale,
                        overflow = TextOverflow.Ellipsis
                    )
                }
            }
            Surface(
                modifier = Modifier
                    .size(48.dp)
                    .clip(CircleShape)
                    .semantics { contentDescription = "Dismiss notification" }
                    .clickable(role = Role.Button, onClick = onDismiss),
                color = Color.Transparent,
                shape = CircleShape
            ) {
                Box(contentAlignment = Alignment.Center) {
                    val closeTint = LocalContentColor.current
                    Canvas(Modifier.size(14.dp)) {
                        val strokePx = 1.75.dp.toPx()
                        val inset = size.minDimension * 0.18f
                        val end = size.minDimension - inset
                        drawLine(
                            color = closeTint,
                            start = Offset(inset, inset),
                            end = Offset(end, end),
                            strokeWidth = strokePx,
                            cap = StrokeCap.Round
                        )
                        drawLine(
                            color = closeTint,
                            start = Offset(end, inset),
                            end = Offset(inset, end),
                            strokeWidth = strokePx,
                            cap = StrokeCap.Round
                        )
                    }
                }
            }
        }
    }
}


/** Explicit provenance marker; suggested content must not resemble authoritative records. */
@Composable
fun UniSuggestedContentNotice(
    sourceLabel: String = "AI-generated suggestion",
    modifier: Modifier = Modifier
) {
    Row(
        modifier = modifier.semantics {
            contentDescription = "$sourceLabel. Suggestion only; not authoritative business data."
        },
        horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
        verticalAlignment = Alignment.CenterVertically
    ) {
        UniStatusBadge("Suggestion", tone = UniSemanticTone.Info)
        Text(
            "$sourceLabel · not authoritative business data",
            style = MaterialTheme.typography.labelSmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}
