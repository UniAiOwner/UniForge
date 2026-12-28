package dev.uniforge.uniui.components

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkVertically
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import dev.uniforge.uniui.tokens.LocalUniStyle
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import dev.uniforge.uniui.tokens.UniDimensions
import dev.uniforge.uniui.tokens.UniElevation
import dev.uniforge.uniui.tokens.UniMotion
import dev.uniforge.uniui.tokens.UniTheme

enum class UniAiMessageRole {
    User,
    Assistant
}

@Immutable
data class UniAiKeyValueMetric(
    val label: String,
    val value: String,
    val tone: UniSemanticTone? = null
)

@Immutable
data class UniAiStockRunway(
    val skuLabel: String,
    val daysCover: Int,
    val tone: UniSemanticTone
)

@Immutable
data class UniAiEvidenceItem(
    val id: String,
    val title: String,
    val source: String,
    val excerpt: String,
    val confidenceLabel: String,
    val timestamp: String
)

@Immutable
data class UniAiToolTraceStep(
    val id: String,
    val toolName: String,
    val statusLabel: String,
    val durationMs: Int,
    val detail: String,
    val tone: UniSemanticTone = UniSemanticTone.Success
)

@Immutable
data class UniAiProposalItem(
    val id: String,
    val title: String,
    val summary: String,
    val impactLabel: String,
    val gateLevel: String = "L2",
    val confirmed: Boolean = false
)

@Immutable
data class UniAiChatMessage(
    val id: String,
    val role: UniAiMessageRole,
    val text: String,
    val timestamp: String,
    val keyValues: List<UniAiKeyValueMetric> = emptyList(),
    val stockRunways: List<UniAiStockRunway> = emptyList(),
    val evidence: List<UniAiEvidenceItem> = emptyList(),
    val toolTrace: List<UniAiToolTraceStep> = emptyList(),
    val proposal: UniAiProposalItem? = null,
    val isHelpful: Boolean = false
)

@Immutable
data class UniAiStarterPrompt(
    val id: String,
    val title: String,
    val subtitle: String,
    val tag: String
)

/**
 * Deterministic `**bold**` marker parser producing an [AnnotatedString] without regex hacks.
 */
fun parseBoldAnnotatedProse(text: String): AnnotatedString = buildAnnotatedString {
    var cursor = 0
    while (cursor < text.length) {
        val start = text.indexOf("**", cursor)
        if (start == -1) {
            append(text.substring(cursor))
            break
        }
        if (start > cursor) {
            append(text.substring(cursor, start))
        }
        val end = text.indexOf("**", start + 2)
        if (end == -1) {
            append(text.substring(start))
            break
        }
        pushStyle(SpanStyle(fontWeight = FontWeight.Bold))
        append(text.substring(start + 2, end))
        pop()
        cursor = end + 2
    }
}

/**
 * Header strip for the AI workspace displaying local readiness or L0 pause state and a 48dp+ L0 toggle.
 */
@Composable
fun UniAiHeaderStrip(
    isPaused: Boolean,
    onTogglePause: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
    modelLabel: String = "On-device · UniCortex",
    reducedMotion: Boolean = false
) {
    val style = LocalUniStyle.current
    val semantic = UniTheme.semanticColors
    val compactScale = LocalDensity.current.fontScale < 1.4f
    val statusLabel = if (isPaused) "Paused (L0)" else "Local Ready"
    val statusTone = if (isPaused) UniSemanticTone.Warning else UniSemanticTone.Success

    Surface(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(style.surfacePhysics.cardRadiusDp.coerceAtLeast(0).dp),
        color = style.colors.surface,
        contentColor = style.colors.onSurface,
        border = BorderStroke(1.dp, style.colors.outline)
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceSm),
            horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
            verticalAlignment = Alignment.CenterVertically
        ) {
            Box(
                modifier = Modifier
                    .size(36.dp)
                    .clip(RoundedCornerShape(UniDimensions.RadiusSm))
                    .background(
                        if (isPaused) semantic.amberSoft else semantic.emeraldSoft
                    ),
                contentAlignment = Alignment.Center
            ) {
                UniAiSparkleIcon(
                    tint = if (isPaused) semantic.onAmberSoft else semantic.onEmeraldSoft,
                    modifier = Modifier.size(18.dp)
                )
            }
            Column(
                modifier = Modifier.weight(1f, fill = false),
                verticalArrangement = Arrangement.spacedBy(2.dp)
            ) {
                Text(
                    text = modelLabel,
                    style = MaterialTheme.typography.titleSmall,
                    color = MaterialTheme.colorScheme.onSurface,
                    maxLines = if (compactScale) 1 else 2,
                    overflow = TextOverflow.Ellipsis
                )
                UniStatusBadge(
                    label = statusLabel,
                    tone = statusTone,
                    modifier = Modifier.testTag("uni-ai-status-badge")
                )
            }
            Spacer(modifier = Modifier.weight(1f))
            Surface(
                modifier = Modifier
                    .defaultMinSize(minWidth = 48.dp, minHeight = 48.dp)
                    .clip(RoundedCornerShape(UniDimensions.RadiusMd))
                    .testTag("uni-ai-pause-toggle")
                    .semantics(mergeDescendants = true) {
                        role = Role.Switch
                        contentDescription = "Pause AI (L0)"
                        stateDescription = if (isPaused) "Paused at L0" else "Active"
                    }
                    .clickable(role = Role.Switch) { onTogglePause(!isPaused) },
                shape = RoundedCornerShape(UniDimensions.RadiusMd),
                color = if (isPaused) semantic.amberSoft else MaterialTheme.colorScheme.surfaceVariant,
                border = BorderStroke(
                    1.dp,
                    if (isPaused) semantic.warning.copy(alpha = 0.5f) else MaterialTheme.colorScheme.outlineVariant
                )
            ) {
                Row(
                    modifier = Modifier.padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceSm),
                    horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Box(
                        modifier = Modifier
                            .size(8.dp)
                            .clip(CircleShape)
                            .background(if (isPaused) semantic.warning else semantic.success)
                    )
                    Text(
                        text = "Pause AI (L0)",
                        style = MaterialTheme.typography.labelMedium,
                        color = if (isPaused) semantic.onAmberSoft else MaterialTheme.colorScheme.onSurface,
                        maxLines = if (compactScale) 1 else 2,
                        overflow = TextOverflow.Ellipsis
                    )
                }
            }
        }
    }
}

