package dev.uniforge.uniui.components

import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import dev.uniforge.uniui.tokens.LocalUniStyle
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.TextRange
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.TextFieldValue
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import dev.uniforge.uniui.tokens.UniDimensions
import dev.uniforge.uniui.tokens.UniMotion
import dev.uniforge.uniui.tokens.UniTheme

/**
 * Deterministic sanitizer for currency input text.
 * Keeps ASCII digits and at most one decimal separator with up to [maxFractionDigits] decimals.
 */
fun sanitizeCurrencyInput(raw: String, maxFractionDigits: Int = 2): String {
    val allowedDecimals = maxFractionDigits.coerceAtLeast(0)
    val builder = StringBuilder(raw.length)
    var seenDecimal = false
    var fractionCount = 0

    for (ch in raw) {
        when {
            ch in '0'..'9' -> {
                if (seenDecimal) {
                    if (fractionCount < allowedDecimals) {
                        builder.append(ch)
                        fractionCount++
                    }
                } else {
                    builder.append(ch)
                }
            }
            ch == '.' && allowedDecimals > 0 && !seenDecimal -> {
                if (builder.isEmpty()) {
                    builder.append('0')
                }
                builder.append('.')
                seenDecimal = true
            }
        }
    }
    return builder.toString()
}

/**
 * Part 6.2 Currency Input with tabular numbers (`tnum`), currency symbol prefix,
 * clean validation state, 48dp+ touch target, and deterministic input sanitization.
 */
@Composable
fun UniCurrencyInput(
    value: String,
    onValueChange: (String) -> Unit,
    label: String,
    modifier: Modifier = Modifier,
    currencySymbol: String = "₹",
    placeholder: String = "0.00",
    helperText: String? = null,
    errorText: String? = null,
    enabled: Boolean = true,
    maxFractionDigits: Int = 2,
    imeAction: ImeAction = ImeAction.Done,
    onImeAction: () -> Unit = {}
) {
    val semantic = UniTheme.semanticColors
    var focused by remember { mutableStateOf(false) }
    val isError = !errorText.isNullOrBlank()
    val borderWidth by animateDpAsState(
        targetValue = if (focused || isError) 2.dp else 1.dp,
        animationSpec = tween(UniMotion.ShortMs),
        label = "uniCurrencyInputBorderWidth"
    )
    val borderColor = when {
        !enabled -> MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f)
        isError -> semantic.rose
        focused -> MaterialTheme.colorScheme.primary
        else -> if (semantic.isDark) semantic.borderStrong else MaterialTheme.colorScheme.outlineVariant
    }

    Column(
        modifier = modifier
            .fillMaxWidth()
            .testTag("uni-currency-input")
            .errorShake(trigger = if (isError) 1 else 0),
        verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs)
    ) {
        Text(
            text = label,
            style = MaterialTheme.typography.labelMedium,
            fontWeight = FontWeight.SemiBold,
            color = when {
                isError -> semantic.rose
                !enabled -> MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.6f)
                else -> MaterialTheme.colorScheme.onSurfaceVariant
            }
        )
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .defaultMinSize(minHeight = 48.dp)
                .clip(RoundedCornerShape(UniDimensions.RadiusMd))
                .background(
                    if (semantic.isDark) semantic.surfaceRaised else MaterialTheme.colorScheme.surface
                )
                .border(borderWidth, borderColor, RoundedCornerShape(UniDimensions.RadiusMd))
                .padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceSm)
                .semantics(mergeDescendants = false) {
                    contentDescription = "$label in $currencySymbol"
                    if (!errorText.isNullOrBlank()) {
                        stateDescription = errorText
                    }
                },
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
        ) {
            Surface(
                shape = RoundedCornerShape(UniDimensions.RadiusXs),
                color = if (isError) semantic.roseSoft else semantic.coralSoft
            ) {
                Text(
                    text = currencySymbol,
                    modifier = Modifier.padding(horizontal = UniDimensions.SpaceSm, vertical = 2.dp),
                    style = MaterialTheme.typography.labelLarge.copy(fontFeatureSettings = "tnum"),
                    fontWeight = FontWeight.Bold,
                    color = if (isError) semantic.onRoseSoft else semantic.onCoralSoft
                )
            }
            Box(
                modifier = Modifier.weight(1f),
                contentAlignment = Alignment.CenterStart
            ) {
                if (value.isEmpty() && placeholder.isNotEmpty()) {
                    Text(
                        text = placeholder,
                        style = MaterialTheme.typography.titleMedium.copy(fontFeatureSettings = "tnum"),
                        color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.65f)
                    )
                }
                BasicTextField(
                    value = value,
                    onValueChange = { raw ->
                        val sanitized = sanitizeCurrencyInput(raw, maxFractionDigits)
                        if (sanitized != value) {
                            onValueChange(sanitized)
                        }
                    },
                    enabled = enabled,
                    singleLine = true,
                    modifier = Modifier
                        .fillMaxWidth()
                        .testTag("uni-currency-input-field")
                        .onFocusChanged { focused = it.isFocused },
                    textStyle = MaterialTheme.typography.titleMedium.copy(
                        fontFeatureSettings = "tnum",
                        fontWeight = FontWeight.SemiBold,
                        color = if (enabled) {
                            MaterialTheme.colorScheme.onSurface
                        } else {
                            MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.6f)
                        }
                    ),
                    cursorBrush = SolidColor(MaterialTheme.colorScheme.primary),
                    keyboardOptions = KeyboardOptions(
                        keyboardType = KeyboardType.Decimal,
                        imeAction = imeAction
                    ),
                    keyboardActions = KeyboardActions(onDone = { onImeAction() })
                )
            }
        }
        val supportMessage = if (isError) errorText else helperText
        if (!supportMessage.isNullOrBlank()) {
            Text(
                text = supportMessage,
                modifier = Modifier.testTag("uni-currency-input-support"),
                style = MaterialTheme.typography.bodySmall,
                color = if (isError) semantic.rose else MaterialTheme.colorScheme.onSurfaceVariant
            )
        }
    }
}

