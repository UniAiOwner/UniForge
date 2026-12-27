package dev.uniforge.uniui.components

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CheckboxDefaults
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.RadioButton
import androidx.compose.material3.RadioButtonDefaults
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import dev.uniforge.uniui.tokens.LocalUniStyle
import dev.uniforge.uniui.tokens.UniTheme
import dev.uniforge.uniui.tokens.UniDimensions
import dev.uniforge.uniui.tokens.UniMotion
import dev.uniforge.uniui.tokens.UniSurfaceTier
import dev.uniforge.uniui.tokens.platformSurfaceEffect

/**
 * Tactile spring-animated switch with 48dp minimum touch target and Role.Switch semantics.
 */
@Composable
fun UniSwitch(
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
    label: String,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    reducedMotion: Boolean = false
) {
    val style = LocalUniStyle.current
    val minDp = style.surfacePhysics.minTouchTargetDp.coerceAtLeast(48).dp
    val rowShape = RoundedCornerShape(style.surfacePhysics.cardRadiusDp.coerceAtLeast(0).dp)
    val trackShape = if (style.surfacePhysics.cardRadiusDp == 0) RoundedCornerShape(0.dp) else CircleShape
    val borderWidth = style.surfacePhysics.borderStrokeDp.coerceAtLeast(0f).dp
    val compactScale = LocalDensity.current.fontScale < 1.4f
    val trackColor by animateColorAsState(
        targetValue = when {
            !enabled -> style.colors.surfaceContainer.copy(alpha = 0.5f)
            checked -> style.colors.primary
            else -> style.colors.surfaceContainer
        },
        animationSpec = tween(durationMillis = if (reducedMotion) 0 else style.motion.reducedMotionMs),
        label = "uniSwitchTrack"
    )
    val thumbOffset by animateDpAsState(
        targetValue = if (checked) 22.dp else 4.dp,
        animationSpec = if (reducedMotion) tween(0) else spring(
            stiffness = style.motion.springStiffness,
            dampingRatio = style.motion.springDampingRatio
        ),
        label = "uniSwitchThumb"
    )

    Row(
        modifier = modifier
            .defaultMinSize(minHeight = minDp)
            .clip(rowShape)
            .toggleable(
                value = checked,
                enabled = enabled,
                role = Role.Switch,
                onValueChange = onCheckedChange
            )
            .padding(horizontal = UniDimensions.SpaceSm, vertical = UniDimensions.SpaceXs),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)
    ) {
        Text(
            text = label,
            modifier = Modifier.weight(1f, fill = false),
            style = MaterialTheme.typography.bodyMedium,
            fontWeight = FontWeight.Medium,
            color = if (enabled) style.colors.onSurface else MaterialTheme.colorScheme.onSurfaceVariant,
            maxLines = if (compactScale) 1 else 3,
            softWrap = !compactScale,
            overflow = TextOverflow.Ellipsis
        )
        Box(
            modifier = Modifier
                .width(48.dp)
                .height(28.dp)
                .clip(trackShape)
                .background(trackColor)
                .then(
                    if (borderWidth > 0.dp) {
                        Modifier.border(borderWidth, style.colors.outline, trackShape)
                    } else {
                        Modifier
                    }
                ),
            contentAlignment = Alignment.CenterStart
        ) {
            Box(
                modifier = Modifier
                    .offset(x = thumbOffset)
                    .size(22.dp)
                    .clip(trackShape)
                    .background(if (checked) style.colors.onPrimary else style.colors.surface)
            )
        }
    }
}

/**
 * Interactive filter chip with 48dp accessible height and semantic container colors.
 */