/**
 * Welcome empty state presenting 3 starter prompts with 48dp+ touch targets.
 */
@Composable
fun UniAiWelcomeEmptyState(
    prompts: List<UniAiStarterPrompt>,
    onPromptClick: (UniAiStarterPrompt) -> Unit,
    modifier: Modifier = Modifier,
    title: String = "Ask UniCortex",
    subtitle: String = "Local-first intelligence. Every host action stays gated at L2."
) {
    val semantic = UniTheme.semanticColors
    val compactScale = LocalDensity.current.fontScale < 1.4f

    Surface(
        modifier = modifier
            .fillMaxWidth()
            .testTag("uni-ai-welcome-empty-state"),
        shape = RoundedCornerShape(UniDimensions.RadiusLg),
        color = semantic.surfaceRaised,
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(UniDimensions.SpaceLg),
            verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Box(
                    modifier = Modifier
                        .size(40.dp)
                        .clip(RoundedCornerShape(UniDimensions.RadiusMd))
                        .background(semantic.atmosphericPeach),
                    contentAlignment = Alignment.Center
                ) {
                    UniAiSparkleIcon(
                        tint = MaterialTheme.colorScheme.primary,
                        modifier = Modifier.size(20.dp)
                    )
                }
                Column(
                    modifier = Modifier.weight(1f, fill = false),
                    verticalArrangement = Arrangement.spacedBy(2.dp)
                ) {
                    Text(
                        text = title,
                        style = MaterialTheme.typography.titleMedium,
                        color = MaterialTheme.colorScheme.onSurface,
                        maxLines = if (compactScale) 1 else 2,
                        overflow = TextOverflow.Ellipsis
                    )
                    Text(
                        text = subtitle,
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = if (compactScale) 2 else 4,
                        overflow = TextOverflow.Ellipsis
                    )
                }
            }
            Column(verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)) {
                prompts.take(3).forEach { prompt ->
                    Surface(
                        modifier = Modifier
                            .fillMaxWidth()
                            .defaultMinSize(minHeight = 48.dp)
                            .clip(RoundedCornerShape(UniDimensions.RadiusMd))
                            .testTag("uni-ai-starter-prompt-${prompt.id}")
                            .clickable(role = Role.Button) { onPromptClick(prompt) },
                        shape = RoundedCornerShape(UniDimensions.RadiusMd),
                        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.65f),
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
                    ) {
                        Row(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceSm),
                            horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Column(
                                modifier = Modifier.weight(1f, fill = false),
                                verticalArrangement = Arrangement.spacedBy(2.dp)
                            ) {
                                Text(
                                    text = prompt.title,
                                    style = MaterialTheme.typography.labelLarge,
                                    color = MaterialTheme.colorScheme.onSurface,
                                    maxLines = if (compactScale) 1 else 2,
                                    overflow = TextOverflow.Ellipsis
                                )
                                Text(
                                    text = prompt.subtitle,
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    maxLines = if (compactScale) 1 else 3,
                                    overflow = TextOverflow.Ellipsis
                                )
                            }
                            Spacer(modifier = Modifier.weight(1f))
                            UniStatusBadge(label = prompt.tag, tone = UniSemanticTone.Neutral)
                        }
                    }
                }
            }
        }
    }
}

/**
 * Collapsible tool trace accordion displaying deterministic tool execution steps and tabular durations.
 */
