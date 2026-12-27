package com.unidesign.showcase.ui.adaptation

import dev.uniforge.uniui.runtime.adaptation.*

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.sizeIn
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import dev.uniforge.uniui.components.UniActionButton
import dev.uniforge.uniui.components.UniActionVariant
import dev.uniforge.uniui.components.UniPanel
import dev.uniforge.uniui.components.UniStatusBadge
import dev.uniforge.uniui.components.UniSemanticTone
import dev.uniforge.uniui.runtime.adaptation.AdaptationState
import dev.uniforge.uniui.runtime.adaptation.ProposalStatus
import dev.uniforge.uniui.tokens.UniDimensions

/**
 * Presentation-only controls for the deterministic P2.5 adaptation demo.
 * State transitions and policy decisions stay with the caller/reducer.
 */
@Composable
fun ExperienceAdaptationPanel(
    state: AdaptationState,
    onAccept: () -> Unit,
    onDismiss: () -> Unit,
    onReject: () -> Unit,
    onPinChange: (Boolean) -> Unit,
    onRevert: () -> Unit,
    onSuggestL0: () -> Unit,
    onSuggestL1: () -> Unit,
    onSuggestL2Focus: () -> Unit,
    onSuggestL2Review: () -> Unit,
    onUpdateDraft: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    UniPanel(
        title = "Experience adaptation",
        supportingText = "Local presentation proposal · host state stays unchanged",
        modifier = modifier.fillMaxWidth()
    ) {
        Column(verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)) {
            Text(
                "Current: ${state.arrangement.name} · ${state.level.name}",
                style = MaterialTheme.typography.titleSmall,
                modifier = Modifier.semantics {
                    contentDescription = "Current arrangement ${state.arrangement.name}, experience level ${state.level.name}"
                }
            )
            Text(
                "Task: ${state.continuity.taskReference} · Selected: ${state.continuity.selectedItemId ?: "None"} · " +
                    "Progress: ${(state.continuity.progress * 100).toInt()}%",
                style = MaterialTheme.typography.bodyMedium
            )
            OutlinedTextField(
                value = state.continuity.draft,
                onValueChange = onUpdateDraft,
                modifier = Modifier.fillMaxWidth(),
                label = { Text("Task draft") },
                supportingText = { Text("Saved with this local presentation state") },
                minLines = 2,
                maxLines = 5
            )
            Text("Scroll position: ${state.continuity.scrollPosition}", style = MaterialTheme.typography.bodySmall)
            Text("Critical input active: ${if (state.continuity.criticalInputActive) "Yes" else "No"}",
                style = MaterialTheme.typography.bodySmall)

            val proposal = state.proposal
            if (proposal == null) {
                UniStatusBadge("No pending proposal", tone = UniSemanticTone.Neutral)
            } else {
                UniStatusBadge(
                    "Preview status: ${state.proposalStatus?.name ?: "Unknown"}",
                    tone = when (state.proposalStatus) {
                        ProposalStatus.Accepted, ProposalStatus.Reverted -> UniSemanticTone.Success
                        ProposalStatus.Stale, ProposalStatus.Rejected -> UniSemanticTone.Warning
                        else -> UniSemanticTone.Info
                    }
                )
                when (state.proposalStatus) {
                    ProposalStatus.Dismissed -> Text("Status: Dismissed. The arrangement was not applied.", style = MaterialTheme.typography.bodySmall)
                    ProposalStatus.Rejected -> Text("Status: Rejected. The arrangement was not applied.", style = MaterialTheme.typography.bodySmall)
                    ProposalStatus.Stale -> Text("Status: Stale. Review a fresh proposal before accepting.", style = MaterialTheme.typography.bodySmall)
                    else -> Unit
                }
                Text("Proposed ${proposal.level.name} arrangement: ${proposal.target.name}",
                    style = MaterialTheme.typography.titleSmall)
                Text(proposal.reason, style = MaterialTheme.typography.bodyMedium)
                Text("Evidence: ${proposal.evidence}", style = MaterialTheme.typography.bodySmall)
                Text("Confidence: ${(proposal.confidence * 100).toInt()}%",
                    style = MaterialTheme.typography.bodySmall)
                if (!state.explanation.isNullOrBlank()) {
                    Text("Why this was suggested: ${state.explanation}", style = MaterialTheme.typography.bodySmall)
                }
            }

            Text("Deterministic examples", style = MaterialTheme.typography.titleSmall)
            ActionRows(
                labels = listOf("L0 · Stable suggestion", "L1 · Highlight only", "L2 · Focus preview", "L2 · Review preview"),
                actions = listOf(onSuggestL0, onSuggestL1, onSuggestL2Focus, onSuggestL2Review)
            )
            ActionRows(
                labels = listOf("Accept preview", "Dismiss", "Reject"),
                actions = listOf(onAccept, onDismiss, onReject),
                enabled = proposal != null && state.proposalStatus == ProposalStatus.Proposed
            )
            ActionRows(
                labels = listOf(if (state.pinned) "Unpin layout" else "Pin layout", "Revert layout"),
                actions = listOf({ onPinChange(!state.pinned) }, onRevert),
                enabled = listOf(true, state.previousArrangement != null)
            )
            Text("L3 Composed is future-only and cannot be activated here.",
                style = MaterialTheme.typography.bodySmall,
                modifier = Modifier.padding(top = UniDimensions.SpaceXs))
        }
    }
}

@Composable
private fun ActionRows(
    labels: List<String>,
    actions: List<() -> Unit>,
    enabled: Boolean = true
) {
    ActionRows(labels, actions, List(labels.size) { enabled })
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun ActionRows(
    labels: List<String>,
    actions: List<() -> Unit>,
    enabled: List<Boolean>
) {
    FlowRow(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
        verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
    ) {
        labels.indices.forEach { index ->
            UniActionButton(
                label = labels[index],
                onClick = actions[index],
                modifier = Modifier.sizeIn(minHeight = 48.dp),
                enabled = enabled[index],
                variant = if (index == 0) UniActionVariant.Secondary else UniActionVariant.Tertiary
            )
        }
    }
}
