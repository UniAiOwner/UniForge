package dev.uniforge.uniui.shell

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import dev.uniforge.uniui.components.UniOrb
import dev.uniforge.uniui.components.UniOrbState
import dev.uniforge.uniui.tokens.LocalUniStyle
import dev.uniforge.uniui.tokens.UniDimensions

enum class UniIntentMode {
    Ask,
    Analyse,
    Plan,
}

/**
 * UniUI 2.0 Shell-level responsive Intent Dock (`UniCortexIntentDock`).
 * Expanded (>= 1200dp) renders a persistent right dock with Ask|Analyse|Plan, `UniOrb`,
 * Hinglish prompt chips, and L0-L3 level footer; Compact (< 1200dp) renders a floating capsule.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun UniCortexIntentDock(
    mode: UniIntentMode,
    onModeChange: (UniIntentMode) -> Unit,
    orbState: UniOrbState,
    experienceLevel: String,
    prompts: List<String>,
    onPromptClick: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    val style = LocalUniStyle.current
    val shape = RoundedCornerShape(style.surfacePhysics.cardRadiusDp.coerceAtLeast(0).dp)

    BoxWithConstraints(modifier = modifier.fillMaxWidth()) {
        val isExpanded = maxWidth >= 1200.dp
        if (isExpanded) {
            Surface(
                modifier = Modifier
                    .widthIn(min = 320.dp, max = 380.dp)
                    .testTag("uni-cortex-intent-dock-expanded"),
                shape = shape,
                color = style.colors.surface,
                contentColor = style.colors.onSurface,
                border = BorderStroke(1.dp, style.colors.outline),
            ) {
                Column(
                    modifier = Modifier.padding(UniDimensions.SpaceLg),
                    verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd),
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text("UniCortex", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                        Row(horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs)) {
                            UniIntentMode.entries.forEach { tab ->
                                val selected = tab == mode
                                Surface(
                                    modifier = Modifier
                                        .defaultMinSize(minHeight = 48.dp)
                                        .clickable(role = Role.Tab) { onModeChange(tab) },
                                    shape = RoundedCornerShape(999.dp),
                                    color = if (selected) style.colors.primary else style.colors.surfaceContainer,
                                    contentColor = if (selected) style.colors.onPrimary else style.colors.onSurface,
                                ) {
                                    Text(
                                        text = tab.name,
                                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                                        style = MaterialTheme.typography.labelMedium,
                                    )
                                }
                            }
                        }
                    }

                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.Center,
                    ) {
                        UniOrb(state = orbState, size = 72.dp)
                    }

                    FlowRow(
                        horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs),
                        verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs),
                    ) {
                        prompts.forEach { chip ->
                            Surface(
                                modifier = Modifier
                                    .defaultMinSize(minHeight = 48.dp)
                                    .clickable(role = Role.Button) { onPromptClick(chip) },
                                shape = RoundedCornerShape(12.dp),
                                color = style.colors.surfaceContainer,
                                contentColor = style.colors.onSurface,
                                border = BorderStroke(1.dp, style.colors.outline),
                            ) {
                                Text(
                                    text = chip,
                                    modifier = Modifier.padding(horizontal = 12.dp, vertical = 10.dp),
                                    style = MaterialTheme.typography.bodySmall,
                                )
                            }
                        }
                    }

                    Text(
                        text = "Experience Level: $experienceLevel",
                        style = MaterialTheme.typography.labelSmall,
                        color = style.colors.onSurface.copy(alpha = 0.72f),
                    )
                }
            }
        } else {
            Surface(
                modifier = Modifier
                    .fillMaxWidth()
                    .testTag("uni-cortex-intent-dock-compact"),
                shape = RoundedCornerShape(999.dp),
                color = style.colors.surface,
                contentColor = style.colors.onSurface,
                border = BorderStroke(1.dp, style.colors.outline),
            ) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceXs),
                    horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    UniOrb(state = orbState, size = 40.dp)
                    Text(
                        text = prompts.firstOrNull() ?: "Ask UniCortex...",
                        modifier = Modifier
                            .weight(1f)
                            .defaultMinSize(minHeight = 48.dp)
                            .clickable(role = Role.Button) {
                                prompts.firstOrNull()?.let(onPromptClick)
                            },
                        style = MaterialTheme.typography.bodyMedium,
                    )
                    Text(
                        text = experienceLevel,
                        style = MaterialTheme.typography.labelMedium,
                        color = style.colors.primary,
                    )
                }
            }
        }
    }
}