@Composable
fun UniAiToolTraceAccordion(
    steps: List<UniAiToolTraceStep>,
    modifier: Modifier = Modifier,
    initiallyExpanded: Boolean = false,
    reducedMotion: Boolean = false
) {
    if (steps.isEmpty()) return
    val semantic = UniTheme.semanticColors
    var expanded by rememberSaveable(steps.size) { mutableStateOf(initiallyExpanded) }
    val totalMs = steps.sumOf { it.durationMs }

    Surface(
        modifier = modifier.fillMaxWidth(),
        shape = RoundedCornerShape(UniDimensions.RadiusMd),
        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.55f),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
    ) {
        Column(modifier = Modifier.fillMaxWidth()) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .defaultMinSize(minHeight = 48.dp)
                    .clip(RoundedCornerShape(UniDimensions.RadiusMd))
                    .testTag("uni-ai-tool-trace-toggle")
                    .semantics {
                        role = Role.Button
                        stateDescription = if (expanded) "Expanded" else "Collapsed"
                    }
                    .clickable(role = Role.Button) { expanded = !expanded }
                    .padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceSm),
                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = "Tool trace · ${steps.size} steps",
                    modifier = Modifier.weight(1f, fill = false),
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onSurface,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
                Spacer(modifier = Modifier.weight(1f))
                Text(
                    text = "$totalMs ms",
                    style = MaterialTheme.typography.labelSmall.copy(fontFeatureSettings = "tnum"),
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                UniAiChevronIcon(
                    expanded = expanded,
                    tint = MaterialTheme.colorScheme.onSurfaceVariant,
                    modifier = Modifier.size(16.dp)
                )
            }
            AnimatedVisibility(
                visible = expanded,
                enter = if (reducedMotion) fadeIn(tween(0)) else fadeIn(tween(UniMotion.StandardMs)) + expandVertically(),
                exit = if (reducedMotion) fadeOut(tween(0)) else fadeOut(tween(UniMotion.ShortMs)) + shrinkVertically()
            ) {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .testTag("uni-ai-tool-trace-content")
                        .padding(start = UniDimensions.SpaceMd, end = UniDimensions.SpaceMd, bottom = UniDimensions.SpaceMd),
                    verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
                ) {
                    HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                    steps.forEach { step ->
                        val dotColor = when (step.tone) {
                            UniSemanticTone.Success -> semantic.success
                            UniSemanticTone.Warning -> semantic.warning
                            UniSemanticTone.Danger -> semantic.danger
                            UniSemanticTone.Info -> semantic.info
                            UniSemanticTone.Neutral -> MaterialTheme.colorScheme.onSurfaceVariant
                        }
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                            verticalAlignment = Alignment.Top
                        ) {
                            Box(
                                modifier = Modifier
                                    .padding(top = 5.dp)
                                    .size(8.dp)
                                    .clip(CircleShape)
                                    .background(dotColor)
                            )
                            Column(
                                modifier = Modifier.weight(1f, fill = false),
                                verticalArrangement = Arrangement.spacedBy(2.dp)
                            ) {
                                Text(
                                    text = "${step.toolName} · ${step.statusLabel}",
                                    style = MaterialTheme.typography.labelMedium,
                                    color = MaterialTheme.colorScheme.onSurface
                                )
                                Text(
                                    text = step.detail,
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                            Spacer(modifier = Modifier.weight(1f))
                            Text(
                                text = "${step.durationMs} ms",
                                style = MaterialTheme.typography.labelSmall.copy(fontFeatureSettings = "tnum"),
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                }
            }
        }
    }
}

