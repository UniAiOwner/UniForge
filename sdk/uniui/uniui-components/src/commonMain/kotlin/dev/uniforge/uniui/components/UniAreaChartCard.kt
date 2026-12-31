package dev.uniforge.uniui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import dev.uniforge.uniui.tokens.LocalUniStyle
import dev.uniforge.uniui.tokens.UniSurfaceTier
import dev.uniforge.uniui.tokens.platformSurfaceEffect
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import dev.uniforge.uniui.tokens.UniTheme
import dev.uniforge.uniui.tokens.UniDimensions
import kotlin.math.roundToInt

@Immutable
data class UniChartPoint(
    val label: String,
    val value: Float,
    val formattedValue: String
)

@Immutable
data class UniChartSeries(
    val rangeLabel: String,
    val headlineValue: String,
    val deltaLabel: String,
    val deltaPositive: Boolean,
    val points: List<UniChartPoint>
)

/**
 * Part 19.4 / 6.8 Interactive Cubic-Bezier Area Chart with scrub crosshair and range tabs.
 */
@Composable
fun UniAreaChartCard(
    title: String,
    seriesOptions: List<UniChartSeries>,
    modifier: Modifier = Modifier
) {
    if (seriesOptions.isEmpty()) return
    val style = LocalUniStyle.current
    val semantic = UniTheme.semanticColors
    val compactScale = LocalDensity.current.fontScale < 1.4f
    var selectedRangeIndex by remember { mutableIntStateOf(0) }
    val activeSeries = seriesOptions[selectedRangeIndex.coerceIn(0, seriesOptions.lastIndex)]
    var scrubbedIndex by remember(selectedRangeIndex) {
        mutableIntStateOf((activeSeries.points.size - 1).coerceAtLeast(0))
    }

    val safeIndex = scrubbedIndex.coerceIn(0, (activeSeries.points.size - 1).coerceAtLeast(0))
    val activePoint = activeSeries.points.getOrNull(safeIndex)
    val lineColor = style.colors.primary
    val gridColor = style.colors.outline.copy(alpha = 0.55f)
    val deltaBg = if (activeSeries.deltaPositive) semantic.emeraldSoft else semantic.roseSoft
    val deltaFg = if (activeSeries.deltaPositive) semantic.onEmeraldSoft else semantic.onRoseSoft
    val shape = RoundedCornerShape(style.surfacePhysics.cardRadiusDp.coerceAtLeast(0).dp)

    Box(
        modifier = modifier
            .fillMaxWidth()
            .platformSurfaceEffect(tier = UniSurfaceTier.L1_CARD, shape = shape, style = style)
            .testTag("uni-area-chart-card"),
    ) {
        CompositionLocalProvider(LocalContentColor provides style.colors.onSurface) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(UniDimensions.SpaceMd),
                verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
            ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text(
                    text = title,
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    maxLines = if (compactScale) 1 else 2,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f, fill = false)
                )
                Surface(
                    shape = CircleShape,
                    color = deltaBg
                ) {
                    Text(
                        text = activeSeries.deltaLabel,
                        modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp),
                        style = MaterialTheme.typography.labelSmall.copy(fontFeatureSettings = "tnum"),
                        fontWeight = FontWeight.SemiBold,
                        color = deltaFg,
                        maxLines = 1
                    )
                }
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.Bottom
            ) {
                Text(
                    text = activePoint?.formattedValue ?: activeSeries.headlineValue,
                    style = MaterialTheme.typography.headlineSmall.copy(fontFeatureSettings = "tnum"),
                    fontWeight = FontWeight.Bold,
                    color = MaterialTheme.colorScheme.onSurface,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    modifier = Modifier.weight(1f, fill = false)
                )
                if (activePoint != null) {
                    Text(
                        text = "${activeSeries.rangeLabel} · ${activePoint.label}",
                        style = MaterialTheme.typography.bodySmall.copy(fontFeatureSettings = "tnum"),
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 1
                    )
                }
            }

            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(6.dp)
            ) {
                seriesOptions.forEachIndexed { idx, series ->
                    val isSelected = idx == selectedRangeIndex
                    Surface(
                        modifier = Modifier
                            .weight(1f)
                            .defaultMinSize(minWidth = 48.dp, minHeight = 48.dp)
                            .clip(RoundedCornerShape(UniDimensions.RadiusMd))
                            .testTag("chart-range-${series.rangeLabel}")
                            .clickable(role = Role.Tab) { selectedRangeIndex = idx },
                        shape = RoundedCornerShape(UniDimensions.RadiusMd),
                        color = if (isSelected) semantic.coralSoft else Color.Transparent,
                        border = BorderStroke(
                            1.dp,
                            if (isSelected) lineColor.copy(alpha = 0.5f) else MaterialTheme.colorScheme.outlineVariant
                        )
                    ) {
                        Box(
                            modifier = Modifier.padding(horizontal = 8.dp),
                            contentAlignment = Alignment.Center
                        ) {
                            Text(
                                text = series.rangeLabel,
                                style = MaterialTheme.typography.labelMedium,
                                fontWeight = if (isSelected) FontWeight.Bold else FontWeight.Medium,
                                color = if (isSelected) semantic.onCoralSoft else MaterialTheme.colorScheme.onSurfaceVariant,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                        }
                    }
                }
            }

            if (activeSeries.points.size >= 2) {
                val points = activeSeries.points
                val hasActivity = points.any { it.value > 0.001f }
                Box(modifier = Modifier.fillMaxWidth()) {
                    Canvas(
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(132.dp)
                            .semantics {
                                contentDescription = "$title ${activeSeries.rangeLabel} trend, ${activePoint?.label ?: ""} ${activePoint?.formattedValue ?: activeSeries.headlineValue}"
                            }
                            .pointerInput(points) {
                                detectTapGestures { offset ->
                                    val ratio = (offset.x / size.width.coerceAtLeast(1)).coerceIn(0f, 1f)
                                    scrubbedIndex = (ratio * (points.size - 1)).roundToInt()
                                }
                            }
                            .pointerInput(points) {
                                detectDragGestures { change, _ ->
                                    val ratio = (change.position.x / size.width.coerceAtLeast(1)).coerceIn(0f, 1f)
                                    scrubbedIndex = (ratio * (points.size - 1)).roundToInt()
                                }
                            }
                    ) {
                        val topPad = 12.dp.toPx()
                        val bottomPad = 10.dp.toPx()
                        val chartH = (size.height - topPad - bottomPad).coerceAtLeast(1f)
                        val minVal = points.minOf { it.value }
                        val maxVal = points.maxOf { it.value }
                        val span = (maxVal - minVal).takeIf { it > 0.001f } ?: 1f

                        // Subtle horizontal dashed grid lines
                        val dash = PathEffect.dashPathEffect(floatArrayOf(8f, 8f), 0f)
                        for (step in 0..2) {
                            val y = topPad + chartH * (step / 2f)
                            drawLine(
                                color = gridColor,
                                start = Offset(0f, y),
                                end = Offset(size.width, y),
                                strokeWidth = 1.dp.toPx(),
                                pathEffect = dash
                            )
                        }

                        val coords = points.mapIndexed { idx, pt ->
                            val x = size.width * (idx.toFloat() / (points.size - 1))
                            val normY = (pt.value - minVal) / span
                            val y = topPad + chartH * (1f - normY)
                            Offset(x, y)
                        }

                        val linePath = Path().apply {
                            moveTo(coords.first().x, coords.first().y)
                            for (i in 1 until coords.size) {
                                val prev = coords[i - 1]
                                val curr = coords[i]
                                val midX = (prev.x + curr.x) / 2f
                                cubicTo(midX, prev.y, midX, curr.y, curr.x, curr.y)
                            }
                        }
                        val fillPath = Path().apply {
                            addPath(linePath)
                            lineTo(coords.last().x, size.height)
                            lineTo(coords.first().x, size.height)
                            close()
                        }

                        drawPath(
                            path = fillPath,
                            brush = Brush.verticalGradient(
                                colors = listOf(lineColor.copy(alpha = 0.28f), lineColor.copy(alpha = 0.0f)),
                                startY = topPad,
                                endY = size.height
                            )
                        )
                        drawPath(
                            path = linePath,
                            color = lineColor,
                            style = Stroke(width = 2.5.dp.toPx(), cap = StrokeCap.Round, join = StrokeJoin.Round)
                        )

                        val selectedOffset = coords[safeIndex]
                        drawLine(
                            color = lineColor.copy(alpha = 0.5f),
                            start = Offset(selectedOffset.x, topPad),
                            end = Offset(selectedOffset.x, size.height),
                            strokeWidth = 1.2.dp.toPx(),
                            pathEffect = dash
                        )
                        drawCircle(
                            color = lineColor,
                            radius = 5.dp.toPx(),
                            center = selectedOffset
                        )
                        drawCircle(
                            color = Color.White,
                            radius = 2.2.dp.toPx(),
                            center = selectedOffset
                        )
                    }

                    if (!hasActivity) {
                        Surface(
                            modifier = Modifier.align(Alignment.Center),
                            shape = CircleShape,
                            color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.85f)
                        ) {
                            Text(
                                text = "No ${activeSeries.rangeLabel.lowercase()} recorded yet today",
                                modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp),
                                style = MaterialTheme.typography.labelMedium,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                        }
                    }
                }

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    val midIdx = points.size / 2
                    listOf(points.first(), points[midIdx], points.last()).forEach { labelPt ->
                        Text(
                            text = labelPt.label,
                            style = MaterialTheme.typography.labelSmall.copy(fontFeatureSettings = "tnum"),
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            maxLines = 1
                        )
                    }
                }
            }
        }
        }
    }
}