@Composable
fun UniFilterChip(
    label: String,
    selected: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    countBadge: Int? = null
) {
    val style = LocalUniStyle.current
    val minDp = style.surfacePhysics.minTouchTargetDp.coerceAtLeast(48).dp
    val chipShape = if (style.surfacePhysics.cardRadiusDp == 0) RoundedCornerShape(0.dp) else CircleShape
    val borderWidth = style.surfacePhysics.borderStrokeDp.coerceAtLeast(1f).dp
    val compactScale = LocalDensity.current.fontScale < 1.4f
    val containerColor = if (selected) style.colors.primary.copy(alpha = 0.14f) else style.colors.surface
    val contentColor = if (selected) style.colors.primary else style.colors.onSurface
    val borderColor = if (selected) style.colors.primary else style.colors.outline

    Surface(
        modifier = modifier
            .defaultMinSize(minHeight = minDp)
            .clip(chipShape)
            .clickable(role = Role.Checkbox, onClick = onClick)
            .semantics {
                contentDescription = if (selected) "$label, selected" else label
            },
        shape = chipShape,
        color = containerColor,
        border = BorderStroke(if (selected) borderWidth + 0.5.dp else borderWidth, borderColor)
    ) {
        Row(
            modifier = Modifier.padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceSm),
            horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs),
            verticalAlignment = Alignment.CenterVertically
        ) {
            if (selected) {
                Canvas(Modifier.size(12.dp)) {
                    drawLine(
                        color = contentColor,
                        start = Offset(size.width * 0.15f, size.height * 0.52f),
                        end = Offset(size.width * 0.42f, size.height * 0.78f),
                        strokeWidth = 2.dp.toPx(),
                        cap = StrokeCap.Round
                    )
                    drawLine(
                        color = contentColor,
                        start = Offset(size.width * 0.42f, size.height * 0.78f),
                        end = Offset(size.width * 0.85f, size.height * 0.22f),
                        strokeWidth = 2.dp.toPx(),
                        cap = StrokeCap.Round
                    )
                }
            }
            Text(
                text = if (countBadge != null) "$label ($countBadge)" else label,
                style = MaterialTheme.typography.labelLarge,
                fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Medium,
                color = contentColor,
                maxLines = if (compactScale) 1 else 2,
                softWrap = !compactScale,
                overflow = TextOverflow.Ellipsis
            )
        }
    }
}

/**
 * Token-bound Outlined TextField with focus ring (1dp -> 2dp), helper text, and inline error shake.
 */
