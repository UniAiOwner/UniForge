package com.unidesign.showcase.runtime

import androidx.compose.foundation.layout.Arrangement as LayoutArrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import com.unidesign.showcase.ui.adaptation.Arrangement
import com.unidesign.showcase.ui.adaptation.ExperienceLevel
import com.unidesign.showcase.ui.components.UniPanel
import com.unidesign.showcase.ui.components.UniPanelVariant
import com.unidesign.showcase.ui.components.UniSemanticTone
import com.unidesign.showcase.ui.components.UniStatusBadge
import com.unidesign.showcase.ui.theme.UniDimensions

/**
 * Declarative presentation plan produced from admitted [NormalizedOperation]s.
 * Contains only presentation-layer metadata and never mutates host domain state.
 */
data class RenderPlan(
    val arrangement: Arrangement,
    val level: ExperienceLevel,
    val prioritizedRecordIds: List<String> = emptyList(),
    val componentVariants: Map<String, String> = emptyMap(),
    val annotations: Map<String, String> = emptyMap(),
    val expandedRecordIds: Set<String> = emptySet()
)

/**
 * Pure P4.5 mapper that translates admitted [NormalizedOperation]s into a declarative [RenderPlan].
 * Rejects unsupported, non-reversible, or malformed operation parameters and fails closed cleanly.
 */
fun buildRenderPlan(
    targetLevel: ExperienceLevel,
    targetArrangement: Arrangement,
    ops: List<NormalizedOperation>
): Result<RenderPlan> {
    val prioritized = mutableListOf<Pair<Int, String>>()
    val variants = linkedMapOf<String, String>()
    val annotations = linkedMapOf<String, String>()
    val expanded = linkedSetOf<String>()

    for (op in ops) {
        if (op.operationId.isBlank()) {
            return Result.failure(IllegalArgumentException("Operation id must not be blank"))
        }
        if (op.targetComponentId.isBlank()) {
            return Result.failure(IllegalArgumentException("Target component id must not be blank for '${op.operationId}'"))
        }
        if (op.targetRecordId.isBlank()) {
            return Result.failure(IllegalArgumentException("Target record id must not be blank for '${op.operationId}'"))
        }
        if (!op.reversible) {
            return Result.failure(IllegalArgumentException("Non-reversible operation '${op.operationId}' is not permitted"))
        }
        if (op.variant != null && op.variant.isBlank()) {
            return Result.failure(IllegalArgumentException("Blank variant is not permitted for '${op.operationId}'"))
        }

        when (op.opType) {
            OperationType.PRIORITIZE -> {
                val rank = op.priorityRank
                    ?: return Result.failure(
                        IllegalArgumentException("PRIORITIZE operation '${op.operationId}' requires priorityRank")
                    )
                if (rank < 0) {
                    return Result.failure(
                        IllegalArgumentException("PRIORITIZE operation '${op.operationId}' has negative priorityRank: $rank")
                    )
                }
                prioritized.add(rank to op.targetRecordId)
                if (op.variant != null) {
                    variants[op.targetComponentId] = op.variant
                }
            }

            OperationType.VARIANT,
            OperationType.DENSITY -> {
                val variantValue = op.variant
                    ?: return Result.failure(
                        IllegalArgumentException("${op.opType.name} operation '${op.operationId}' requires non-blank variant")
                    )
                variants[op.targetComponentId] = variantValue
            }

            OperationType.ANNOTATE -> {
                val text = op.annotationText
                if (text.isNullOrBlank()) {
                    return Result.failure(
                        IllegalArgumentException("ANNOTATE operation '${op.operationId}' requires non-blank annotationText")
                    )
                }
                annotations[op.targetRecordId] = text
            }

            OperationType.EXPAND -> {
                if (op.expanded == false) {
                    return Result.failure(
                        IllegalArgumentException("EXPAND operation '${op.operationId}' cannot specify expanded=false")
                    )
                }
                expanded.add(op.targetRecordId)
            }

            OperationType.COLLAPSE -> {
                if (op.expanded == true) {
                    return Result.failure(
                        IllegalArgumentException("COLLAPSE operation '${op.operationId}' cannot specify expanded=true")
                    )
                }
                expanded.remove(op.targetRecordId)
            }

            OperationType.GROUP -> {
                val groupKey = op.groupKey
                if (groupKey.isNullOrBlank()) {
                    return Result.failure(
                        IllegalArgumentException("GROUP operation '${op.operationId}' requires non-blank groupKey")
                    )
                }
                annotations["group:${op.targetRecordId}"] = groupKey
            }
        }
    }

    val sortedPrioritizedIds = prioritized
        .sortedBy { it.first }
        .map { it.second }
        .distinct()

    val effectiveArrangement = if (targetLevel == ExperienceLevel.L0) {
        Arrangement.Workbench
    } else {
        targetArrangement
    }

    return Result.success(
        RenderPlan(
            arrangement = effectiveArrangement,
            level = targetLevel,
            prioritizedRecordIds = sortedPrioritizedIds,
            componentVariants = variants.toMap(),
            annotations = annotations.toMap(),
            expandedRecordIds = expanded.toSet()
        )
    )
}

/**
 * P4.5 fail-closed Compose surface boundary.
 * Renders [fallbackL0] whenever [renderPlan] is null or at [ExperienceLevel.L0],
 * and renders [adaptiveContent] otherwise.
 */
@Composable
fun SafeAdaptiveSurface(
    renderPlan: RenderPlan?,
    fallbackL0: @Composable () -> Unit,
    adaptiveContent: @Composable (RenderPlan) -> Unit
) {
    if (renderPlan == null || renderPlan.level == ExperienceLevel.L0) {
        fallbackL0()
    } else {
        adaptiveContent(renderPlan)
    }
}

/**
 * Real component-level Compose renderer (P4.5) mapping an admitted [RenderPlan]
 * onto registered [UniPanel] and [UniStatusBadge] components while failing closed to [fallbackL0].
 */
@Composable
fun SafeAdaptiveComponentRenderer(
    renderPlan: RenderPlan?,
    fallbackL0: @Composable () -> Unit,
    recordTitle: (String) -> String = { it }
) {
    SafeAdaptiveSurface(
        renderPlan = renderPlan,
        fallbackL0 = fallbackL0
    ) { plan ->
        val panelVariant = when (plan.componentVariants["UniPanel"]) {
            "Elevated" -> UniPanelVariant.Elevated
            "Contextual" -> UniPanelVariant.Contextual
            else -> UniPanelVariant.Standard
        }
        Column(verticalArrangement = LayoutArrangement.spacedBy(UniDimensions.SpaceSm)) {
            plan.prioritizedRecordIds.forEach { recId ->
                UniPanel(
                    title = recordTitle(recId),
                    variant = panelVariant,
                    supportingText = "Arrangement: ${plan.arrangement.name}"
                ) {
                    val note = plan.annotations[recId]
                    if (note != null) {
                        UniStatusBadge(label = note, tone = UniSemanticTone.Info)
                    } else {
                        Text(plan.arrangement.name)
                    }
                }
            }
            plan.annotations.forEach { (recId, note) ->
                if (recId !in plan.prioritizedRecordIds) {
                    UniStatusBadge(label = "${recordTitle(recId)}: $note", tone = UniSemanticTone.Warning)
                }
            }
        }
    }
}
