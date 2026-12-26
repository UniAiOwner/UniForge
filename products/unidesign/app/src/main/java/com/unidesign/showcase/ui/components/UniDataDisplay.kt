package com.unidesign.showcase.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.unidesign.showcase.ui.theme.UniDimensions
import com.unidesign.showcase.ui.theme.UniTheme

@Immutable
data class UniTableColumn(
    val key: String,
    val title: String,
    val width: Dp = 112.dp,
    val numeric: Boolean = false
)

@Immutable
data class UniTableRowData(
    val id: String,
    val cells: Map<String, String>
)

/**
 * Part 6.8 Data Table with horizontal scroll safety, tabular numeric alignment, and 48dp row targets.
 */
@Composable
fun UniDataTable(
    columns: List<UniTableColumn>,
    rows: List<UniTableRowData>,
    modifier: Modifier = Modifier,
    onRowClick: ((UniTableRowData) -> Unit)? = null
) {
    val semantic = UniTheme.semanticColors
    val compactScale = LocalDensity.current.fontScale < 1.4f
    Surface(
        modifier = modifier
            .fillMaxWidth()
            .testTag("uni-data-table"),
        shape = RoundedCornerShape(UniDimensions.RadiusLg),
        color = if (semantic.isDark) semantic.surfaceRaised else MaterialTheme.colorScheme.surface,
        border = BorderStroke(1.dp, if (semantic.isDark) semantic.borderStrong else MaterialTheme.colorScheme.outlineVariant)
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .horizontalScroll(rememberScrollState())
        ) {
            // Header row
            Surface(color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.55f)) {
                Row(
                    modifier = Modifier.padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceSm),
                    horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    columns.forEach { col ->
                        Text(
                            text = col.title,
                            modifier = Modifier.width(col.width),
                            style = MaterialTheme.typography.labelMedium,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            textAlign = if (col.numeric) TextAlign.End else TextAlign.Start,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                }
            }
            HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
            rows.forEachIndexed { idx, row ->
                val clickableModifier = if (onRowClick != null) {
                    Modifier.clickable(role = Role.Button) { onRowClick(row) }
                } else {
                    Modifier
                }
                Row(
                    modifier = clickableModifier
                        .defaultMinSize(minHeight = 48.dp)
                        .padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceSm),
                    horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    columns.forEach { col ->
                        val cellText = row.cells[col.key] ?: "—"
                        Text(
                            text = cellText,
                            modifier = Modifier.width(col.width),
                            style = if (col.numeric) {
                                MaterialTheme.typography.bodyMedium.copy(fontFeatureSettings = "tnum")
                            } else {
                                MaterialTheme.typography.bodyMedium
                            },
                            color = MaterialTheme.colorScheme.onSurface,
                            textAlign = if (col.numeric) TextAlign.End else TextAlign.Start,
                            maxLines = if (compactScale) 1 else 2,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                }
                if (idx < rows.lastIndex) {
                    HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f))
                }
            }
        }
    }
}

@Immutable
data class UniDonutSegment(
    val label: String,
    val value: Float,
    val tone: UniSemanticTone
)

/**
 * Part 19.4 / 6.8 Donut Health Card with tabular center readout and accessible legend.
 */
@Composable
fun UniDonutHealthCard(
    title: String,
    centerHeadline: String,
    centerCaption: String,
    segments: List<UniDonutSegment>,
    modifier: Modifier = Modifier
) {
    val semantic = UniTheme.semanticColors
    val total = segments.sumOf { it.value.toDouble() }.toFloat().coerceAtLeast(0.001f)
    val toneColorMap = mapOf(
        UniSemanticTone.Success to semantic.success,
        UniSemanticTone.Warning to semantic.warning,
        UniSemanticTone.Danger to semantic.danger,
        UniSemanticTone.Info to semantic.indigo,
        UniSemanticTone.Neutral to MaterialTheme.colorScheme.outline
    )

    Surface(
        modifier = modifier
            .fillMaxWidth()
            .testTag("uni-donut-health-card"),
        shape = RoundedCornerShape(UniDimensions.RadiusLg),
        color = if (semantic.isDark) semantic.surfaceRaised else MaterialTheme.colorScheme.surface,
        border = BorderStroke(1.dp, if (semantic.isDark) semantic.borderStrong else MaterialTheme.colorScheme.outlineVariant)
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(UniDimensions.SpaceMd),
            verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)
        ) {
            Text(
                text = title,
                style = MaterialTheme.typography.titleSmall,
                fontWeight = FontWeight.SemiBold,
                color = MaterialTheme.colorScheme.onSurface
            )
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceLg),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Box(
                    modifier = Modifier
                        .size(116.dp)
                        .semantics { contentDescription = "$title: $centerHeadline $centerCaption" },
                    contentAlignment = Alignment.Center
                ) {
                    Canvas(Modifier.size(104.dp)) {
                        val strokePx = 12.dp.toPx()
                        var startAngle = -90f
                        segments.forEach { seg ->
                            val sweep = (seg.value / total) * 360f
                            val color = toneColorMap[seg.tone] ?: Color.Gray
                            drawArc(
                                color = color,
                                startAngle = startAngle,
                                sweepAngle = (sweep - 3f).coerceAtLeast(1f),
                                useCenter = false,
                                style = Stroke(width = strokePx, cap = StrokeCap.Round)
                            )
                            startAngle += sweep
                        }
                    }
                    Column(horizontalAlignment = Alignment.CenterHorizontally) {
                        Text(
                            text = centerHeadline,
                            style = MaterialTheme.typography.titleMedium.copy(fontFeatureSettings = "tnum"),
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.onSurface
                        )
                        Text(
                            text = centerCaption,
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                    }
                }
                Column(
                    modifier = Modifier.weight(1f),
                    verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs)
                ) {
                    segments.forEach { seg ->
                        val color = toneColorMap[seg.tone] ?: Color.Gray
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Row(
                                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs),
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Canvas(Modifier.size(8.dp)) {
                                    drawCircle(color = color)
                                }
                                Text(
                                    text = seg.label,
                                    style = MaterialTheme.typography.bodySmall,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                            Text(
                                text = "${((seg.value / total) * 100).toInt()}%",
                                style = MaterialTheme.typography.labelMedium.copy(fontFeatureSettings = "tnum"),
                                fontWeight = FontWeight.SemiBold,
                                color = MaterialTheme.colorScheme.onSurface
                            )
                        }
                    }
                }
            }
        }
    }
}