/**
 * Chat message bubble supporting bold AnnotatedString prose, tnum Key-Value rows,
 * Stock Runway badges, tappable Evidence pills, and 48dp Copy/Helpful/Retry actions.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun UniAiMessageBubble(
    message: UniAiChatMessage,
    onEvidenceClick: (UniAiEvidenceItem) -> Unit,
    onCopyClick: (UniAiChatMessage) -> Unit,
    onHelpfulClick: (UniAiChatMessage) -> Unit,
    onRetryClick: (UniAiChatMessage) -> Unit,
    modifier: Modifier = Modifier,
    reducedMotion: Boolean = false
) {
    val semantic = UniTheme.semanticColors
    val isUser = message.role == UniAiMessageRole.User

    Column(
        modifier = modifier
            .fillMaxWidth()
            .testTag("uni-ai-message-${message.id}"),
        horizontalAlignment = if (isUser) Alignment.End else Alignment.Start
    ) {
        Surface(
            modifier = Modifier.widthIn(max = 560.dp),
            shape = RoundedCornerShape(
                topStart = UniDimensions.RadiusLg,
                topEnd = UniDimensions.RadiusLg,
                bottomStart = if (isUser) UniDimensions.RadiusLg else UniDimensions.RadiusXs,
                bottomEnd = if (isUser) UniDimensions.RadiusXs else UniDimensions.RadiusLg
            ),
            color = if (isUser) MaterialTheme.colorScheme.primaryContainer else semantic.surfaceRaised,
            contentColor = if (isUser) MaterialTheme.colorScheme.onPrimaryContainer else MaterialTheme.colorScheme.onSurface,
            border = if (isUser) null else BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
        ) {
            Column(
                modifier = Modifier.padding(UniDimensions.SpaceMd),
                verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
            ) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = if (isUser) "You" else "UniCortex",
                        modifier = Modifier.weight(1f, fill = false),
                        style = MaterialTheme.typography.labelMedium,
                        color = if (isUser) MaterialTheme.colorScheme.onPrimaryContainer else MaterialTheme.colorScheme.primary
                    )
                    Spacer(modifier = Modifier.weight(1f))
                    Text(
                        text = message.timestamp,
                        style = MaterialTheme.typography.labelSmall.copy(fontFeatureSettings = "tnum"),
                        color = if (isUser) {
                            MaterialTheme.colorScheme.onPrimaryContainer.copy(alpha = 0.75f)
                        } else {
                            MaterialTheme.colorScheme.onSurfaceVariant
                        }
                    )
                }

                if (!isUser && message.toolTrace.isNotEmpty()) {
                    UniAiToolTraceAccordion(
                        steps = message.toolTrace,
                        reducedMotion = reducedMotion
                    )
                }

                Text(
                    text = parseBoldAnnotatedProse(message.text),
                    style = MaterialTheme.typography.bodyMedium
                )

                if (message.keyValues.isNotEmpty()) {
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(UniDimensions.RadiusMd),
                        color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
                    ) {
                        Column(
                            modifier = Modifier.padding(UniDimensions.SpaceSm),
                            verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs)
                        ) {
                            message.keyValues.forEach { metric ->
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Text(
                                        text = metric.label,
                                        modifier = Modifier.weight(1f, fill = false),
                                        style = MaterialTheme.typography.bodySmall,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                        maxLines = 2,
                                        overflow = TextOverflow.Ellipsis
                                    )
                                    Spacer(modifier = Modifier.weight(1f))
                                    val valueColor = when (metric.tone) {
                                        UniSemanticTone.Success -> semantic.success
                                        UniSemanticTone.Warning -> semantic.warning
                                        UniSemanticTone.Danger -> semantic.danger
                                        UniSemanticTone.Info -> semantic.info
                                        UniSemanticTone.Neutral, null -> MaterialTheme.colorScheme.onSurface
                                    }
                                    Text(
                                        text = metric.value,
                                        style = MaterialTheme.typography.labelLarge.copy(fontFeatureSettings = "tnum"),
                                        color = valueColor
                                    )
                                }
                            }
                        }
                    }
                }

                if (message.stockRunways.isNotEmpty()) {
                    FlowRow(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs),
                        verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs)
                    ) {
                        message.stockRunways.forEach { runway ->
                            val (bg, fg) = when (runway.tone) {
                                UniSemanticTone.Success -> semantic.emeraldSoft to semantic.onEmeraldSoft
                                UniSemanticTone.Warning -> semantic.amberSoft to semantic.onAmberSoft
                                UniSemanticTone.Danger -> semantic.roseSoft to semantic.onRoseSoft
                                UniSemanticTone.Info -> semantic.indigoSoft to semantic.onIndigoSoft
                                UniSemanticTone.Neutral -> semantic.neutral to semantic.onNeutral
                            }
                            Surface(
                                shape = CircleShape,
                                color = bg,
                                contentColor = fg
                            ) {
                                Text(
                                    text = "${runway.skuLabel} · ${runway.daysCover}d cover",
                                    modifier = Modifier.padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceXs),
                                    style = MaterialTheme.typography.labelSmall.copy(fontFeatureSettings = "tnum"),
                                    fontWeight = FontWeight.SemiBold
                                )
                            }
                        }
                    }
                }

                if (message.evidence.isNotEmpty()) {
                    FlowRow(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs),
                        verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs)
                    ) {
                        message.evidence.forEach { item ->
                            Surface(
                                onClick = { onEvidenceClick(item) },
                                modifier = Modifier
                                    .defaultMinSize(minHeight = 48.dp)
                                    .testTag("uni-ai-evidence-pill-${item.id}"),
                                shape = RoundedCornerShape(UniDimensions.RadiusMd),
                                color = semantic.indigoSoft,
                                contentColor = semantic.onIndigoSoft,
                                border = BorderStroke(1.dp, semantic.indigo.copy(alpha = 0.25f))
                            ) {
                                Row(
                                    modifier = Modifier.padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceSm),
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    Text(
                                        text = "Evidence · ${item.title}",
                                        style = MaterialTheme.typography.labelMedium,
                                        maxLines = 1,
                                        overflow = TextOverflow.Ellipsis
                                    )
                                }
                            }
                        }
                    }
                }

                if (!isUser) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs),
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        MessageActionButton(
                            label = "Copy",
                            selected = false,
                            testTag = "uni-ai-action-copy-${message.id}",
                            onClick = { onCopyClick(message) }
                        ) { tint ->
                            UniAiCopyIcon(tint = tint, modifier = Modifier.size(16.dp))
                        }
                        MessageActionButton(
                            label = if (message.isHelpful) "Helpful ✓" else "Helpful",
                            selected = message.isHelpful,
                            testTag = "uni-ai-action-helpful-${message.id}",
                            onClick = { onHelpfulClick(message) }
                        ) { tint ->
                            UniAiThumbUpIcon(tint = tint, modifier = Modifier.size(16.dp))
                        }
                        MessageActionButton(
                            label = "Retry",
                            selected = false,
                            testTag = "uni-ai-action-retry-${message.id}",
                            onClick = { onRetryClick(message) }
                        ) { tint ->
                            UniAiRetryIcon(tint = tint, modifier = Modifier.size(16.dp))
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun MessageActionButton(
    label: String,
    selected: Boolean,
    testTag: String,
    onClick: () -> Unit,
    icon: @Composable (Color) -> Unit
) {
    val semantic = UniTheme.semanticColors
    val bg = if (selected) semantic.emeraldSoft else Color.Transparent
    val fg = if (selected) semantic.onEmeraldSoft else MaterialTheme.colorScheme.onSurfaceVariant
    Surface(
        onClick = onClick,
        modifier = Modifier
            .defaultMinSize(minWidth = 48.dp, minHeight = 48.dp)
            .testTag(testTag),
        shape = RoundedCornerShape(UniDimensions.RadiusMd),
        color = bg
    ) {
        Row(
            modifier = Modifier.padding(horizontal = UniDimensions.SpaceSm, vertical = UniDimensions.SpaceXs),
            horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs),
            verticalAlignment = Alignment.CenterVertically
        ) {
            icon(fg)
            Text(
                text = label,
                style = MaterialTheme.typography.labelMedium,
                color = fg,
                maxLines = 1,
                softWrap = false
            )
        }
    }
}

/**
 * Proposal action card requiring hold-to-confirm for L2 host handoff, paired with a 48dp Dismiss button.
 */