/**
 * Part 6.2 Segmented 4/6-digit OTP / PIN Input with accessible TalkBack semantics,
 * tabular digit alignment, and 48dp+ per-segment touch targets.
 */
@Composable
fun UniOtpPinInput(
    value: String,
    onValueChange: (String) -> Unit,
    modifier: Modifier = Modifier,
    length: Int = 6,
    label: String? = null,
    maskInput: Boolean = false,
    errorText: String? = null,
    enabled: Boolean = true,
    onComplete: ((String) -> Unit)? = null
) {
    val boxCount = length.coerceIn(4, 8)
    val sanitizedValue = value.filter { it in '0'..'9' }.take(boxCount)
    val semantic = UniTheme.semanticColors
    val focusRequester = remember { FocusRequester() }
    var focused by remember { mutableStateOf(false) }
    val isError = !errorText.isNullOrBlank()

    Column(
        modifier = modifier
            .fillMaxWidth()
            .testTag("uni-otp-pin-input")
            .errorShake(trigger = if (isError) 1 else 0),
        verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs)
    ) {
        if (!label.isNullOrBlank()) {
            Text(
                text = label,
                style = MaterialTheme.typography.labelMedium,
                fontWeight = FontWeight.SemiBold,
                color = if (isError) semantic.rose else MaterialTheme.colorScheme.onSurfaceVariant
            )
        }

        Box(
            modifier = Modifier
                .fillMaxWidth()
                .clickable(
                    enabled = enabled,
                    role = Role.Button
                ) {
                    focusRequester.requestFocus()
                }
                .semantics {
                    contentDescription = "${label ?: "Verification code"}, ${sanitizedValue.length} of $boxCount digits entered"
                    if (!errorText.isNullOrBlank()) {
                        stateDescription = errorText
                    }
                }
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(
                    if (boxCount > 4) UniDimensions.SpaceXs else UniDimensions.SpaceSm
                )
            ) {
                for (index in 0 until boxCount) {
                    val charAtSlot = sanitizedValue.getOrNull(index)
                    val isCurrentSlot = focused && index == sanitizedValue.length.coerceAtMost(boxCount - 1)
                    val slotBorderColor = when {
                        !enabled -> MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f)
                        isError -> semantic.rose
                        isCurrentSlot -> MaterialTheme.colorScheme.primary
                        charAtSlot != null -> MaterialTheme.colorScheme.primary.copy(alpha = 0.55f)
                        else -> if (semantic.isDark) semantic.borderStrong else MaterialTheme.colorScheme.outlineVariant
                    }
                    val slotBorderWidth = if (isCurrentSlot || isError) 2.dp else 1.dp

                    Surface(
                        modifier = Modifier
                            .weight(1f)
                            .defaultMinSize(minWidth = 48.dp, minHeight = 52.dp)
                            .testTag("uni-otp-box-$index"),
                        shape = RoundedCornerShape(UniDimensions.RadiusMd),
                        color = if (semantic.isDark) semantic.surfaceRaised else MaterialTheme.colorScheme.surface,
                        border = BorderStroke(slotBorderWidth, slotBorderColor)
                    ) {
                        Box(contentAlignment = Alignment.Center) {
                            val displayText = when {
                                charAtSlot == null -> ""
                                maskInput -> "•"
                                else -> charAtSlot.toString()
                            }
                            Text(
                                text = displayText,
                                style = MaterialTheme.typography.titleLarge.copy(fontFeatureSettings = "tnum"),
                                fontWeight = FontWeight.Bold,
                                textAlign = TextAlign.Center,
                                color = if (enabled) {
                                    MaterialTheme.colorScheme.onSurface
                                } else {
                                    MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.6f)
                                }
                            )
                        }
                    }
                }
            }

            BasicTextField(
                value = TextFieldValue(
                    text = sanitizedValue,
                    selection = TextRange(sanitizedValue.length)
                ),
                onValueChange = { fieldValue ->
                    val next = fieldValue.text.filter { it in '0'..'9' }.take(boxCount)
                    if (next != sanitizedValue) {
                        onValueChange(next)
                        if (next.length == boxCount) {
                            onComplete?.invoke(next)
                        }
                    }
                },
                enabled = enabled,
                singleLine = true,
                modifier = Modifier
                    .matchParentSize()
                    .alpha(0.01f)
                    .focusRequester(focusRequester)
                    .testTag("uni-otp-pin-field")
                    .onFocusChanged { focused = it.isFocused },
                keyboardOptions = KeyboardOptions(
                    keyboardType = if (maskInput) KeyboardType.NumberPassword else KeyboardType.Number,
                    imeAction = ImeAction.Done
                )
            )
        }

        if (!errorText.isNullOrBlank()) {
            Text(
                text = errorText,
                modifier = Modifier.testTag("uni-otp-pin-error"),
                style = MaterialTheme.typography.bodySmall,
                color = semantic.rose
            )
        }
    }
}

