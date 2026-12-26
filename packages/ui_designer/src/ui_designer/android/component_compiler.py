"""WS-06: Reusable Jetpack Compose Component Compiler."""

from __future__ import annotations

from typing import List, Tuple

from ui_designer.android.ir import AndroidComponentIR
from ui_designer.android.validation import check_unique_normalized_names
from ui_designer.core.intelligence_models import ComponentSpec


class ComponentCompiler:
    """Compiles P3 ComponentSpecs into stateless, accessible Jetpack Compose components."""

    def build_ir(self, specs: List[ComponentSpec]) -> List[AndroidComponentIR]:
        name_map = check_unique_normalized_names([s.component_id for s in specs])
        return [
            AndroidComponentIR(
                component_id=s.component_id,
                kotlin_name=name_map[s.component_id],
                component_type=s.component_type,
                variants=list(s.variants),
                states=list(s.states),
                min_touch_target_dp=max(48, int(s.min_touch_target_dp)),
            )
            for s in specs
        ]

    def emit_files(self, package_name: str, components: List[AndroidComponentIR]) -> Tuple[Tuple[str, str], ...]:
        """Emit deterministic `<KotlinName>.kt` component files."""
        comp_pkg = f"{package_name}.components"
        design_pkg = f"{package_name}.design"
        out: List[Tuple[str, str]] = []

        for comp in components:
            min_dp = max(48, comp.min_touch_target_dp)
            if comp.component_id == "primary_button":
                src = self._emit_primary_button(comp_pkg, min_dp)
            elif comp.component_id == "text_input":
                src = self._emit_text_input(comp_pkg, min_dp)
            elif comp.component_id == "summary_card":
                src = self._emit_summary_card(comp_pkg, design_pkg)
            elif comp.component_id == "nav_destination_bar":
                src = self._emit_nav_bar(comp_pkg, min_dp)
            elif comp.component_id == "search_field":
                src = self._emit_search_field(comp_pkg, min_dp)
            elif comp.component_id == "entity_list_item":
                src = self._emit_entity_list_item(comp_pkg, design_pkg)
            elif comp.component_id == "state_feedback_views":
                src = self._emit_state_feedback_views(comp_pkg, design_pkg, min_dp)
            else:
                src = self._emit_generic_component(comp_pkg, comp.kotlin_name, min_dp)
            out.append((f"components/{comp.kotlin_name}.kt", src))
        return tuple(out)

    def _emit_primary_button(self, pkg: str, min_dp: int) -> str:
        return "\n".join(
            [
                f"package {pkg}",
                "",
                "import androidx.compose.foundation.layout.defaultMinSize",
                "import androidx.compose.material3.Button",
                "import androidx.compose.material3.FilledTonalButton",
                "import androidx.compose.material3.Text",
                "import androidx.compose.runtime.Composable",
                "import androidx.compose.ui.Modifier",
                "import androidx.compose.ui.semantics.contentDescription",
                "import androidx.compose.ui.semantics.semantics",
                "import androidx.compose.ui.text.style.TextOverflow",
                "import androidx.compose.ui.unit.dp",
                "",
                "enum class PrimaryButtonVariant { FILLED, TONAL }",
                "",
                "@Composable",
                "fun PrimaryButton(",
                "    label: String,",
                "    onClick: () -> Unit,",
                "    modifier: Modifier = Modifier,",
                "    enabled: Boolean = true,",
                "    variant: PrimaryButtonVariant = PrimaryButtonVariant.FILLED,",
                "    accessibilityLabel: String = label,",
                ") {",
                f"    val sized = modifier.defaultMinSize(minWidth = {min_dp}.dp, minHeight = {min_dp}.dp)",
                "        .semantics { contentDescription = accessibilityLabel }",
                "    when (variant) {",
                "        PrimaryButtonVariant.FILLED -> Button(onClick = onClick, enabled = enabled, modifier = sized) {",
                "            Text(text = label, maxLines = 1, overflow = TextOverflow.Ellipsis)",
                "        }",
                "        PrimaryButtonVariant.TONAL -> FilledTonalButton(onClick = onClick, enabled = enabled, modifier = sized) {",
                "            Text(text = label, maxLines = 1, overflow = TextOverflow.Ellipsis)",
                "        }",
                "    }",
                "}",
                "",
            ]
        )

    def _emit_text_input(self, pkg: str, min_dp: int) -> str:
        return "\n".join(
            [
                f"package {pkg}",
                "",
                "import androidx.compose.foundation.layout.defaultMinSize",
                "import androidx.compose.foundation.layout.fillMaxWidth",
                "import androidx.compose.material3.OutlinedTextField",
                "import androidx.compose.material3.Text",
                "import androidx.compose.runtime.Composable",
                "import androidx.compose.ui.Modifier",
                "import androidx.compose.ui.unit.dp",
                "",
                "@Composable",
                "fun TextInput(",
                "    value: String,",
                "    onValueChange: (String) -> Unit,",
                "    label: String,",
                "    modifier: Modifier = Modifier,",
                "    isError: Boolean = false,",
                "    enabled: Boolean = true,",
                ") {",
                "    OutlinedTextField(",
                "        value = value,",
                "        onValueChange = onValueChange,",
                "        label = { Text(label) },",
                "        isError = isError,",
                "        enabled = enabled,",
                f"        modifier = modifier.fillMaxWidth().defaultMinSize(minHeight = {min_dp}.dp),",
                "        singleLine = true,",
                "    )",
                "}",
                "",
            ]
        )

    def _emit_summary_card(self, pkg: str, design_pkg: str) -> str:
        return "\n".join(
            [
                f"package {pkg}",
                "",
                "import androidx.compose.foundation.layout.Arrangement",
                "import androidx.compose.foundation.layout.Column",
                "import androidx.compose.foundation.layout.Row",
                "import androidx.compose.foundation.layout.fillMaxWidth",
                "import androidx.compose.foundation.layout.padding",
                "import androidx.compose.material3.Card",
                "import androidx.compose.material3.MaterialTheme",
                "import androidx.compose.material3.Text",
                "import androidx.compose.runtime.Composable",
                "import androidx.compose.ui.Alignment",
                "import androidx.compose.ui.Modifier",
                "import androidx.compose.ui.text.style.TextOverflow",
                f"import {design_pkg}.DesignSpacing",
                "",
                "@Composable",
                "fun SummaryCard(",
                "    title: String,",
                "    valueText: String,",
                "    modifier: Modifier = Modifier,",
                "    subtitle: String? = null,",
                ") {",
                "    Card(modifier = modifier.fillMaxWidth()) {",
                "        Column(",
                "            modifier = Modifier.padding(DesignSpacing.md),",
                "            verticalArrangement = Arrangement.spacedBy(DesignSpacing.xs),",
                "        ) {",
                "            Row(",
                "                modifier = Modifier.fillMaxWidth(),",
                "                horizontalArrangement = Arrangement.SpaceBetween,",
                "                verticalAlignment = Alignment.CenterVertically,",
                "            ) {",
                "                Text(",
                "                    text = title,",
                "                    style = MaterialTheme.typography.titleMedium,",
                "                    maxLines = 1,",
                "                    overflow = TextOverflow.Ellipsis,",
                "                    modifier = Modifier.weight(1f, fill = false),",
                "                )",
                "                Text(text = valueText, style = MaterialTheme.typography.titleMedium)",
                "            }",
                "            if (subtitle != null) {",
                "                Text(text = subtitle, style = MaterialTheme.typography.bodyMedium)",
                "            }",
                "        }",
                "    }",
                "}",
                "",
            ]
        )

    def _emit_nav_bar(self, pkg: str, min_dp: int) -> str:
        return "\n".join(
            [
                f"package {pkg}",
                "",
                "import androidx.compose.foundation.layout.defaultMinSize",
                "import androidx.compose.material3.NavigationBar",
                "import androidx.compose.material3.NavigationBarItem",
                "import androidx.compose.material3.Text",
                "import androidx.compose.runtime.Composable",
                "import androidx.compose.ui.Modifier",
                "import androidx.compose.ui.unit.dp",
                "",
                "@Composable",
                "fun NavDestinationBar(",
                "    routes: List<String>,",
                "    selectedRoute: String,",
                "    onSelect: (String) -> Unit,",
                "    modifier: Modifier = Modifier,",
                ") {",
                "    NavigationBar(modifier = modifier) {",
                "        routes.forEach { route ->",
                "            NavigationBarItem(",
                "                selected = route == selectedRoute,",
                "                onClick = { onSelect(route) },",
                "                icon = { Text(route.take(1).uppercase()) },",
                "                label = { Text(route.substringAfterLast('/')) },",
                f"                modifier = Modifier.defaultMinSize(minWidth = {min_dp}.dp, minHeight = {min_dp}.dp),",
                "            )",
                "        }",
                "    }",
                "}",
                "",
            ]
        )

    def _emit_search_field(self, pkg: str, min_dp: int) -> str:
        return "\n".join(
            [
                f"package {pkg}",
                "",
                "import androidx.compose.foundation.layout.defaultMinSize",
                "import androidx.compose.foundation.layout.fillMaxWidth",
                "import androidx.compose.material3.OutlinedTextField",
                "import androidx.compose.material3.Text",
                "import androidx.compose.runtime.Composable",
                "import androidx.compose.ui.Modifier",
                "import androidx.compose.ui.semantics.contentDescription",
                "import androidx.compose.ui.semantics.semantics",
                "import androidx.compose.ui.unit.dp",
                "",
                "@Composable",
                "fun SearchField(",
                "    query: String,",
                "    onQueryChange: (String) -> Unit,",
                "    placeholder: String = \"Search\",",
                "    modifier: Modifier = Modifier,",
                ") {",
                "    OutlinedTextField(",
                "        value = query,",
                "        onValueChange = onQueryChange,",
                "        label = { Text(placeholder) },",
                "        singleLine = true,",
                f"        modifier = modifier.fillMaxWidth().defaultMinSize(minHeight = {min_dp}.dp)",
                "            .semantics { contentDescription = placeholder },",
                "    )",
                "}",
                "",
            ]
        )

    def _emit_entity_list_item(self, pkg: str, design_pkg: str) -> str:
        return "\n".join(
            [
                f"package {pkg}",
                "",
                "import androidx.compose.foundation.layout.Column",
                "import androidx.compose.foundation.layout.fillMaxWidth",
                "import androidx.compose.foundation.layout.padding",
                "import androidx.compose.material3.Card",
                "import androidx.compose.material3.MaterialTheme",
                "import androidx.compose.material3.Text",
                "import androidx.compose.runtime.Composable",
                "import androidx.compose.ui.Modifier",
                f"import {design_pkg}.DesignSpacing",
                "",
                "@Composable",
                "fun EntityListItem(",
                "    title: String,",
                "    subtitle: String? = null,",
                "    modifier: Modifier = Modifier,",
                ") {",
                "    Card(modifier = modifier.fillMaxWidth()) {",
                "        Column(modifier = Modifier.padding(DesignSpacing.md)) {",
                "            Text(text = title, style = MaterialTheme.typography.bodyLarge)",
                "            if (subtitle != null) {",
                "                Text(text = subtitle, style = MaterialTheme.typography.bodySmall)",
                "            }",
                "        }",
                "    }",
                "}",
                "",
            ]
        )

    def _emit_state_feedback_views(self, pkg: str, design_pkg: str, min_dp: int) -> str:
        return "\n".join(
            [
                f"package {pkg}",
                "",
                "import androidx.compose.foundation.layout.Arrangement",
                "import androidx.compose.foundation.layout.Column",
                "import androidx.compose.foundation.layout.defaultMinSize",
                "import androidx.compose.foundation.layout.fillMaxWidth",
                "import androidx.compose.material3.Button",
                "import androidx.compose.material3.CircularProgressIndicator",
                "import androidx.compose.material3.Text",
                "import androidx.compose.runtime.Composable",
                "import androidx.compose.ui.Modifier",
                "import androidx.compose.ui.unit.dp",
                f"import {design_pkg}.DesignSpacing",
                "",
                "@Composable",
                "fun LoadingStateView(modifier: Modifier = Modifier) {",
                "    Column(modifier = modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(DesignSpacing.sm)) {",
                "        CircularProgressIndicator()",
                '        Text("Loading...")',
                "    }",
                "}",
                "",
                "@Composable",
                "fun EmptyStateView(message: String, onRefresh: () -> Unit, modifier: Modifier = Modifier) {",
                "    Column(modifier = modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(DesignSpacing.sm)) {",
                '        SummaryCard(title = "Empty", valueText = message)',
                f"        Button(onClick = onRefresh, modifier = Modifier.defaultMinSize(minWidth = {min_dp}.dp, minHeight = {min_dp}.dp)) {{",
                '            Text("Refresh")',
                "        }",
                "    }",
                "}",
                "",
                "@Composable",
                "fun ErrorStateView(message: String, onRetry: () -> Unit, modifier: Modifier = Modifier) {",
                "    Column(modifier = modifier.fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(DesignSpacing.sm)) {",
                '        SummaryCard(title = "Error", valueText = message)',
                f"        Button(onClick = onRetry, modifier = Modifier.defaultMinSize(minWidth = {min_dp}.dp, minHeight = {min_dp}.dp)) {{",
                '            Text("Retry")',
                "        }",
                "    }",
                "}",
                "",
                "@Composable",
                "fun OfflineStateView(pendingCount: Int, modifier: Modifier = Modifier) {",
                '    SummaryCard(title = "Offline Mode", valueText = "$pendingCount pending", subtitle = "Queued locally.", modifier = modifier)',
                "}",
                "",
            ]
        )

    def _emit_generic_component(self, pkg: str, kotlin_name: str, min_dp: int) -> str:
        return "\n".join(
            [
                f"package {pkg}",
                "",
                "import androidx.compose.foundation.layout.Box",
                "import androidx.compose.foundation.layout.defaultMinSize",
                "import androidx.compose.material3.Text",
                "import androidx.compose.runtime.Composable",
                "import androidx.compose.ui.Modifier",
                "import androidx.compose.ui.unit.dp",
                "",
                "@Composable",
                f"fun {kotlin_name}(label: String, modifier: Modifier = Modifier) {{",
                f"    Box(modifier = modifier.defaultMinSize(minWidth = {min_dp}.dp, minHeight = {min_dp}.dp)) {{",
                "        Text(text = label)",
                "    }",
                "}",
                "",
            ]
        )