@Composable
fun UniAiProposalActionCard(
    proposal: UniAiProposalItem,
    onConfirm: () -> Unit,
    onDismiss: () -> Unit,
    modifier: Modifier = Modifier,
    reducedMotion: Boolean = false
) {
    val semantic = UniTheme.semanticColors
    Surface(
        modifier = modifier
            .fillMaxWidth()
            .testTag("uni-ai-proposal-card-${proposal.id}"),
        shape = RoundedCornerShape(UniDimensions.RadiusLg),
        color = semantic.surfaceRaised,
        border = BorderStroke(1.dp, semantic.warning.copy(alpha = 0.45f))
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(UniDimensions.SpaceMd),
            verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = proposal.title,
                    modifier = Modifier.weight(1f, fill = false),
                    style = MaterialTheme.typography.titleSmall,
                    color = MaterialTheme.colorScheme.onSurface,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis
                )
                Spacer(modifier = Modifier.weight(1f))
                UniStatusBadge(
                    label = if (proposal.confirmed) "${proposal.gateLevel} Confirmed" else "${proposal.gateLevel} Gate",
                    tone = if (proposal.confirmed) UniSemanticTone.Success else UniSemanticTone.Warning
                )
            }
            Text(
                text = proposal.summary,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Text(
                text = proposal.impactLabel,
                style = MaterialTheme.typography.labelMedium.copy(fontFeatureSettings = "tnum"),
                color = MaterialTheme.colorScheme.primary
            )
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                verticalAlignment = Alignment.CenterVertically
            ) {
                UniHoldToConfirmButton(
                    label = if (proposal.confirmed) "Proposal confirmed" else "Hold to approve (${proposal.gateLevel})",
                    onConfirmed = onConfirm,
                    enabled = !proposal.confirmed,
                    reducedMotion = reducedMotion,
                    tone = UniSemanticTone.Warning,
                    modifier = Modifier
                        .weight(1f)
                        .testTag("uni-ai-proposal-confirm-${proposal.id}")
                )
                UniActionButton(
                    label = "Dismiss",
                    onClick = onDismiss,
                    variant = UniActionVariant.Secondary,
                    modifier = Modifier.testTag("uni-ai-proposal-dismiss-${proposal.id}")
                )
            }
        }
    }
}

/**
 * Recoverable error banner offering Offline Summary and Retry actions with 48dp+ touch targets.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun UniAiErrorRetryBanner(
    message: String,
    onOfflineSummary: () -> Unit,
    onRetry: () -> Unit,
    modifier: Modifier = Modifier
) {
    val semantic = UniTheme.semanticColors
    Surface(
        modifier = modifier
            .fillMaxWidth()
            .testTag("uni-ai-error-banner")
            .semantics { liveRegion = LiveRegionMode.Polite },
        shape = RoundedCornerShape(UniDimensions.RadiusLg),
        color = semantic.roseSoft,
        contentColor = semantic.onRoseSoft,
        border = BorderStroke(1.dp, semantic.danger.copy(alpha = 0.4f))
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(UniDimensions.SpaceMd),
            verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                verticalAlignment = Alignment.CenterVertically
            ) {
                UniStatusBadge(label = "Connection", tone = UniSemanticTone.Danger)
                Text(
                    text = message,
                    modifier = Modifier.weight(1f, fill = false),
                    style = MaterialTheme.typography.bodySmall,
                    color = semantic.onRoseSoft
                )
            }
            FlowRow(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
            ) {
                UniActionButton(
                    label = "Offline Summary",
                    onClick = onOfflineSummary,
                    variant = UniActionVariant.Secondary,
                    modifier = Modifier.testTag("uni-ai-error-offline-summary")
                )
                UniActionButton(
                    label = "Retry",
                    onClick = onRetry,
                    variant = UniActionVariant.Primary,
                    modifier = Modifier.testTag("uni-ai-error-retry")
                )
            }
        }
    }
}

/**
 * Composer dock with optional Scan attachment pill, full-width input, 48dp Scan/Mic/Send
 * vector buttons, and a morphing Active Voice HUD.
 */