@Immutable
data class UniBulkAction(
    val id: String,
    val label: String,
    val destructive: Boolean = false,
    val enabled: Boolean = true
)

/**
 * Part 7.3 Bulk Action Toolbar with tabular selection count, clear control,
 * and accessible 48dp+ action buttons that wrap cleanly at large font scales.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun UniBulkActionToolbar(
    selectedCount: Int,
    actions: List<UniBulkAction>,
    onActionClick: (UniBulkAction) -> Unit,
    onClearSelection: () -> Unit,
    modifier: Modifier = Modifier,
    selectionLabel: String = if (selectedCount == 1) "$selectedCount item selected" else "$selectedCount items selected",
    clearLabel: String = "Clear"
) {
    val style = LocalUniStyle.current
    val semantic = UniTheme.semanticColors
    val compactScale = LocalDensity.current.fontScale < 1.4f

    Surface(
        modifier = modifier
            .fillMaxWidth()
            .testTag("uni-bulk-action-toolbar")
            .semantics {
                liveRegion = LiveRegionMode.Polite
            },
        shape = RoundedCornerShape(style.surfacePhysics.cardRadiusDp.coerceAtLeast(0).dp),
        color = style.colors.surfaceContainer,
        contentColor = style.colors.onSurface,
        border = BorderStroke(
            width = 1.dp,
            color = style.colors.outline
        )
    ) {
        Column(
            modifier = Modifier.padding(UniDimensions.SpaceMd),
            verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Row(
                    modifier = Modifier.weight(1f),
                    horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Surface(
                        shape = RoundedCornerShape(UniDimensions.RadiusXs),
                        color = MaterialTheme.colorScheme.primary
                    ) {
                        Text(
                            text = selectedCount.toString(),
                            modifier = Modifier.padding(horizontal = UniDimensions.SpaceSm, vertical = 2.dp),
                            style = MaterialTheme.typography.labelLarge.copy(fontFeatureSettings = "tnum"),
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.onPrimary
                        )
                    }
                    Text(
                        text = selectionLabel,
                        style = MaterialTheme.typography.titleSmall.copy(fontFeatureSettings = "tnum"),
                        fontWeight = FontWeight.SemiBold,
                        color = if (semantic.isDark) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSecondaryContainer,
                        maxLines = if (compactScale) 1 else 2,
                        overflow = TextOverflow.Ellipsis
                    )
                }

                UniActionButton(
                    label = clearLabel,
                    onClick = onClearSelection,
                    variant = UniActionVariant.Tertiary,
                    modifier = Modifier
                        .defaultMinSize(minWidth = 48.dp, minHeight = 48.dp)
                        .testTag("uni-bulk-clear")
                )
            }

            if (actions.isNotEmpty()) {
                FlowRow(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                    verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
                ) {
                    actions.forEach { action ->
                        UniActionButton(
                            label = action.label,
                            onClick = { onActionClick(action) },
                            enabled = action.enabled,
                            variant = if (action.destructive) {
                                UniActionVariant.Destructive
                            } else {
                                UniActionVariant.Primary
                            },
                            modifier = Modifier
                                .defaultMinSize(minHeight = 48.dp)
                                .testTag("uni-bulk-action-${action.id}")
                        )
                    }
                }
            }
        }
    }
}

/**
 * Part 10/11 Offline Sync Conflict inline banner with side-by-side (or stacked at large font scales)
 * local vs server summaries and 48dp+ resolution actions.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun UniSyncConflictBanner(
    title: String,
    description: String,
    localSummary: String,
    serverSummary: String,
    onKeepLocal: () -> Unit,
    onUseServer: () -> Unit,
    modifier: Modifier = Modifier,
    keepLocalLabel: String = "Keep Local",
    useServerLabel: String = "Use Server",
    resolving: Boolean = false
) {
    val semantic = UniTheme.semanticColors
    val compactScale = LocalDensity.current.fontScale < 1.4f

    Surface(
        modifier = modifier
            .fillMaxWidth()
            .testTag("uni-sync-conflict-banner")
            .semantics {
                liveRegion = LiveRegionMode.Polite
                contentDescription = "Sync conflict: $title. $description"
            },
        shape = RoundedCornerShape(UniDimensions.RadiusLg),
        color = semantic.amberSoft,
        border = BorderStroke(1.dp, semantic.warning.copy(alpha = 0.45f))
    ) {
        Column(
            modifier = Modifier.padding(UniDimensions.SpaceLg),
            verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Surface(
                    shape = RoundedCornerShape(UniDimensions.RadiusXs),
                    color = semantic.warning
                ) {
                    Text(
                        text = "Sync Conflict",
                        modifier = Modifier.padding(horizontal = UniDimensions.SpaceSm, vertical = 2.dp),
                        style = MaterialTheme.typography.labelSmall,
                        fontWeight = FontWeight.Bold,
                        color = semantic.onWarning
                    )
                }
                Text(
                    text = title,
                    modifier = Modifier.weight(1f),
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.Bold,
                    color = semantic.onAmberSoft,
                    maxLines = if (compactScale) 2 else 4,
                    overflow = TextOverflow.Ellipsis
                )
            }

            Text(
                text = description,
                style = MaterialTheme.typography.bodySmall,
                color = semantic.onAmberSoft.copy(alpha = 0.9f)
            )

            if (compactScale) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
                ) {
                    SyncVersionSummaryCard(
                        heading = "Local Draft",
                        summary = localSummary,
                        modifier = Modifier
                            .weight(1f)
                            .testTag("uni-sync-local-summary")
                    )
                    SyncVersionSummaryCard(
                        heading = "Server Copy",
                        summary = serverSummary,
                        modifier = Modifier
                            .weight(1f)
                            .testTag("uni-sync-server-summary")
                    )
                }
            } else {
                Column(verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)) {
                    SyncVersionSummaryCard(
                        heading = "Local Draft",
                        summary = localSummary,
                        modifier = Modifier
                            .fillMaxWidth()
                            .testTag("uni-sync-local-summary")
                    )
                    SyncVersionSummaryCard(
                        heading = "Server Copy",
                        summary = serverSummary,
                        modifier = Modifier
                            .fillMaxWidth()
                            .testTag("uni-sync-server-summary")
                    )
                }
            }

            FlowRow(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
            ) {
                UniActionButton(
                    label = keepLocalLabel,
                    onClick = onKeepLocal,
                    enabled = !resolving,
                    loading = resolving,
                    variant = UniActionVariant.Primary,
                    modifier = Modifier
                        .heightIn(min = 48.dp)
                        .testTag("uni-sync-keep-local")
                )
                UniActionButton(
                    label = useServerLabel,
                    onClick = onUseServer,
                    enabled = !resolving,
                    variant = UniActionVariant.Secondary,
                    modifier = Modifier
                        .heightIn(min = 48.dp)
                        .testTag("uni-sync-use-server")
                )
            }
        }
    }
}

@Composable
private fun SyncVersionSummaryCard(
    heading: String,
    summary: String,
    modifier: Modifier = Modifier
) {
    val semantic = UniTheme.semanticColors
    Surface(
        modifier = modifier.semantics(mergeDescendants = true) {},
        shape = RoundedCornerShape(UniDimensions.RadiusMd),
        color = if (semantic.isDark) semantic.surfaceRaised else MaterialTheme.colorScheme.surface,
        border = BorderStroke(
            width = 1.dp,
            color = if (semantic.isDark) semantic.borderStrong else MaterialTheme.colorScheme.outlineVariant
        )
    ) {
        Column(
            modifier = Modifier.padding(UniDimensions.SpaceSm),
            verticalArrangement = Arrangement.spacedBy(2.dp)
        ) {
            Text(
                text = heading,
                style = MaterialTheme.typography.labelSmall,
                fontWeight = FontWeight.SemiBold,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            Text(
                text = summary,
                style = MaterialTheme.typography.bodySmall.copy(fontFeatureSettings = "tnum"),
                fontWeight = FontWeight.Medium,
                color = MaterialTheme.colorScheme.onSurface
            )
        }
    }
}