@Composable
fun UniTextField(
    value: String,
    onValueChange: (String) -> Unit,
    label: String,
    modifier: Modifier = Modifier,
    placeholder: String = "",
    helperText: String? = null,
    errorText: String? = null,
    singleLine: Boolean = true,
    imeAction: ImeAction = ImeAction.Done,
    onImeAction: () -> Unit = {}
) {
    val style = LocalUniStyle.current
    val minDp = style.surfacePhysics.minTouchTargetDp.coerceAtLeast(48).dp
    val fieldShape = RoundedCornerShape(style.surfacePhysics.cardRadiusDp.coerceAtLeast(0).dp)
    val baseBorder = style.surfacePhysics.borderStrokeDp.coerceAtLeast(1f).dp
    var focused by remember { mutableStateOf(false) }
    val isError = !errorText.isNullOrBlank()
    val borderWidth by animateDpAsState(
        targetValue = if (focused || isError) baseBorder + 1.dp else baseBorder,
        animationSpec = tween(style.motion.reducedMotionMs),
        label = "uniTextFieldBorderWidth"
    )
    val borderColor = when {
        isError -> style.colors.error
        focused -> style.colors.primary
        else -> style.colors.outline
    }

    Column(
        modifier = modifier
            .fillMaxWidth()
            .errorShake(trigger = if (isError) 1 else 0),
        verticalArrangement = Arrangement.spacedBy(4.dp)
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.labelMedium,
            fontWeight = FontWeight.SemiBold,
            color = if (isError) style.colors.error else MaterialTheme.colorScheme.onSurfaceVariant
        )
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .defaultMinSize(minHeight = minDp)
                .platformSurfaceEffect(tier = UniSurfaceTier.L1_CARD, shape = fieldShape, style = style)
                .border(borderWidth, borderColor, fieldShape)
                .padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceSm),
            contentAlignment = Alignment.CenterStart
        ) {
            if (value.isEmpty() && placeholder.isNotEmpty()) {
                Text(
                    text = placeholder,
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.7f)
                )
            }
            BasicTextField(
                value = value,
                onValueChange = onValueChange,
                modifier = Modifier
                    .fillMaxWidth()
                    .testTag("uni-text-field-input")
                    .onFocusChanged { focused = it.isFocused },
                singleLine = singleLine,
                textStyle = MaterialTheme.typography.bodyMedium.copy(
                    color = style.colors.onSurface
                ),
                cursorBrush = SolidColor(style.colors.primary),
                keyboardOptions = KeyboardOptions(imeAction = imeAction),
                keyboardActions = KeyboardActions(
                    onDone = { onImeAction() },
                    onSearch = { onImeAction() }
                )
            )
        }
        val supportMessage = if (isError) errorText else helperText
        if (!supportMessage.isNullOrBlank()) {
            Text(
                text = supportMessage,
                style = MaterialTheme.typography.bodySmall,
                color = if (isError) style.colors.error else MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

/**
 * Part 6.3 Token-bound Checkbox with 48dp accessible row target.
 */
@Composable
fun UniCheckbox(
    checked: Boolean,
    onCheckedChange: (Boolean) -> Unit,
    label: String,
    modifier: Modifier = Modifier,
    enabled: Boolean = true
) {
    val compactScale = LocalDensity.current.fontScale < 1.4f
    Row(
        modifier = modifier
            .fillMaxWidth()
            .defaultMinSize(minHeight = 48.dp)
            .clip(RoundedCornerShape(UniDimensions.RadiusMd))
            .toggleable(
                value = checked,
                enabled = enabled,
                role = Role.Checkbox,
                onValueChange = onCheckedChange
            )
            .padding(horizontal = UniDimensions.SpaceSm, vertical = UniDimensions.SpaceXs),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
    ) {
        Checkbox(
            checked = checked,
            onCheckedChange = null,
            enabled = enabled,
            colors = CheckboxDefaults.colors(
                checkedColor = MaterialTheme.colorScheme.primary,
                uncheckedColor = MaterialTheme.colorScheme.outline
            )
        )
        Text(
            text = label,
            modifier = Modifier.weight(1f, fill = false),
            style = MaterialTheme.typography.bodyMedium,
            color = if (enabled) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant,
            maxLines = if (compactScale) 1 else 3,
            softWrap = !compactScale,
            overflow = TextOverflow.Ellipsis
        )
    }
}

/**
 * Part 6.3 Token-bound Radio Button with 48dp accessible row target.
 */
@Composable
fun UniRadioButton(
    selected: Boolean,
    onClick: () -> Unit,
    label: String,
    modifier: Modifier = Modifier,
    enabled: Boolean = true
) {
    val compactScale = LocalDensity.current.fontScale < 1.4f
    Row(
        modifier = modifier
            .fillMaxWidth()
            .defaultMinSize(minHeight = 48.dp)
            .clip(RoundedCornerShape(UniDimensions.RadiusMd))
            .selectable(
                selected = selected,
                enabled = enabled,
                role = Role.RadioButton,
                onClick = onClick
            )
            .padding(horizontal = UniDimensions.SpaceSm, vertical = UniDimensions.SpaceXs),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
    ) {
        RadioButton(
            selected = selected,
            onClick = null,
            enabled = enabled,
            colors = RadioButtonDefaults.colors(
                selectedColor = MaterialTheme.colorScheme.primary,
                unselectedColor = MaterialTheme.colorScheme.outline
            )
        )
        Text(
            text = label,
            modifier = Modifier.weight(1f, fill = false),
            style = MaterialTheme.typography.bodyMedium,
            fontWeight = if (selected) FontWeight.SemiBold else FontWeight.Normal,
            color = if (enabled) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant,
            maxLines = if (compactScale) 1 else 3,
            softWrap = !compactScale,
            overflow = TextOverflow.Ellipsis
        )
    }
}

/**
 * Part 6.3 Token-bound Slider with live tabular readout.
 */
@Composable
fun UniSlider(
    value: Float,
    onValueChange: (Float) -> Unit,
    label: String,
    modifier: Modifier = Modifier,
    valueRange: ClosedFloatingPointRange<Float> = 0f..100f,
    formatValue: (Float) -> String = { "${it.toInt()}" }
) {
    Column(
        modifier = modifier
            .fillMaxWidth()
            .testTag("uni-slider"),
        verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs)
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text(
                text = label,
                style = MaterialTheme.typography.labelLarge,
                color = MaterialTheme.colorScheme.onSurface
            )
            Text(
                text = formatValue(value),
                style = MaterialTheme.typography.labelLarge.copy(fontFeatureSettings = "tnum"),
                fontWeight = FontWeight.Bold,
                color = MaterialTheme.colorScheme.primary
            )
        }
        Slider(
            value = value,
            onValueChange = onValueChange,
            valueRange = valueRange,
            colors = SliderDefaults.colors(
                thumbColor = MaterialTheme.colorScheme.primary,
                activeTrackColor = MaterialTheme.colorScheme.primary,
                inactiveTrackColor = MaterialTheme.colorScheme.outlineVariant
            )
        )
    }
}