@Composable
fun UniAiComposerDock(
    input: String,
    onInputChange: (String) -> Unit,
    onSend: () -> Unit,
    onScanClick: () -> Unit,
    onMicClick: () -> Unit,
    modifier: Modifier = Modifier,
    scanAttachmentLabel: String? = null,
    onClearScanAttachment: () -> Unit = {},
    isVoiceActive: Boolean = false,
    voiceDurationSeconds: Int = 0,
    onStopVoice: () -> Unit = {},
    onSubmitVoice: () -> Unit = {},
    enabled: Boolean = true,
    reducedMotion: Boolean = false,
    placeholder: String = "Ask about stock, sales, or L2 plans…"
) {
    val semantic = UniTheme.semanticColors
    val canSend = enabled && (input.isNotBlank() || !scanAttachmentLabel.isNullOrBlank())

    Surface(
        modifier = modifier
            .fillMaxWidth()
            .testTag("uni-ai-composer-dock"),
        shape = RoundedCornerShape(UniDimensions.RadiusLg),
        color = semantic.surfaceRaised,
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
        shadowElevation = UniElevation.Low
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(UniDimensions.SpaceSm),
            verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
        ) {
            if (!scanAttachmentLabel.isNullOrBlank()) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.Start
                ) {
                    Surface(
                        modifier = Modifier
                            .defaultMinSize(minHeight = 48.dp)
                            .clip(RoundedCornerShape(UniDimensions.RadiusMd))
                            .testTag("uni-ai-scan-pill")
                            .clickable(role = Role.Button, onClick = onClearScanAttachment),
                        shape = RoundedCornerShape(UniDimensions.RadiusMd),
                        color = semantic.coralSoft,
                        contentColor = semantic.onCoralSoft,
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.primary.copy(alpha = 0.35f))
                    ) {
                        Row(
                            modifier = Modifier.padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceXs),
                            horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            UniAiScanIcon(tint = semantic.onCoralSoft, modifier = Modifier.size(16.dp))
                            Text(
                                text = scanAttachmentLabel,
                                modifier = Modifier.weight(1f, fill = false),
                                style = MaterialTheme.typography.labelMedium.copy(fontFeatureSettings = "tnum"),
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                            UniAiCloseIcon(tint = semantic.onCoralSoft, modifier = Modifier.size(14.dp))
                        }
                    }
                }
            }

            if (isVoiceActive) {
                ActiveVoiceHud(
                    durationSeconds = voiceDurationSeconds,
                    reducedMotion = reducedMotion,
                    onCancel = onStopVoice,
                    onSubmit = onSubmitVoice
                )
            } else {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    ComposerIconButton(
                        contentDescription = "Scan barcode or receipt",
                        enabled = enabled,
                        containerColor = MaterialTheme.colorScheme.surfaceVariant,
                        contentColor = MaterialTheme.colorScheme.onSurface,
                        testTag = "uni-ai-composer-scan",
                        onClick = onScanClick
                    ) { tint ->
                        UniAiScanIcon(tint = tint, modifier = Modifier.size(20.dp))
                    }

                    Surface(
                        modifier = Modifier
                            .weight(1f)
                            .heightIn(min = 48.dp),
                        shape = RoundedCornerShape(UniDimensions.RadiusMd),
                        color = MaterialTheme.colorScheme.surface,
                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
                    ) {
                        Box(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceSm),
                            contentAlignment = Alignment.CenterStart
                        ) {
                            if (input.isEmpty()) {
                                Text(
                                    text = placeholder,
                                    style = MaterialTheme.typography.bodyMedium,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                                    maxLines = 1,
                                    overflow = TextOverflow.Ellipsis
                                )
                            }
                            BasicTextField(
                                value = input,
                                onValueChange = onInputChange,
                                enabled = enabled,
                                singleLine = true,
                                keyboardOptions = KeyboardOptions(imeAction = ImeAction.Send),
                                keyboardActions = KeyboardActions(
                                    onSend = { if (canSend) onSend() }
                                ),
                                textStyle = MaterialTheme.typography.bodyMedium.copy(
                                    color = MaterialTheme.colorScheme.onSurface
                                ),
                                cursorBrush = SolidColor(MaterialTheme.colorScheme.primary),
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .testTag("uni-ai-composer-input")
                                    .semantics { contentDescription = placeholder }
                            )
                        }
                    }

                    ComposerIconButton(
                        contentDescription = "Start voice input",
                        enabled = enabled,
                        containerColor = MaterialTheme.colorScheme.surfaceVariant,
                        contentColor = MaterialTheme.colorScheme.onSurface,
                        testTag = "uni-ai-composer-mic",
                        onClick = onMicClick
                    ) { tint ->
                        UniAiMicIcon(tint = tint, modifier = Modifier.size(20.dp))
                    }

                    ComposerIconButton(
                        contentDescription = "Send message",
                        enabled = canSend,
                        containerColor = if (canSend) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surfaceVariant,
                        contentColor = if (canSend) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurfaceVariant,
                        testTag = "uni-ai-composer-send",
                        onClick = onSend
                    ) { tint ->
                        UniAiSendIcon(tint = tint, modifier = Modifier.size(20.dp))
                    }
                }
            }
        }
    }
}

@Composable
private fun ActiveVoiceHud(
    durationSeconds: Int,
    reducedMotion: Boolean,
    onCancel: () -> Unit,
    onSubmit: () -> Unit
) {
    val semantic = UniTheme.semanticColors
    val infiniteTransition = rememberInfiniteTransition(label = "voiceHud")
    val pulse by if (reducedMotion) {
        androidx.compose.runtime.remember { mutableStateOf(0.7f) }
    } else {
        infiniteTransition.animateFloat(
            initialValue = 0.35f,
            targetValue = 1f,
            animationSpec = infiniteRepeatable(
                animation = tween(durationMillis = 650),
                repeatMode = RepeatMode.Reverse
            ),
            label = "voicePulse"
        )
    }
    val mins = durationSeconds / 60
    val secs = durationSeconds % 60
    val formattedTime = "${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}"

    Surface(
        modifier = Modifier
            .fillMaxWidth()
            .testTag("uni-ai-voice-hud"),
        shape = RoundedCornerShape(UniDimensions.RadiusMd),
        color = semantic.coralSoft,
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.primary.copy(alpha = 0.4f))
    ) {
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = UniDimensions.SpaceSm, vertical = UniDimensions.SpaceXs),
            horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
            verticalAlignment = Alignment.CenterVertically
        ) {
            ComposerIconButton(
                contentDescription = "Cancel voice input",
                enabled = true,
                containerColor = MaterialTheme.colorScheme.surface,
                contentColor = MaterialTheme.colorScheme.onSurface,
                testTag = "uni-ai-voice-cancel",
                onClick = onCancel
            ) { tint ->
                UniAiCloseIcon(tint = tint, modifier = Modifier.size(18.dp))
            }

            val barColor = MaterialTheme.colorScheme.primary
            Canvas(
                modifier = Modifier
                    .weight(1f)
                    .height(28.dp)
            ) {
                val barCount = 12
                val barWidth = (size.width / (barCount * 2f)).coerceAtLeast(3f)
                val gap = (size.width - barCount * barWidth) / (barCount - 1).coerceAtLeast(1)
                for (i in 0 until barCount) {
                    val wave = ((i % 4) + 1) / 4f
                    val h = (size.height * (0.28f + 0.65f * wave * pulse)).coerceAtLeast(4f)
                    val x = i * (barWidth + gap)
                    val y = (size.height - h) / 2f
                    drawRoundRect(
                        color = barColor,
                        topLeft = Offset(x, y),
                        size = Size(barWidth, h),
                        cornerRadius = CornerRadius(barWidth / 2f, barWidth / 2f)
                    )
                }
            }

            Text(
                text = "Listening · $formattedTime",
                style = MaterialTheme.typography.labelMedium.copy(fontFeatureSettings = "tnum"),
                color = semantic.onCoralSoft,
                maxLines = 1,
                softWrap = false
            )

            ComposerIconButton(
                contentDescription = "Send voice transcript",
                enabled = true,
                containerColor = MaterialTheme.colorScheme.primary,
                contentColor = MaterialTheme.colorScheme.onPrimary,
                testTag = "uni-ai-voice-submit",
                onClick = onSubmit
            ) { tint ->
                UniAiCheckIcon(tint = tint, modifier = Modifier.size(18.dp))
            }
        }
    }
}

