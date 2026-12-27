"""WS-07: Multi-Screen Jetpack Compose Screen Generator."""

from __future__ import annotations

from typing import List, Optional, Tuple

from ui_designer.android.ir import AndroidScreenIR
from ui_designer.android.validation import escape_xml_text


class ScreenGenerator:
    """Generates structured, MVI-connected Compose screens from AndroidScreenIR."""

    def emit_screen_file(
        self,
        package_name: str,
        screen: AndroidScreenIR,
        has_camera_scanner: bool = False,
        navigation_actions: Optional[List[Tuple[str, str]]] = None,
        demo_items: Optional[List[str]] = None,
        use_shared_feedback_views: bool = False,
    ) -> Tuple[str, str]:
        """Emit `screens/<KotlinName>Screen.kt` with exhaustive state rendering."""
        fn_name = f"{screen.kotlin_name}Screen"
        state_cls = f"{screen.kotlin_name}UiState"
        event_cls = f"{screen.kotlin_name}UiEvent"
        holder_cls = f"{screen.kotlin_name}StateHolder"
        offline_branch = (
            (
                f"                is {state_cls}.Offline -> OfflineStateView(pendingCount = state.pendingCount)\n"
                if use_shared_feedback_views
                else (
                    f"                is {state_cls}.Offline -> UniStateCard(\n"
                    "                    kind = UniStateKind.Offline,\n"
                    '                    title = "Offline Mode",\n'
                    '                    description = "${state.pendingCount} pending. Changes are queued locally.",\n'
                    "                )\n"
                )
            )
            if screen.state_ir.offline_enabled or "offline" in screen.state_ir.states
            else ""
        )
        safe_title = escape_xml_text(screen.title).replace('"', '\\"')
        safe_purpose = escape_xml_text(screen.purpose).replace('"', '\\"')
        confirm_ui = (
            "        if (showConfirmDialog) {\n"
            "            AlertDialog(\n"
            "                onDismissRequest = { showConfirmDialog = false },\n"
            '                title = { Text("Confirm Action") },\n'
            '                text = { Text("Please confirm this sensitive operation.") },\n'
            "                confirmButton = {\n"
            '                    UniActionButton(label = "Confirm", onClick = { showConfirmDialog = false; onEvent(event) })\n'
            "                },\n"
            "                dismissButton = {\n"
            '                    UniActionButton(label = "Cancel", onClick = { showConfirmDialog = false }, variant = UniActionVariant.Secondary)\n'
            "                },\n"
            "            )\n"
            "        }\n"
            if screen.state_ir.requires_confirm_dialog
            else ""
        )
        confirm_state_decl = (
            "    var showConfirmDialog by remember { mutableStateOf(false) }\n"
            f"    val event = {event_cls}.PrimaryAction(query)\n"
            if screen.state_ir.requires_confirm_dialog
            else ""
        )
        confirm_import = "import androidx.compose.material3.AlertDialog\n" if screen.state_ir.requires_confirm_dialog else ""
        scanner_import = f"import {package_name}.camera.CameraScannerPane\n" if has_camera_scanner else ""
        scanner_state_decl = "    var showScanner by remember { mutableStateOf(false) }\n" if has_camera_scanner else ""
        scanner_button = (
            '                    UniActionButton(label = "Scan GS1 Barcode", onClick = { showScanner = true })\n'
            if has_camera_scanner
            else ""
        )
        scanner_pane_ui = (
            "                    if (showScanner) {\n"
            "                        CameraScannerPane(\n"
            "                            onScanConfirmed = { res ->\n"
            "                                query = res.gtin14 ?: res.rawPayload\n"
            "                                showScanner = false\n"
            "                            },\n"
            "                            onClose = { showScanner = false },\n"
            "                        )\n"
            "                    }\n"
            if has_camera_scanner
            else ""
        )

        src = "\n".join(
            [
                f"package {package_name}.screens",
                "",
                "import androidx.compose.foundation.layout.Arrangement",
                "import androidx.compose.foundation.layout.Column",
                "import androidx.compose.foundation.layout.fillMaxWidth",
                "import androidx.compose.foundation.layout.imePadding",
                "import androidx.compose.foundation.rememberScrollState",
                "import androidx.compose.foundation.shape.RoundedCornerShape",
                "import androidx.compose.foundation.verticalScroll",
                "import androidx.compose.material3.CircularProgressIndicator",
                "import androidx.compose.material3.MaterialTheme",
                "import androidx.compose.material3.Text",
                confirm_import.rstrip("\n"),
                scanner_import.rstrip("\n"),
                "import androidx.compose.runtime.Composable",
                "import androidx.compose.runtime.collectAsState",
                "import androidx.compose.runtime.getValue",
                "import androidx.compose.runtime.mutableStateOf",
                "import androidx.compose.runtime.remember",
                "import androidx.compose.runtime.setValue",
                "import androidx.compose.ui.Modifier",
                "import androidx.compose.ui.semantics.heading",
                "import androidx.compose.ui.semantics.semantics",
                "import androidx.compose.ui.unit.dp",
                "import dev.uniforge.uniui.components.UniActionButton",
                "import dev.uniforge.uniui.components.UniActionVariant",
                "import dev.uniforge.uniui.components.UniPanel",
                *(
                    [
                        f"import {package_name}.components.EmptyStateView",
                        f"import {package_name}.components.EntityListItem",
                        f"import {package_name}.components.ErrorStateView",
                        f"import {package_name}.components.LoadingStateView",
                        f"import {package_name}.components.OfflineStateView",
                        f"import {package_name}.components.SearchField",
                    ]
                    if use_shared_feedback_views
                    else [
                        "import dev.uniforge.uniui.components.UniStateCard",
                        "import dev.uniforge.uniui.components.UniStateKind",
                        "import dev.uniforge.uniui.components.UniTextField",
                    ]
                ),
                "import dev.uniforge.uniui.tokens.LocalUniStyle",
                "import dev.uniforge.uniui.tokens.UniSurfaceTier",
                "import dev.uniforge.uniui.tokens.platformSurfaceEffect",
                f"import {package_name}.adaptive.AdaptiveLayoutScaffold",
                f"import {package_name}.design.DesignSpacing",
                f"import {package_name}.state.{event_cls}",
                f"import {package_name}.state.{holder_cls}",
                f"import {package_name}.state.{state_cls}",
                "",
                "@Composable",
                f"fun {fn_name}(",
                "    modifier: Modifier = Modifier,",
                f"    stateHolder: {holder_cls} = remember {{ {holder_cls}() }},",
                "    onNavigate: (String) -> Unit = {},",
                ") {",
                "    val uiState by stateHolder.uiState.collectAsState()",
                f"    {fn_name}Content(",
                "        uiState = uiState,",
                "        onEvent = stateHolder::onEvent,",
                "        onNavigate = onNavigate,",
                "        modifier = modifier,",
                "    )",
                "}",
                "",
                "@Composable",
                f"fun {fn_name}Content(",
                f"    uiState: {state_cls},",
                f"    onEvent: ({event_cls}) -> Unit,",
                "    onNavigate: (String) -> Unit = {},",
                "    modifier: Modifier = Modifier,",
                ") {",
                '    var query by remember { mutableStateOf("") }',
                "    val uniStyle = LocalUniStyle.current",
                "    val cardShape = RoundedCornerShape(uniStyle.surfacePhysics.cardRadiusDp.dp)",
    confirm_state_decl.rstrip("\n"),
    scanner_state_decl.rstrip("\n"),
    f'    AdaptiveLayoutScaffold(modifier = modifier.imePadding(), supportingPane = {{ UniPanel(title = "{safe_title} Detail", supportingText = "{safe_purpose}") {{}} }}) {{ _ ->',
        "        Column(",
        "            modifier = Modifier.fillMaxWidth().verticalScroll(rememberScrollState()),",
        "            verticalArrangement = Arrangement.spacedBy(DesignSpacing.md),",
        "        ) {",
        f'            Text(text = "{safe_title}", style = MaterialTheme.typography.headlineMedium, modifier = Modifier.semantics {{ heading() }})',
        f'            Text(text = "{safe_purpose}", style = MaterialTheme.typography.bodyMedium)',
        "            when (val state = uiState) {",
        (
            f"                is {state_cls}.Loading -> LoadingStateView()"
            if use_shared_feedback_views
            else f"                is {state_cls}.Loading -> CircularProgressIndicator()"
        ),
        f"                is {state_cls}.Content -> {{",
        '                    UniPanel(',
        '                        title = "Status",',
        '                        supportingText = state.summary,',
        '                        modifier = Modifier.platformSurfaceEffect(tier = UniSurfaceTier.L1_CARD, shape = cardShape, style = uniStyle),',
        '                    ) {}',
        (
            '                    SearchField(query = query, onQueryChange = { query = it }, placeholder = "Search or enter")'
            if use_shared_feedback_views
            else '                    UniTextField(value = query, onValueChange = { query = it }, label = "Input")'
        ),
        *[
            f'                    EntityListItem(title = "{escape_xml_text(item).replace(chr(34), "")}")'
            for item in (demo_items or [])
        ],
        "                    UniActionButton(",
        '                        label = "Continue",',
        f"                        onClick = {{ {'showConfirmDialog = true' if screen.state_ir.requires_confirm_dialog else f'onEvent({event_cls}.PrimaryAction(query))'} }},",
        "                    )",
        *[
            f'                    UniActionButton(label = "{escape_xml_text(lbl)}", onClick = {{ onNavigate("{tgt}") }}, variant = UniActionVariant.Secondary)'
            for lbl, tgt in (navigation_actions or [])
        ],
        *(
            [
                f'                    UniActionButton(label = "Simulate Empty", onClick = {{ onEvent({event_cls}.MarkEmpty("No records matched")) }}, variant = UniActionVariant.Secondary)',
                f'                    UniActionButton(label = "Simulate Error", onClick = {{ onEvent({event_cls}.ReportError("Preview error state")) }}, variant = UniActionVariant.Secondary)',
            ]
            if use_shared_feedback_views
            else []
        ),
        scanner_button.rstrip("\n"),
        scanner_pane_ui.rstrip("\n"),
        "                }",
        f"                is {state_cls}.Empty -> {{",
        (
            f'                    EmptyStateView(message = state.message, onRefresh = {{ onEvent({event_cls}.PrimaryAction("Ready")) }})'
            if use_shared_feedback_views
            else (
                '                    UniStateCard(\n'
                '                        kind = UniStateKind.Empty,\n'
                '                        title = "Empty",\n'
                '                        description = state.message,\n'
                '                        primaryActionLabel = "Refresh",\n'
                f'                        onPrimaryAction = {{ onEvent({event_cls}.Refresh) }},\n'
                '                    )'
            )
        ),
        "                }",
        f"                is {state_cls}.Error -> {{",
        (
            f'                    ErrorStateView(message = state.message, onRetry = {{ onEvent({event_cls}.PrimaryAction("Recovered")) }})'
            if use_shared_feedback_views
            else (
                '                    UniStateCard(\n'
                '                        kind = UniStateKind.Error,\n'
                '                        title = "Error",\n'
                '                        description = state.message,\n'
                '                        primaryActionLabel = "Retry",\n'
                f'                        onPrimaryAction = {{ onEvent({event_cls}.Retry) }},\n'
                '                    )'
            )
        ),
                "                }",
                offline_branch.rstrip("\n"),
                "            }",
                confirm_ui.rstrip("\n"),
                "        }",
                "    }",
                "}",
                "",
            ]
        )
        # Clean accidental blank lines from optional blocks
        cleaned_lines: List[str] = [line for line in src.splitlines() if line is not None]
        return (f"screens/{fn_name}.kt", "\n".join(cleaned_lines) + "\n")