/**
 * Part 6.2 Tactile 3x4 PIN Keypad with 48dp+ touch targets and haptic feedback.
 */
@Composable
fun UniPinKeypad(
    onDigit: (Char) -> Unit,
    onBackspace: () -> Unit,
    onClear: () -> Unit,
    modifier: Modifier = Modifier
) {
    val haptic = LocalHapticFeedback.current
    val semantic = UniTheme.semanticColors
    val rows = listOf(
        listOf("1", "2", "3"),
        listOf("4", "5", "6"),
        listOf("7", "8", "9"),
        listOf("CLR", "0", "DEL")
    )
    Column(
        modifier = modifier
            .fillMaxWidth()
            .testTag("uni-pin-keypad"),
        verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
    ) {
        rows.forEach { row ->
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
            ) {
                row.forEach { key ->
                    val isUtility = key == "CLR" || key == "DEL"
                    Surface(
                        modifier = Modifier
                            .weight(1f)
                            .defaultMinSize(minHeight = 52.dp)
                            .clip(RoundedCornerShape(UniDimensions.RadiusMd))
                            .testTag("pin-key-$key")
                            .clickable(role = Role.Button) {
                                haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                                when (key) {
                                    "CLR" -> onClear()
                                    "DEL" -> onBackspace()
                                    else -> onDigit(key.first())
                                }
                            },
                        shape = RoundedCornerShape(UniDimensions.RadiusMd),
                        color = if (isUtility) semantic.coralSoft else if (semantic.isDark) semantic.surfaceRaised else MaterialTheme.colorScheme.surface,
                        border = BorderStroke(1.dp, if (semantic.isDark) semantic.borderStrong else MaterialTheme.colorScheme.outlineVariant)
                    ) {
                        Box(contentAlignment = Alignment.Center) {
                            Text(
                                text = key,
                                style = MaterialTheme.typography.titleMedium.copy(fontFeatureSettings = "tnum"),
                                fontWeight = FontWeight.SemiBold,
                                color = if (isUtility) semantic.onCoralSoft else MaterialTheme.colorScheme.onSurface
                            )
                        }
                    }
                }
            }
        }
    }
}

/**
 * Part 6.2 Preset Date Range Selector using UniFilterChip.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun UniDateRangeSelector(
    ranges: List<String>,
    selectedRange: String,
    onSelectRange: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    FlowRow(
        modifier = modifier
            .fillMaxWidth()
            .testTag("uni-date-range-selector"),
        horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
        verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
    ) {
        ranges.forEach { range ->
            UniFilterChip(
                label = range,
                selected = range == selectedRange,
                onClick = { onSelectRange(range) }
            )
        }
    }
}