@Composable
private fun ComposerIconButton(
    contentDescription: String,
    enabled: Boolean,
    containerColor: Color,
    contentColor: Color,
    testTag: String,
    onClick: () -> Unit,
    icon: @Composable (Color) -> Unit
) {
    Surface(
        onClick = onClick,
        enabled = enabled,
        modifier = Modifier
            .size(48.dp)
            .testTag(testTag)
            .semantics { this.contentDescription = contentDescription },
        shape = CircleShape,
        color = containerColor
    ) {
        Box(contentAlignment = Alignment.Center) {
            icon(contentColor)
        }
    }
}

/**
 * Modal bottom sheet inspecting an evidence citation pill.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun UniAiEvidenceModalSheet(
    evidence: UniAiEvidenceItem,
    onDismiss: () -> Unit
) {
    val semantic = UniTheme.semanticColors
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)

    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = sheetState,
        containerColor = MaterialTheme.colorScheme.surface,
        contentColor = MaterialTheme.colorScheme.onSurface
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .navigationBarsPadding()
                .padding(horizontal = UniDimensions.SpaceLg, vertical = UniDimensions.SpaceMd)
                .testTag("uni-ai-evidence-sheet"),
            verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = evidence.title,
                    modifier = Modifier.weight(1f, fill = false),
                    style = MaterialTheme.typography.titleLarge,
                    color = MaterialTheme.colorScheme.onSurface
                )
                Spacer(modifier = Modifier.weight(1f))
                UniStatusBadge(label = evidence.confidenceLabel, tone = UniSemanticTone.Info)
            }
            Text(
                text = "${evidence.source} · ${evidence.timestamp}",
                style = MaterialTheme.typography.labelMedium.copy(fontFeatureSettings = "tnum"),
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Surface(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(UniDimensions.RadiusMd),
                color = semantic.surfaceRaised,
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
            ) {
                Text(
                    text = evidence.excerpt,
                    modifier = Modifier.padding(UniDimensions.SpaceMd),
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurface
                )
            }
            UniActionButton(
                label = "Close Evidence",
                onClick = onDismiss,
                variant = UniActionVariant.Primary,
                modifier = Modifier
                    .fillMaxWidth()
                    .testTag("uni-ai-evidence-sheet-close")
            )
        }
    }
}

/**
 * Floating Undo Toast wrapper for UniAiChatKit actions.
 */
@Composable
fun UniAiFloatingUndoToast(
    message: String,
    onUndo: () -> Unit,
    onDismiss: () -> Unit,
    modifier: Modifier = Modifier
) {
    UniUndoToastBanner(
        message = message,
        onUndo = onUndo,
        onDismiss = onDismiss,
        modifier = modifier.testTag("uni-ai-floating-undo-toast")
    )
}

@Composable
private fun UniAiSparkleIcon(tint: Color, modifier: Modifier = Modifier) {
    Canvas(modifier = modifier) {
        val u = size.minDimension / 24f
        val star = Path().apply {
            moveTo(12f * u, 2.5f * u)
            quadraticTo(12f * u, 12f * u, 21.5f * u, 12f * u)
            quadraticTo(12f * u, 12f * u, 12f * u, 21.5f * u)
            quadraticTo(12f * u, 12f * u, 2.5f * u, 12f * u)
            quadraticTo(12f * u, 12f * u, 12f * u, 2.5f * u)
            close()
        }
        drawPath(star, color = tint, style = Stroke(width = 1.9f * u, cap = StrokeCap.Round, join = StrokeJoin.Round))
    }
}

@Composable
private fun UniAiScanIcon(tint: Color, modifier: Modifier = Modifier) {
    Canvas(modifier = modifier) {
        val u = size.minDimension / 24f
        val stroke = Stroke(width = 2f * u, cap = StrokeCap.Round, join = StrokeJoin.Round)
        val tl = Path().apply { moveTo(4f * u, 8f * u); lineTo(4f * u, 4f * u); lineTo(8f * u, 4f * u) }
        val tr = Path().apply { moveTo(16f * u, 4f * u); lineTo(20f * u, 4f * u); lineTo(20f * u, 8f * u) }
        val bl = Path().apply { moveTo(4f * u, 16f * u); lineTo(4f * u, 20f * u); lineTo(8f * u, 20f * u) }
        val br = Path().apply { moveTo(16f * u, 20f * u); lineTo(20f * u, 20f * u); lineTo(20f * u, 16f * u) }
        drawPath(tl, tint, style = stroke)
        drawPath(tr, tint, style = stroke)
        drawPath(bl, tint, style = stroke)
        drawPath(br, tint, style = stroke)
        drawLine(tint, Offset(5f * u, 12f * u), Offset(19f * u, 12f * u), strokeWidth = 2f * u, cap = StrokeCap.Round)
    }
}