/**
 * Part 4.3 / 6.7 Avatar badge with token-bound container and optional online indicator.
 */
@Composable
fun UniAvatar(
    initials: String,
    modifier: Modifier = Modifier,
    size: Dp = 40.dp,
    online: Boolean = false
) {
    val semantic = UniTheme.semanticColors
    Box(
        modifier = modifier
            .size(size)
            .semantics { contentDescription = if (online) "$initials, online" else initials },
        contentAlignment = Alignment.Center
    ) {
        Surface(
            modifier = Modifier.size(size),
            shape = CircleShape,
            color = semantic.indigoSoft,
            border = BorderStroke(1.dp, semantic.indigo.copy(alpha = 0.25f))
        ) {
            Box(contentAlignment = Alignment.Center) {
                Text(
                    text = initials.take(2).uppercase(),
                    style = MaterialTheme.typography.labelLarge,
                    fontWeight = FontWeight.Bold,
                    color = semantic.onIndigoSoft
                )
            }
        }
        if (online) {
            Canvas(
                modifier = Modifier
                    .align(Alignment.BottomEnd)
                    .size(12.dp)
            ) {
                drawCircle(color = Color.White, radius = this.size.minDimension / 2f)
                drawCircle(color = semantic.success, radius = this.size.minDimension / 2.8f)
            }
        }
    }
}

/**
 * INVENT-03 Living Intent Row: timeline item with subtle vertical connector line,
 * UniAvatar, title/supporting text, status badge, and 48dp quick action button.
 */
@Composable
fun UniLivingIntentRow(
    title: String,
    supportingText: String,
    avatarInitials: String,
    statusLabel: String,
    actionLabel: String,
    onActionClick: () -> Unit,
    modifier: Modifier = Modifier,
    statusTone: UniSemanticTone = UniSemanticTone.Info,
    online: Boolean = false,
    showConnectorTop: Boolean = false,
    showConnectorBottom: Boolean = true,
    actionIcon: @Composable () -> Unit = {
        Text(
            text = "→",
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.Bold
        )
    }
) {
    val connectorColor = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.7f)
    Row(
        modifier = modifier
            .fillMaxWidth()
            .testTag("uni-living-intent-row")
            .padding(vertical = UniDimensions.SpaceXs),
        horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Column(
            modifier = Modifier.width(40.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            if (showConnectorTop) {
                Box(
                    modifier = Modifier
                        .width(2.dp)
                        .height(10.dp)
                        .background(connectorColor, CircleShape)
                )
            } else {
                Spacer(modifier = Modifier.height(10.dp))
            }
            UniAvatar(
                initials = avatarInitials,
                size = 36.dp,
                online = online
            )
            if (showConnectorBottom) {
                Box(
                    modifier = Modifier
                        .width(2.dp)
                        .height(12.dp)
                        .background(connectorColor, CircleShape)
                )
            } else {
                Spacer(modifier = Modifier.height(12.dp))
            }
        }
        Column(
            modifier = Modifier.weight(1f),
            verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = title,
                    modifier = Modifier.weight(1f, fill = false),
                    style = MaterialTheme.typography.bodyLarge,
                    fontWeight = FontWeight.SemiBold,
                    color = MaterialTheme.colorScheme.onSurface,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis
                )
                UniStatusBadge(
                    label = statusLabel,
                    tone = statusTone
                )
            }
            Text(
                text = supportingText,
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis
            )
        }
        UniIconActionButton(
            contentDescription = actionLabel,
            onClick = onActionClick,
            modifier = Modifier.testTag("uni-living-intent-action"),
            icon = actionIcon
        )
    }
}
