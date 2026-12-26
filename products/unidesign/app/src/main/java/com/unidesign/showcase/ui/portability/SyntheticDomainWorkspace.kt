package com.unidesign.showcase.ui.portability

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import com.unidesign.showcase.ui.UniWindowClass
import com.unidesign.showcase.ui.UniversalAppShell
import com.unidesign.showcase.ui.UniversalNavigationItem
import com.unidesign.showcase.ui.components.UniActionButton
import com.unidesign.showcase.ui.components.UniAttentionItem
import com.unidesign.showcase.ui.components.UniDataRow
import com.unidesign.showcase.ui.components.UniPanel
import com.unidesign.showcase.ui.theme.UniDimensions

/** Synthetic learning-operations specimen for P2.8. No real domain or product is connected. */
@Composable
fun SyntheticDomainWorkspace(
    windowClass: UniWindowClass,
    selectedDestinationId: String,
    onDestinationSelected: (String) -> Unit,
    onExit: () -> Unit,
    modifier: Modifier = Modifier
) {
    val navigation = listOf(
        UniversalNavigationItem("overview", "Overview", "⌂"),
        UniversalNavigationItem("cohorts", "Cohorts", "◉"),
        UniversalNavigationItem("reviews", "Reviews", "✓"),
        UniversalNavigationItem("library", "Learning library", "▤")
    )
    UniversalAppShell(
        windowClass = windowClass,
        navigationItems = navigation,
        selectedDestinationId = selectedDestinationId,
        onDestinationSelected = onDestinationSelected,
        modifier = modifier,
        header = {
            Column(Modifier.fillMaxWidth().padding(bottom = UniDimensions.SpaceMd)) {
                Text("Learning operations", style = MaterialTheme.typography.titleLarge)
                Text("Synthetic workspace · no connected domain data", style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant)
                UniActionButton("Back to UniDesign", onClick = onExit)
            }
        }
    ) {
        Column(
            Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(UniDimensions.SpaceMd)
                .testTag("synthetic-domain-content"),
            verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceLg)
        ) {
            Text("Learning review", style = MaterialTheme.typography.headlineSmall)
            UniPanel(title = "Review queue", supportingText = "Illustrative records for shell reuse") {
                UniAttentionItem(
                    title = "Two learning plans need review",
                    detail = "A facilitator has submitted changes for a human review.",
                    severity = "Review"
                )
                UniDataRow(
                    title = "Foundations cohort",
                    supportingText = "Synthetic cohort · 12 participants",
                    value = "4 of 5 steps",
                    status = "In progress"
                )
                UniDataRow(
                    title = "Accessibility review",
                    supportingText = "Synthetic checklist · owner review pending",
                    value = "Due today",
                    status = "Needs review"
                )
            }
            UniPanel(title = "Shared foundation proof", supportingText = "Only content and navigation are domain-configured") {
                Text(
                    "This specimen uses the same UniDesign shell, tokens, panel, attention item and data row as the Business Space showcase.",
                    style = MaterialTheme.typography.bodyMedium
                )
            }
        }
    }
}