@Composable
private fun UniAiMicIcon(tint: Color, modifier: Modifier = Modifier) {
    Canvas(modifier = modifier) {
        val u = size.minDimension / 24f
        val stroke = Stroke(width = 2f * u, cap = StrokeCap.Round, join = StrokeJoin.Round)
        drawRoundRect(
            color = tint,
            topLeft = Offset(9f * u, 3f * u),
            size = Size(6f * u, 10f * u),
            cornerRadius = CornerRadius(3f * u, 3f * u),
            style = stroke
        )
        val arc = Path().apply {
            moveTo(6f * u, 11f * u)
            quadraticTo(6f * u, 17f * u, 12f * u, 17f * u)
            quadraticTo(18f * u, 17f * u, 18f * u, 11f * u)
        }
        drawPath(arc, tint, style = stroke)
        drawLine(tint, Offset(12f * u, 17f * u), Offset(12f * u, 21f * u), strokeWidth = 2f * u, cap = StrokeCap.Round)
    }
}

@Composable
private fun UniAiSendIcon(tint: Color, modifier: Modifier = Modifier) {
    Canvas(modifier = modifier) {
        val u = size.minDimension / 24f
        val path = Path().apply {
            moveTo(4f * u, 12f * u)
            lineTo(19f * u, 12f * u)
            moveTo(13f * u, 6f * u)
            lineTo(19.5f * u, 12f * u)
            lineTo(13f * u, 18f * u)
        }
        drawPath(path, tint, style = Stroke(width = 2.1f * u, cap = StrokeCap.Round, join = StrokeJoin.Round))
    }
}

@Composable
private fun UniAiChevronIcon(expanded: Boolean, tint: Color, modifier: Modifier = Modifier) {
    Canvas(modifier = modifier) {
        val u = size.minDimension / 24f
        val path = Path().apply {
            if (expanded) {
                moveTo(6f * u, 15f * u)
                lineTo(12f * u, 9f * u)
                lineTo(18f * u, 15f * u)
            } else {
                moveTo(6f * u, 9f * u)
                lineTo(12f * u, 15f * u)
                lineTo(18f * u, 9f * u)
            }
        }
        drawPath(path, tint, style = Stroke(width = 2f * u, cap = StrokeCap.Round, join = StrokeJoin.Round))
    }
}

@Composable
private fun UniAiCopyIcon(tint: Color, modifier: Modifier = Modifier) {
    Canvas(modifier = modifier) {
        val u = size.minDimension / 24f
        val stroke = Stroke(width = 1.8f * u, cap = StrokeCap.Round, join = StrokeJoin.Round)
        drawRoundRect(
            color = tint,
            topLeft = Offset(9f * u, 9f * u),
            size = Size(11f * u, 11f * u),
            cornerRadius = CornerRadius(2f * u, 2f * u),
            style = stroke
        )
        val back = Path().apply {
            moveTo(6f * u, 15f * u)
            lineTo(4.5f * u, 15f * u)
            lineTo(4.5f * u, 4.5f * u)
            lineTo(15f * u, 4.5f * u)
            lineTo(15f * u, 6f * u)
        }
        drawPath(back, tint, style = stroke)
    }
}

@Composable
private fun UniAiThumbUpIcon(tint: Color, modifier: Modifier = Modifier) {
    Canvas(modifier = modifier) {
        val u = size.minDimension / 24f
        val path = Path().apply {
            moveTo(7f * u, 11f * u)
            lineTo(11f * u, 4f * u)
            lineTo(13.5f * u, 4.5f * u)
            lineTo(12.5f * u, 10f * u)
            lineTo(19f * u, 10f * u)
            lineTo(17.5f * u, 19.5f * u)
            lineTo(7f * u, 19.5f * u)
            close()
        }
        drawPath(path, tint, style = Stroke(width = 1.8f * u, cap = StrokeCap.Round, join = StrokeJoin.Round))
        drawLine(tint, Offset(4f * u, 11f * u), Offset(4f * u, 19.5f * u), strokeWidth = 2f * u, cap = StrokeCap.Round)
    }
}

@Composable
private fun UniAiRetryIcon(tint: Color, modifier: Modifier = Modifier) {
    Canvas(modifier = modifier) {
        val u = size.minDimension / 24f
        val stroke = Stroke(width = 1.8f * u, cap = StrokeCap.Round, join = StrokeJoin.Round)
        drawArc(
            color = tint,
            startAngle = -45f,
            sweepAngle = 270f,
            useCenter = false,
            topLeft = Offset(4.5f * u, 4.5f * u),
            size = Size(15f * u, 15f * u),
            style = stroke
        )
        val arrow = Path().apply {
            moveTo(15.5f * u, 4f * u)
            lineTo(19.5f * u, 5.5f * u)
            lineTo(18f * u, 9.5f * u)
        }
        drawPath(arrow, tint, style = stroke)
    }
}

@Composable
private fun UniAiCloseIcon(tint: Color, modifier: Modifier = Modifier) {
    Canvas(modifier = modifier) {
        val u = size.minDimension / 24f
        drawLine(tint, Offset(6f * u, 6f * u), Offset(18f * u, 18f * u), strokeWidth = 2f * u, cap = StrokeCap.Round)
        drawLine(tint, Offset(18f * u, 6f * u), Offset(6f * u, 18f * u), strokeWidth = 2f * u, cap = StrokeCap.Round)
    }
}

@Composable
private fun UniAiCheckIcon(tint: Color, modifier: Modifier = Modifier) {
    Canvas(modifier = modifier) {
        val u = size.minDimension / 24f
        val path = Path().apply {
            moveTo(5f * u, 12.5f * u)
            lineTo(10f * u, 17.5f * u)
            lineTo(19.5f * u, 7f * u)
        }
        drawPath(path, tint, style = Stroke(width = 2.2f * u, cap = StrokeCap.Round, join = StrokeJoin.Round))
    }
}
