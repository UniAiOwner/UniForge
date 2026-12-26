package com.unidesign.showcase.ui

import androidx.activity.compose.BackHandler
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.tween
import androidx.compose.animation.expandHorizontally
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkHorizontally
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.DrawerValue
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.material3.rememberDrawerState
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.ui.res.stringResource
import com.unidesign.showcase.ui.components.UniDataTable
import com.unidesign.showcase.ui.components.UniSwitch
import com.unidesign.showcase.ui.components.UniTableColumn
import com.unidesign.showcase.ui.components.UniTableRowData
import kotlinx.coroutines.delay
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.paneTitle
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.res.stringResource
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.saveable.rememberSaveableStateHolder
import androidx.compose.runtime.setValue
import kotlinx.coroutines.launch
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.unidesign.showcase.R
import com.unidesign.showcase.ui.components.UniActionButton
import com.unidesign.showcase.ui.components.UniActionVariant
import com.unidesign.showcase.ui.components.UniAiChatMessage
import com.unidesign.showcase.ui.components.UniAiComposerDock
import com.unidesign.showcase.ui.components.UniAiErrorRetryBanner
import com.unidesign.showcase.ui.components.UniAiEvidenceItem
import com.unidesign.showcase.ui.components.UniAiEvidenceModalSheet
import com.unidesign.showcase.ui.components.UniAiHeaderStrip
import com.unidesign.showcase.ui.components.UniAiKeyValueMetric
import com.unidesign.showcase.ui.components.UniAiMessageBubble
import com.unidesign.showcase.ui.components.UniAiMessageRole
import com.unidesign.showcase.ui.components.UniAiProposalActionCard
import com.unidesign.showcase.ui.components.UniAiProposalItem
import com.unidesign.showcase.ui.components.UniAiStarterPrompt
import com.unidesign.showcase.ui.components.UniAiStockRunway
import com.unidesign.showcase.ui.components.UniAiToolTraceStep
import com.unidesign.showcase.ui.components.UniAiWelcomeEmptyState
import com.unidesign.showcase.ui.components.UniAttentionItem
import com.unidesign.showcase.ui.components.UniCountUpText
import com.unidesign.showcase.ui.components.UniDataRow
import com.unidesign.showcase.ui.components.UniDataRowVariant
import com.unidesign.showcase.ui.components.UniHoldToConfirmButton
import com.unidesign.showcase.ui.components.UniIntentThreadCard
import com.unidesign.showcase.ui.components.UniIntentThreadPhase
import com.unidesign.showcase.ui.components.UniMetricCard
import com.unidesign.showcase.ui.components.UniMetricCardVariant
import com.unidesign.showcase.ui.components.UniMetricGlyph
import com.unidesign.showcase.ui.components.UniAreaChartCard
import com.unidesign.showcase.ui.components.UniChartPoint
import com.unidesign.showcase.ui.components.UniChartSeries
import com.unidesign.showcase.ui.components.UniPanel
import com.unidesign.showcase.ui.components.UniSemanticTone
import com.unidesign.showcase.ui.components.UniSignalTriageCard
import com.unidesign.showcase.ui.components.UniSignalTriageEntry
import com.unidesign.showcase.ui.components.UniStateCard
import com.unidesign.showcase.ui.components.UniStateKind
import com.unidesign.showcase.ui.components.UniStatusBadge
import com.unidesign.showcase.ui.components.UniStatusIndicator
import com.unidesign.showcase.ui.components.UniSyncProgressRow
import com.unidesign.showcase.ui.components.UniSyncState
import com.unidesign.showcase.ui.components.UniUndoToastBanner
import com.unidesign.showcase.ui.components.errorShake
import com.unidesign.showcase.ui.theme.UniMotion
import com.unidesign.showcase.ui.portability.SyntheticDomainWorkspace
import com.unidesign.showcase.ui.theme.UniColors
import com.unidesign.showcase.ui.theme.UniDimensions
import com.unidesign.showcase.ui.theme.UniTheme
import com.unidesign.showcase.ui.adaptation.AdaptationProposal
import com.unidesign.showcase.ui.adaptation.AdaptationResult
import com.unidesign.showcase.ui.adaptation.AdaptationState
import com.unidesign.showcase.ui.adaptation.Arrangement as ExperienceArrangement
import com.unidesign.showcase.ui.adaptation.ContinuityState
import com.unidesign.showcase.ui.adaptation.ExperienceAdaptation
import com.unidesign.showcase.ui.adaptation.ExperienceAdaptationPanel
import com.unidesign.showcase.ui.adaptation.ExperienceLevel

/** Width classes are based on the space this app shell actually receives. */
typealias ShowcaseWindowClass = UniWindowClass

private enum class ShowcaseDestination(val id: String) {
    Overview("overview"),
    Workspace("workspace"),
    Apps("apps"),
    Intelligence("intelligence"),
    System("system");

    @Composable
    fun label(): String = stringResource(
        when (this) {
            Overview -> R.string.destination_overview
            Workspace -> R.string.destination_workspace
            Apps -> R.string.destination_apps
            Intelligence -> R.string.destination_intelligence
            System -> R.string.destination_system
        }
    )

    companion object {
        fun fromId(id: String): ShowcaseDestination = entries.firstOrNull { it.id == id } ?: Overview
    }
}

@Composable
private fun ShowcaseDestination.label(): String = stringResource(
    when (this) {
        ShowcaseDestination.Overview -> R.string.destination_overview
        ShowcaseDestination.Products -> R.string.destination_products
        ShowcaseDestination.Orders -> R.string.destination_orders
        ShowcaseDestination.Customers -> R.string.destination_customers
        ShowcaseDestination.Insights -> R.string.destination_insights
        ShowcaseDestination.Components -> R.string.destination_components
        ShowcaseDestination.Pos -> R.string.destination_pos
    }
)

private fun classifyWindow(width: androidx.compose.ui.unit.Dp): ShowcaseWindowClass = when {
    width < 600.dp -> ShowcaseWindowClass.Compact
    width < 840.dp -> ShowcaseWindowClass.Medium
    else -> ShowcaseWindowClass.Expanded
}

private data class SearchableItem(
    val title: String,
    val category: String,
    val detail: String,
    val destinationId: String
)

private data class DetailSheetItem(
    val title: String,
    val category: String,
    val detail: String,
    val statusLabel: String,
    val tone: UniSemanticTone,
    val destinationId: String? = null,
    val onConfirmAction: (() -> Unit)? = null,
    val onUndoAction: (() -> Unit)? = null
)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DashboardScreen(
    windowClassOverride: ShowcaseWindowClass? = null,
    reducedMotion: Boolean = false,
    initialDestinationId: String = ShowcaseDestination.Overview.id
) {
    val destinationStateHolder = rememberSaveableStateHolder()
    var uiState by rememberSaveable(stateSaver = ShowcaseUiState.Saver) {
        mutableStateOf(ShowcaseUiState(selectedDestinationId = initialDestinationId))
    }
    val dispatch: (ShowcaseUiEvent) -> Unit = { event -> uiState = uiState.reduce(event) }

    val drawerState = rememberDrawerState(DrawerValue.Closed)
    val scope = rememberCoroutineScope()
    val haptic = LocalHapticFeedback.current
    val focusManager = LocalFocusManager.current

    var searchQuery by rememberSaveable { mutableStateOf("") }
    var searchFocused by remember { mutableStateOf(false) }
    var activeDetailItem by remember { mutableStateOf<DetailSheetItem?>(null) }
    var undoToast by remember { mutableStateOf<Pair<String, () -> Unit>?>(null) }
    var isRefreshing by remember { mutableStateOf(false) }
    var effectiveReducedMotion by rememberSaveable { mutableStateOf(reducedMotion) }

    BackHandler(enabled = searchQuery.isNotBlank() || uiState.selectedDestinationId != ShowcaseDestination.Overview.id) {
        if (searchQuery.isNotBlank()) {
            searchQuery = ""
            searchFocused = false
            focusManager.clearFocus()
        } else {
            dispatch(ShowcaseUiEvent.SelectDestination(ShowcaseDestination.Overview.id))
        }
    }

    val triggerAppliedUndo: (String, () -> Unit) -> Unit = { label, undoAction ->
        undoToast = "Applied • $label" to undoAction
    }

    BoxWithConstraints(Modifier.fillMaxSize()) {
        val windowClass = windowClassOverride ?: classifyWindow(maxWidth)
        val selectedDestination = ShowcaseDestination.fromId(uiState.selectedDestinationId)
        val navigationItems = ShowcaseDestination.entries.map { destination ->
            UniversalNavigationItem(
                id = destination.id,
                label = destination.label(),
                iconLabel = when (destination) {
                    ShowcaseDestination.Overview -> "⌂"
                    ShowcaseDestination.Workspace -> "▦"
                    ShowcaseDestination.Apps -> "◇"
                    ShowcaseDestination.Intelligence -> "✦"
                    ShowcaseDestination.System -> "⚙"
                },
                section = when (destination) {
                    ShowcaseDestination.Overview,
                    ShowcaseDestination.Workspace,
                    ShowcaseDestination.Apps -> "Workspace"
                    ShowcaseDestination.Intelligence,
                    ShowcaseDestination.System -> "Intelligence & System"
                },
                badge = when (destination) {
                    ShowcaseDestination.Overview -> if (!uiState.prioritiesOpened) "2" else null
                    ShowcaseDestination.Intelligence -> "L0–L2"
                    else -> null
                },
                icon = { tint -> UniNavDestinationIcon(destination, tint) }
            )
        }

        if (uiState.syntheticDomainOpen) {
            SyntheticDomainWorkspace(
                windowClass = windowClass,
                selectedDestinationId = uiState.syntheticDomainDestinationId,
                onDestinationSelected = { dispatch(ShowcaseUiEvent.SelectSyntheticDomainDestination(it)) },
                onExit = { dispatch(ShowcaseUiEvent.CloseSyntheticDomain) }
            )
        } else UniversalAppShell(
            windowClass = windowClass,
            navigationItems = navigationItems,
            selectedDestinationId = selectedDestination.id,
            onDestinationSelected = { nextId ->
                haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                dispatch(ShowcaseUiEvent.SelectDestination(nextId))
            },
            header = {
                GlobalHeader(
                    windowClass = windowClass,
                    searchQuery = searchQuery,
                    onSearchQueryChange = { searchQuery = it },
                    searchFocused = searchFocused,
                    onSearchFocusChange = { searchFocused = it },
                    onSearchCancel = {
                        searchQuery = ""
                        searchFocused = false
                        focusManager.clearFocus()
                    },
                    reducedMotion = reducedMotion,
                    onOpenDrawer = if (windowClass == ShowcaseWindowClass.Compact) {
                        { scope.launch { drawerState.open() } }
                    } else null
                )
            },
            navigationHeader = {
                Row(
                    Modifier.fillMaxWidth().padding(horizontal = UniDimensions.SpaceXs),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)
                ) {
                    Box(
                        Modifier
                            .size(40.dp)
                            .clip(RoundedCornerShape(UniDimensions.RadiusMd))
                            .background(MaterialTheme.colorScheme.primary),
                        contentAlignment = Alignment.Center
                    ) {
                        Text("U", color = MaterialTheme.colorScheme.onPrimary, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                    }
                    Column(Modifier.weight(1f)) {
                        Text(
                            "UniDesign",
                            modifier = Modifier.semantics { heading() },
                            style = MaterialTheme.typography.titleMedium,
                            fontWeight = FontWeight.Bold,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                        Text(
                            "Adaptive Workspace",
                            style = MaterialTheme.typography.labelSmall,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                }
            },
            navigationFooter = {
                Surface(
                    color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.48f),
                    shape = RoundedCornerShape(UniDimensions.RadiusLg),
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
                ) {
                    Column(
                        Modifier.fillMaxWidth().padding(UniDimensions.SpaceMd),
                        verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
                    ) {
                        Row(
                            Modifier.fillMaxWidth(),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
                        ) {
                            Box(
                                Modifier
                                    .size(32.dp)
                                    .clip(RoundedCornerShape(10.dp))
                                    .background(MaterialTheme.colorScheme.primaryContainer),
                                contentAlignment = Alignment.Center
                            ) {
                                UniNavDestinationIcon(
                                    ShowcaseDestination.Intelligence,
                                    MaterialTheme.colorScheme.primary,
                                    modifier = Modifier.size(16.dp)
                                )
                            }
                            Text(
                                "UniDesign Showcase",
                                modifier = Modifier.weight(1f),
                                style = MaterialTheme.typography.labelLarge,
                                fontWeight = FontWeight.SemiBold,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                            UniStatusBadge("L0", tone = UniSemanticTone.Neutral)
                        }
                        HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.55f))
                        Row(
                            Modifier.fillMaxWidth(),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs)
                        ) {
                            Text(
                                "Adaptive · L0–L2",
                                modifier = Modifier.weight(1f),
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis
                            )
                            Box(Modifier.size(6.dp).clip(CircleShape).background(UniTheme.semanticColors.success))
                            Text(
                                "Active",
                                style = MaterialTheme.typography.labelSmall,
                                color = UniTheme.semanticColors.success,
                                fontWeight = FontWeight.Medium,
                                maxLines = 1,
                                softWrap = false
                            )
                        }
                    }
                }
            },
            drawerState = drawerState,
            contextualPanel = if (windowClass != ShowcaseWindowClass.Compact &&
                selectedDestination == ShowcaseDestination.Overview
            ) {
                { UniCortexPanel(uiState.assistantMode) { dispatch(ShowcaseUiEvent.SelectAssistantMode(it)) } }
            } else null
        ) {
            destinationStateHolder.SaveableStateProvider(selectedDestination.id) {
                val destinationScrollState = rememberScrollState()
                PullToRefreshBox(
                    isRefreshing = isRefreshing,
                    onRefresh = {
                        if (!isRefreshing) {
                            scope.launch {
                                isRefreshing = true
                                delay(350L)
                                isRefreshing = false
                                triggerAppliedUndo("Workspace refreshed") {}
                            }
                        }
                    },
                    modifier = Modifier.fillMaxSize().testTag("dashboard-pull-to-refresh")
                ) {
                    Column(
                        Modifier.fillMaxSize().verticalScroll(destinationScrollState),
                        verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceLg)
                    ) {
                        if (searchQuery.isNotBlank()) {
                            SearchResultsPanel(
                                query = searchQuery,
                                onClear = {
                                    searchQuery = ""
                                    searchFocused = false
                                    focusManager.clearFocus()
                                },
                                onSelectResult = { item ->
                                    dispatch(ShowcaseUiEvent.SelectDestination(item.destinationId))
                                    searchQuery = ""
                                    searchFocused = false
                                    focusManager.clearFocus()
                                }
                            )
                        }
                        when (selectedDestination) {
                            ShowcaseDestination.Overview -> BusinessSpaceOverview(
                                windowClass = windowClass,
                                scrollPosition = destinationScrollState.value,
                                assistantMode = uiState.assistantMode,
                                prioritiesOpened = uiState.prioritiesOpened,
                                reducedMotion = reducedMotion,
                                onOpenPriorities = { dispatch(ShowcaseUiEvent.OpenPriorities) },
                                onSelectAssistantMode = { dispatch(ShowcaseUiEvent.SelectAssistantMode(it)) },
                                onSelectDestination = { dispatch(ShowcaseUiEvent.SelectDestination(it)) },
                                onOpenDetail = { activeDetailItem = it },
                                onActionApplied = triggerAppliedUndo
                            )
                            ShowcaseDestination.Workspace -> DestinationContent(
                                title = "Workspace",
                                description = "A focused place for current work, saved context and task continuity.",
                                detail = "Workspace state is illustrative and stored only in this showcase.",
                                reducedMotion = reducedMotion,
                                onOpenDetail = { activeDetailItem = it },
                                onActionApplied = triggerAppliedUndo
                            )
                            ShowcaseDestination.Apps -> AppsWorkspace(
                                onOpenSyntheticDomain = { dispatch(ShowcaseUiEvent.OpenSyntheticDomain) }
                            )
                            ShowcaseDestination.Intelligence -> IntelligenceExperience(
                                windowClass = windowClass,
                                assistantMode = uiState.assistantMode,
                                reducedMotion = reducedMotion,
                                onSelectAssistantMode = { dispatch(ShowcaseUiEvent.SelectAssistantMode(it)) },
                                onOpenDetail = { activeDetailItem = it },
                                onActionApplied = triggerAppliedUndo
                            )
                            ShowcaseDestination.System -> DestinationContent(
                                title = "System",
                                description = "Design tokens, accessibility and conformance status.",
                                detail = "Qualification evidence is tracked separately from this showcase.",
                                reducedMotion = reducedMotion,
                                onOpenDetail = { activeDetailItem = it },
                                onActionApplied = triggerAppliedUndo
                            )
                        }
                    }
                    val showTopFade by remember { derivedStateOf { destinationScrollState.canScrollBackward } }
                    val showBottomFade by remember { derivedStateOf { destinationScrollState.canScrollForward } }
                    if (showTopFade) {
                        Box(
                            Modifier
                                .align(Alignment.TopCenter)
                                .fillMaxWidth()
                                .height(10.dp)
                                .background(
                                    Brush.verticalGradient(
                                        listOf(MaterialTheme.colorScheme.background.copy(alpha = 0.85f), Color.Transparent)
                                    )
                                )
                        )
                    }
                    if (showBottomFade) {
                        Box(
                            Modifier
                                .align(Alignment.BottomCenter)
                                .fillMaxWidth()
                                .height(12.dp)
                                .background(
                                    Brush.verticalGradient(
                                        listOf(Color.Transparent, MaterialTheme.colorScheme.background.copy(alpha = 0.85f))
                                    )
                                )
                        )
                    }
                }
            }
        }

        val currentUndo = undoToast
        if (currentUndo != null) {
            UniUndoToastBanner(
                message = currentUndo.first,
                onUndo = {
                    currentUndo.second()
                    undoToast = null
                },
                onDismiss = { undoToast = null },
                modifier = Modifier
                    .align(Alignment.BottomCenter)
                    .navigationBarsPadding()
                    .imePadding()
                    .padding(UniDimensions.SpaceMd)
            )
        }

        val currentSheet = activeDetailItem
        if (currentSheet != null) {
            UniDetailModalSheet(
                item = currentSheet,
                reducedMotion = reducedMotion,
                onDismiss = { activeDetailItem = null },
                onNavigateDestination = { destId ->
                    dispatch(ShowcaseUiEvent.SelectDestination(destId))
                    activeDetailItem = null
                },
                onConfirmed = {
                    currentSheet.onConfirmAction?.invoke()
                    triggerAppliedUndo(currentSheet.title) {
                        currentSheet.onUndoAction?.invoke()
                    }
                    activeDetailItem = null
                }
            )
        }
    }
}

@Composable
private fun GlobalHeader(
    windowClass: ShowcaseWindowClass,
    searchQuery: String,
    onSearchQueryChange: (String) -> Unit,
    searchFocused: Boolean,
    onSearchFocusChange: (Boolean) -> Unit,
    onSearchCancel: () -> Unit,
    reducedMotion: Boolean,
    onOpenDrawer: (() -> Unit)? = null
) {
    val isCompact = windowClass == ShowcaseWindowClass.Compact
    val headerSpacing = if (isCompact) UniDimensions.SpaceSm else UniDimensions.SpaceMd
    Column(
        Modifier.fillMaxWidth().padding(bottom = headerSpacing),
        verticalArrangement = Arrangement.spacedBy(headerSpacing)
    ) {
        if (isCompact) {
            Column(verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs)) {
                Row(
                    Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    if (onOpenDrawer != null) {
                        Surface(
                            modifier = Modifier
                                .size(48.dp)
                                .clip(RoundedCornerShape(UniDimensions.RadiusMd))
                                .testTag("open-side-navigation")
                                .semantics { contentDescription = "Open side navigation" }
                                .clickable(role = Role.Button, onClick = onOpenDrawer),
                            color = MaterialTheme.colorScheme.surface,
                            shape = RoundedCornerShape(UniDimensions.RadiusMd),
                            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
                        ) {
                            Box(Modifier.fillMaxSize().clearAndSetSemantics {}, contentAlignment = Alignment.Center) {
                                val menuTint = MaterialTheme.colorScheme.onSurface
                                Canvas(Modifier.size(18.dp)) {
                                    val strokePx = 1.8.dp.toPx()
                                    val left = size.width * 0.14f
                                    val right = size.width * 0.86f
                                    listOf(0.25f, 0.50f, 0.75f).forEach { yRatio ->
                                        val y = size.height * yRatio
                                        drawLine(menuTint, Offset(left, y), Offset(right, y), strokePx, StrokeCap.Round)
                                    }
                                }
                            }
                        }
                    }
                    Text(
                        "UniDesign",
                        modifier = Modifier.weight(1f),
                        style = MaterialTheme.typography.titleLarge,
                        fontWeight = FontWeight.Bold,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                    UniStatusBadge("Showcase", tone = UniSemanticTone.Neutral)
                }
                Text("Business Space", style = MaterialTheme.typography.titleMedium, maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
        } else {
            Row(
                Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Text("UniDesign", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                Text("/", color = MaterialTheme.colorScheme.onSurfaceVariant)
                Text("Business Space", style = MaterialTheme.typography.titleMedium)
                Spacer(Modifier.weight(1f))
                UniStatusBadge("Showcase · synthetic", tone = UniSemanticTone.Neutral)
            }
        }
        InteractiveSearchBar(
            query = searchQuery,
            onQueryChange = onSearchQueryChange,
            isFocused = searchFocused,
            onFocusChange = onSearchFocusChange,
            onCancel = onSearchCancel,
            windowClass = windowClass,
            reducedMotion = reducedMotion
        )
    }
}

@Composable
private fun InteractiveSearchBar(
    query: String,
    onQueryChange: (String) -> Unit,
    isFocused: Boolean,
    onFocusChange: (Boolean) -> Unit,
    onCancel: () -> Unit,
    windowClass: ShowcaseWindowClass,
    reducedMotion: Boolean
) {
    val haptic = LocalHapticFeedback.current
    val focusManager = LocalFocusManager.current
    val borderWidth by animateDpAsState(
        targetValue = if (isFocused) 2.dp else 1.dp,
        animationSpec = if (reducedMotion) tween(0) else tween(UniMotion.ShortMs),
        label = "search-border-width"
    )
    val borderColor = if (isFocused) {
        MaterialTheme.colorScheme.primary
    } else {
        MaterialTheme.colorScheme.outlineVariant
    }

    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Surface(
            modifier = Modifier.weight(1f),
            color = MaterialTheme.colorScheme.surface,
            shape = RoundedCornerShape(UniDimensions.RadiusXl),
            border = BorderStroke(if (reducedMotion) (if (isFocused) 2.dp else 1.dp) else borderWidth, borderColor),
            tonalElevation = UniDimensions.SpaceXs
        ) {
            Row(
                Modifier
                    .fillMaxWidth()
                    .heightIn(min = 48.dp)
                    .padding(horizontal = UniDimensions.SpaceLg),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)
            ) {
                val searchIconTint = MaterialTheme.colorScheme.primary
                Canvas(Modifier.size(18.dp)) {
                    val strokePx = 1.8.dp.toPx()
                    val center = Offset(size.width * 0.42f, size.height * 0.42f)
                    val radius = size.minDimension * 0.30f
                    drawCircle(
                        color = searchIconTint,
                        radius = radius,
                        center = center,
                        style = Stroke(width = strokePx)
                    )
                    val handleStart = Offset(center.x + radius * 0.72f, center.y + radius * 0.72f)
                    val handleEnd = Offset(size.width * 0.88f, size.height * 0.88f)
                    drawLine(
                        color = searchIconTint,
                        start = handleStart,
                        end = handleEnd,
                        strokeWidth = strokePx,
                        cap = StrokeCap.Round
                    )
                }
                Box(
                    modifier = Modifier.weight(1f),
                    contentAlignment = Alignment.CenterStart
                ) {
                    if (query.isEmpty()) {
                        Text(
                            "Search spaces or tasks…",
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                    BasicTextField(
                        value = query,
                        onValueChange = onQueryChange,
                        singleLine = true,
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                        keyboardActions = KeyboardActions(onSearch = { focusManager.clearFocus() }),
                        textStyle = MaterialTheme.typography.bodyMedium.copy(
                            color = MaterialTheme.colorScheme.onSurface
                        ),
                        cursorBrush = SolidColor(MaterialTheme.colorScheme.primary),
                        modifier = Modifier
                            .fillMaxWidth()
                            .testTag("search-input")
                            .semantics { contentDescription = "Search spaces or tasks" }
                            .onFocusChanged { onFocusChange(it.isFocused) }
                    )
                }
                if (windowClass != ShowcaseWindowClass.Compact && !isFocused && query.isEmpty()) {
                    Text(
                        "⌘ K",
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        }
        AnimatedVisibility(
            visible = isFocused || query.isNotEmpty(),
            enter = if (reducedMotion) fadeIn(tween(0)) else fadeIn(tween(UniMotion.ShortMs)) + expandHorizontally(),
            exit = if (reducedMotion) fadeOut(tween(0)) else fadeOut(tween(UniMotion.ShortMs)) + shrinkHorizontally()
        ) {
            Surface(
                modifier = Modifier
                    .defaultMinSize(minHeight = 48.dp)
                    .clip(RoundedCornerShape(UniDimensions.RadiusXl))
                    .testTag("search-cancel-button")
                    .clickable(role = Role.Button) {
                        haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                        onCancel()
                    },
                color = MaterialTheme.colorScheme.surfaceVariant,
                shape = RoundedCornerShape(UniDimensions.RadiusXl)
            ) {
                Box(
                    modifier = Modifier.padding(horizontal = UniDimensions.SpaceMd),
                    contentAlignment = Alignment.Center
                ) {
                    Text(
                        "Cancel",
                        style = MaterialTheme.typography.labelLarge,
                        fontWeight = FontWeight.SemiBold,
                        color = MaterialTheme.colorScheme.primary,
                        maxLines = 1
                    )
                }
            }
        }
    }
}

@Composable
private fun SearchResultsPanel(
    query: String,
    onClear: () -> Unit,
    onSelectResult: (SearchableItem) -> Unit
) {
    val catalog = remember {
        listOf(
            SearchableItem("UniDesign", "Space", "Design system · Active", "overview"),
            SearchableItem("UniCortex", "Space", "Intelligence · Review", "intelligence"),
            SearchableItem("UniForge", "Space", "Engineering · Stable", "workspace"),
            SearchableItem("Uni ecosystem", "Space", "Example space · Not connected", "apps"),
            SearchableItem("Priority review #01", "Task", "Compare L2 proposal & reason", "workspace"),
            SearchableItem("IMEI stock audit", "Task", "312 verified · 12 low cover", "workspace"),
            SearchableItem("Distributor settlement", "Task", "Vivo India · 2-day window", "workspace"),
            SearchableItem("Proposal #12 awaiting host gate", "Intelligence", "L2 Focus arrangement ready", "intelligence"),
            SearchableItem("System conformance", "Module", "47 light · 45 dark · 42 WCAG pairs", "system")
        )
    }
    val matches = remember(query, catalog) {
        val normalized = query.trim().lowercase()
        catalog.filter {
            it.title.lowercase().contains(normalized) ||
                it.category.lowercase().contains(normalized) ||
                it.detail.lowercase().contains(normalized)
        }
    }
    UniPanel(
        title = "Search results",
        modifier = Modifier
            .fillMaxWidth()
            .testTag("search-results-panel")
            .semantics { paneTitle = "Search results" },
        supportingText = "${matches.size} match(es) for \"$query\"",
        supportingTextModifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite }
    ) {
        if (matches.isEmpty()) {
            UniStateCard(
                kind = UniStateKind.Empty,
                title = "No matching spaces or tasks",
                description = "Try another keyword or clear your search filter.",
                primaryActionLabel = "Clear search",
                onPrimaryAction = onClear
            )
        } else {
            matches.forEach { item ->
                UniDataRow(
                    title = item.title,
                    supportingText = item.detail,
                    value = item.category,
                    status = "Open",
                    variant = UniDataRowVariant.Actionable,
                    onClick = { onSelectResult(item) }
                )
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun UniDetailModalSheet(
    item: DetailSheetItem,
    reducedMotion: Boolean,
    onDismiss: () -> Unit,
    onNavigateDestination: (String) -> Unit,
    onConfirmed: () -> Unit
) {
    val sheetState = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    ModalBottomSheet(
        onDismissRequest = onDismiss,
        sheetState = sheetState,
        containerColor = MaterialTheme.colorScheme.surface
    ) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = UniDimensions.SpaceLg, vertical = UniDimensions.SpaceMd)
                .testTag("detail-modal-sheet")
                .semantics { paneTitle = "${item.category}: ${item.title}" },
            verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column(Modifier.weight(1f, fill = false), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text(
                        item.category,
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                    Text(
                        item.title,
                        style = MaterialTheme.typography.titleLarge,
                        fontWeight = FontWeight.Bold
                    )
                }
                UniStatusBadge(item.statusLabel, tone = item.tone)
            }
            Text(
                item.detail,
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
            if (item.destinationId != null) {
                UniActionButton(
                    label = "Open ${item.destinationId.replaceFirstChar { it.uppercase() }}",
                    onClick = { onNavigateDestination(item.destinationId) },
                    variant = UniActionVariant.Secondary,
                    modifier = Modifier.fillMaxWidth()
                )
            }
            UniHoldToConfirmButton(
                label = "Hold to apply",
                onConfirmed = onConfirmed,
                reducedMotion = reducedMotion,
                tone = item.tone,
                modifier = Modifier.fillMaxWidth().testTag("sheet-hold-confirm")
            )
            Spacer(Modifier.height(UniDimensions.SpaceMd))
        }
    }
}

@Composable
private fun BusinessSpaceOverview(
    windowClass: ShowcaseWindowClass,
    scrollPosition: Int,
    assistantMode: String,
    prioritiesOpened: Boolean,
    reducedMotion: Boolean,
    onOpenPriorities: () -> Unit,
    onSelectAssistantMode: (String) -> Unit,
    onSelectDestination: (String) -> Unit,
    onOpenDetail: (DetailSheetItem) -> Unit,
    onActionApplied: (String, () -> Unit) -> Unit
) {
    var adaptationState by rememberSaveable(stateSaver = AdaptationState.Saver) {
        mutableStateOf(
            AdaptationState(
                continuity = ContinuityState(
                    taskReference = "priority-review-01",
                    selectedItemId = "priority-context-01",
                    draft = "Review the proposed workspace arrangement",
                    scrollPosition = 0,
                    progress = 0.4f
                )
            )
        )
    }
    var proposalSequence by rememberSaveable { mutableStateOf(0) }
    fun propose(level: ExperienceLevel, target: ExperienceArrangement, reason: String) {
        proposalSequence += 1
        adaptationState = adaptationState.copy(
            continuity = adaptationState.continuity.copy(scrollPosition = scrollPosition)
        )
        val proposal = AdaptationProposal(
            id = "showcase-proposal-$proposalSequence",
            level = level,
            target = target,
            contextRevision = adaptationState.contextRevision,
            confidence = 0.92f,
            reason = reason,
            evidence = "Synthetic review fixture: task ${adaptationState.continuity.taskReference} is selected."
        )
        when (val result = ExperienceAdaptation.propose(adaptationState, proposal)) {
            is AdaptationResult.Applied -> adaptationState = result.state
            is AdaptationResult.Blocked -> adaptationState = result.state.copy(explanation = result.reason)
        }
    }
    fun applyResult(result: AdaptationResult) {
        adaptationState = when (result) {
            is AdaptationResult.Applied -> result.state
            is AdaptationResult.Blocked -> result.state.copy(explanation = result.reason)
        }
    }

    Column(verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceLg)) {
        Surface(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(UniDimensions.RadiusXl),
            color = MaterialTheme.colorScheme.surface,
            border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
        ) {
            val semantic = UniTheme.semanticColors
            Box(
                Modifier
                    .fillMaxWidth()
                    .background(
                        Brush.horizontalGradient(
                            colors = listOf(
                                MaterialTheme.colorScheme.surface,
                                semantic.atmosphericPeach.copy(alpha = 0.72f),
                                semantic.atmosphericLavender.copy(alpha = 0.80f)
                            )
                        )
                    )
            ) {
                Canvas(Modifier.matchParentSize()) {
                    drawCircle(
                        color = semantic.atmosphericPeach.copy(alpha = 0.65f),
                        radius = size.height * 0.85f,
                        center = androidx.compose.ui.geometry.Offset(size.width * 0.88f, size.height * 0.92f)
                    )
                    drawCircle(
                        color = semantic.roseSoft.copy(alpha = 0.60f),
                        radius = size.height * 0.52f,
                        center = androidx.compose.ui.geometry.Offset(size.width * 0.70f, size.height * 0.85f)
                    )
                }
                Row(
                    Modifier.fillMaxWidth().padding(UniDimensions.SpaceLg),
                    horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceLg),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs)) {
                        Text(stringResource(R.string.greeting_morning), style = MaterialTheme.typography.headlineMedium, fontWeight = FontWeight.Bold)
                        Text(
                            stringResource(R.string.workspace_ready),
                            style = MaterialTheme.typography.bodyLarge,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        if (windowClass == ShowcaseWindowClass.Compact) {
                            Row(
                                modifier = Modifier.padding(top = UniDimensions.SpaceXs),
                                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
                            ) {
                                UniActionButton(
                                    stringResource(R.string.review_priorities),
                                    onOpenPriorities,
                                    variant = UniActionVariant.Secondary
                                )
                            }
                        }
                    }
                    if (windowClass != ShowcaseWindowClass.Compact) {
                        UniActionButton("Review priorities", onOpenPriorities)
                    }
                }
            }
        }

        SectionHeading("Workspace at a glance", "Illustrative state · no connected product data")

        val focusArrangement = adaptationState.arrangement == ExperienceArrangement.Focus
        val reviewArrangement = adaptationState.arrangement == ExperienceArrangement.Review
        if (focusArrangement) {
            AttentionPanel(Modifier.fillMaxWidth(), prioritiesOpened, reducedMotion, onOpenPriorities, onOpenDetail, onActionApplied)
            SummaryCards(windowClass, onOpenDetail)
            WorkspacePulse(Modifier.fillMaxWidth(), reducedMotion)
        } else {
            SummaryCards(windowClass, onOpenDetail)
            if (windowClass == ShowcaseWindowClass.Expanded && !reviewArrangement) {
                Row(horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceLg)) {
                    WorkspacePulse(Modifier.weight(1.2f), reducedMotion)
                    AttentionPanel(Modifier.weight(1f), prioritiesOpened, reducedMotion, onOpenPriorities, onOpenDetail, onActionApplied)
                }
            } else {
                if (reviewArrangement) AttentionPanel(Modifier.fillMaxWidth(), prioritiesOpened, reducedMotion, onOpenPriorities, onOpenDetail, onActionApplied)
                WorkspacePulse(Modifier.fillMaxWidth(), reducedMotion)
                if (!reviewArrangement) AttentionPanel(Modifier.fillMaxWidth(), prioritiesOpened, reducedMotion, onOpenPriorities, onOpenDetail, onActionApplied)
            }
        }

        if (reviewArrangement) QuickInsights()
        ActiveSpaces(windowClass, onOpenDetail)
        ShowcaseAreaChart()
        if (!reviewArrangement) QuickInsights()
        ExperienceAdaptationPanel(
            state = adaptationState,
            onAccept = { applyResult(ExperienceAdaptation.accept(adaptationState)) },
            onDismiss = { adaptationState = ExperienceAdaptation.dismiss(adaptationState) },
            onReject = { adaptationState = ExperienceAdaptation.reject(adaptationState, "Dismissed in the showcase review.") },
            onPinChange = { adaptationState = ExperienceAdaptation.pin(adaptationState, it) },
            onRevert = { applyResult(ExperienceAdaptation.revert(adaptationState)) },
            onSuggestL0 = { propose(ExperienceLevel.L0, ExperienceArrangement.Workbench, "Keep the stable baseline without AI or network.") },
            onSuggestL1 = { propose(ExperienceLevel.L1, adaptationState.arrangement, "Highlight the active review while preserving the current arrangement.") },
            onSuggestL2Focus = { propose(ExperienceLevel.L2, ExperienceArrangement.Focus, "Put the selected review task first while preserving its context.") },
            onSuggestL2Review = { propose(ExperienceLevel.L2, ExperienceArrangement.Review, "Bring review evidence forward while preserving task context.") },
            onUpdateDraft = {
                adaptationState = ExperienceAdaptation.contextChanged(
                    adaptationState,
                    adaptationState.continuity.copy(draft = it)
                )
            }
        )
        ExperienceLevelStrip(adaptationState.level)
        if (windowClass == ShowcaseWindowClass.Compact) {
            UniCortexPanel(assistantMode, onSelectAssistantMode)
        }
    }
}

@Composable
private fun SectionHeading(title: String, supporting: String? = null) {
    Column(verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs)) {
        Text(title, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
        if (supporting != null) {
            Text(supporting, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}

@Composable
private fun SummaryCards(
    windowClass: ShowcaseWindowClass,
    onOpenDetail: (DetailSheetItem) -> Unit
) {
    val cards = listOf(
        Triple("Active spaces", "4", "Illustrative examples"),
        Triple("Open priorities", "3", "Needs review"),
        Triple("Pending reviews", "2", "Awaiting a person"),
        Triple("Experience level", "L0", "Stable by default")
    )
    if (windowClass == ShowcaseWindowClass.Expanded) {
        Row(horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)) {
            cards.forEachIndexed { _, (title, value, supporting) ->
                MetricCard(title, value, supporting, Modifier.weight(1f), "$title: $value", onClick = {
                    onOpenDetail(DetailSheetItem(title, "KPI Metric", "$supporting · Current value $value", value, UniSemanticTone.Info))
                })
            }
        }
    } else if (windowClass == ShowcaseWindowClass.Medium) {
        val spotlight = cards.first()
        val pairedTiles = cards.drop(1)
        Column(verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)) {
            MetricCard(
                title = spotlight.first,
                value = spotlight.second,
                supporting = spotlight.third,
                modifier = Modifier.fillMaxWidth(),
                semanticLabel = "${spotlight.first}: ${spotlight.second}",
                variant = UniMetricCardVariant.Emphasized,
                onClick = {
                    onOpenDetail(
                        DetailSheetItem(
                            spotlight.first,
                            "KPI Metric",
                            "${spotlight.third} · Current value ${spotlight.second}",
                            spotlight.second,
                            UniSemanticTone.Info
                        )
                    )
                }
            )
            pairedTiles.chunked(2).forEach { group ->
                Row(horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)) {
                    group.forEach { (title, value, supporting) ->
                        MetricCard(title, value, supporting, Modifier.weight(1f), "$title: $value", onClick = {
                            onOpenDetail(DetailSheetItem(title, "KPI Metric", "$supporting · Current value $value", value, UniSemanticTone.Info))
                        })
                    }
                    if (group.size == 1) Spacer(Modifier.weight(1f))
                }
            }
        }
    } else {
        val spotlight = cards.first()
        val pairedTiles = cards.drop(1)
        val compactSupporting: (String) -> String = { title ->
            when (title) {
                "Active spaces" -> "Examples"
                "Open priorities" -> "Review"
                "Pending reviews" -> "Waiting"
                else -> "Stable"
            }
        }
        Column(verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)) {
            val spotlightSupporting = compactSupporting(spotlight.first)
            MetricCard(
                title = spotlight.first,
                value = spotlight.second,
                supporting = spotlightSupporting,
                modifier = Modifier.fillMaxWidth(),
                semanticLabel = "${spotlight.first}: ${spotlight.second}",
                variant = UniMetricCardVariant.Emphasized,
                onClick = {
                    onOpenDetail(
                        DetailSheetItem(
                            spotlight.first,
                            "KPI Metric",
                            "$spotlightSupporting · Current value ${spotlight.second}",
                            spotlight.second,
                            UniSemanticTone.Info
                        )
                    )
                }
            )
            pairedTiles.chunked(2).forEach { group ->
                Row(horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)) {
                    group.forEach { (title, value, _) ->
                        val supporting = compactSupporting(title)
                        MetricCard(
                            title = title,
                            value = value,
                            supporting = supporting,
                            modifier = Modifier.weight(1f),
                            semanticLabel = "$title: $value",
                            variant = UniMetricCardVariant.Compact,
                            onClick = {
                                onOpenDetail(DetailSheetItem(title, "KPI Metric", "$supporting · Current value $value", value, UniSemanticTone.Info))
                            }
                        )
                    }
                    if (group.size == 1) Spacer(Modifier.weight(1f))
                }
            }
        }
    }
}

@Composable
private fun MetricCard(
    title: String,
    value: String,
    supporting: String,
    modifier: Modifier,
    semanticLabel: String,
    variant: UniMetricCardVariant = UniMetricCardVariant.Standard,
    onClick: (() -> Unit)? = null
) {
    val semantic = UniTheme.semanticColors
    val cardModifier = if (onClick != null) {
        modifier.clip(RoundedCornerShape(UniDimensions.RadiusLg)).clickable(role = Role.Button, onClick = onClick)
    } else {
        modifier
    }
    UniMetricCard(
        label = title,
        value = value,
        supporting = supporting,
        modifier = cardModifier,
        accent = when (title) {
            "Active spaces" -> MaterialTheme.colorScheme.primary
            "Open priorities" -> semantic.warning
            "Pending reviews" -> semantic.indigo
            else -> semantic.rose
        },
        semanticLabel = semanticLabel,
        variant = variant,
        glyph = when (title) {
            "Active spaces" -> UniMetricGlyph.Grid
            "Open priorities" -> UniMetricGlyph.Alert
            "Pending reviews" -> UniMetricGlyph.Clock
            else -> UniMetricGlyph.Layers
        }
    )
}

@Composable
private fun ShowcaseAreaChart() {
    val seriesOptions = remember {
        listOf(
            UniChartSeries(
                rangeLabel = "7D",
                headlineValue = "98.4%",
                deltaLabel = "+4.2%",
                deltaPositive = true,
                points = listOf(
                    UniChartPoint("Mon", 91f, "91.0%"),
                    UniChartPoint("Tue", 93f, "93.0%"),
                    UniChartPoint("Wed", 92f, "92.0%"),
                    UniChartPoint("Thu", 95f, "95.0%"),
                    UniChartPoint("Fri", 96f, "96.0%"),
                    UniChartPoint("Sat", 97f, "97.0%"),
                    UniChartPoint("Sun", 98.4f, "98.4%")
                )
            ),
            UniChartSeries(
                rangeLabel = "30D",
                headlineValue = "96.8%",
                deltaLabel = "+6.1%",
                deltaPositive = true,
                points = listOf(
                    UniChartPoint("W1", 89f, "89.0%"),
                    UniChartPoint("W2", 92f, "92.0%"),
                    UniChartPoint("W3", 94.5f, "94.5%"),
                    UniChartPoint("W4", 96.8f, "96.8%")
                )
            ),
            UniChartSeries(
                rangeLabel = "90D",
                headlineValue = "94.2%",
                deltaLabel = "+9.8%",
                deltaPositive = true,
                points = listOf(
                    UniChartPoint("M1", 84.4f, "84.4%"),
                    UniChartPoint("M2", 90.1f, "90.1%"),
                    UniChartPoint("M3", 94.2f, "94.2%")
                )
            )
        )
    }
    UniAreaChartCard(
        title = "Workspace readiness trend · Interactive",
        seriesOptions = seriesOptions
    )
}

@Composable
private fun WorkspacePulse(
    modifier: Modifier = Modifier,
    reducedMotion: Boolean = false
) {
    val semantic = UniTheme.semanticColors
    UniPanel("Workspace pulse", modifier, "Recent activity across this local showcase") {
        Row(
            Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            UniCountUpText(
                targetValue = 98,
                format = { "$it% health" },
                reducedMotion = reducedMotion,
                style = MaterialTheme.typography.titleMedium,
                color = MaterialTheme.colorScheme.onSurface
            )
            UniStatusBadge("Tabular KPI", tint = semantic.indigo)
        }
        val guideColor = MaterialTheme.colorScheme.outlineVariant
        val primaryAccent = MaterialTheme.colorScheme.primary
        Canvas(
            Modifier.fillMaxWidth().height(112.dp)
                .semantics { contentDescription = "Illustrative workspace activity trend, rising toward the present" }
        ) {
            val points = listOf(0.78f, 0.62f, 0.68f, 0.38f, 0.52f, 0.29f, 0.34f, 0.18f)
            val coords = points.mapIndexed { index, value ->
                androidx.compose.ui.geometry.Offset(
                    x = size.width * index / (points.lastIndex.coerceAtLeast(1)),
                    y = size.height * value
                )
            }
            // Subtle horizontal guide lines
            listOf(0.25f, 0.55f, 0.85f).forEach { ratio ->
                val y = size.height * ratio
                drawLine(
                    color = guideColor,
                    start = androidx.compose.ui.geometry.Offset(0f, y),
                    end = androidx.compose.ui.geometry.Offset(size.width, y),
                    strokeWidth = 1.dp.toPx()
                )
            }
            val linePath = Path().apply {
                coords.forEachIndexed { index, pt ->
                    if (index == 0) {
                        moveTo(pt.x, pt.y)
                    } else {
                        val prev = coords[index - 1]
                        val midX = (prev.x + pt.x) / 2f
                        cubicTo(midX, prev.y, midX, pt.y, pt.x, pt.y)
                    }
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
                    colors = listOf(
                        semantic.coralSoft.copy(alpha = 0.72f),
                        semantic.atmosphericPeach.copy(alpha = 0.32f),
                        androidx.compose.ui.graphics.Color.Transparent
                    )
                )
            )
            drawPath(
                linePath,
                brush = Brush.horizontalGradient(
                    colors = listOf(semantic.warning, primaryAccent, semantic.indigo)
                ),
                style = Stroke(width = 3.dp.toPx())
            )
            val last = coords.last()
            drawCircle(color = semantic.indigo.copy(alpha = 0.22f), radius = 9.dp.toPx(), center = last)
            drawCircle(color = semantic.indigo, radius = 4.5.dp.toPx(), center = last)
        }
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Text("Earlier", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text("Now", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        UniStatusBadge("Illustrative trend", tint = semantic.indigo)
    }
}

@Composable
private fun AttentionPanel(
    modifier: Modifier,
    prioritiesOpened: Boolean,
    reducedMotion: Boolean,
    onOpenPriorities: () -> Unit,
    onOpenDetail: (DetailSheetItem) -> Unit,
    onActionApplied: (String, () -> Unit) -> Unit
) {
    val semantic = UniTheme.semanticColors
    var batchApproved by rememberSaveable { mutableStateOf(false) }
    Column(modifier = modifier, verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)) {
        UniPanel("Attention & next steps", Modifier.fillMaxWidth(), "Ranked for review · no automatic action") {
            UniAttentionItem(
                title = "2 proposals need review",
                detail = "Compare the change and its stated reason.",
                severity = "Review",
                tint = semantic.warning,
                modifier = Modifier.clip(RoundedCornerShape(UniDimensions.RadiusSm)).clickable(role = Role.Button) {
                    onOpenDetail(DetailSheetItem("2 proposals need review", "Attention", "Compare the change and its stated reason.", "Review", UniSemanticTone.Warning, "intelligence"))
                }
            )
            UniAttentionItem(
                title = "1 workspace has stale context",
                detail = "Refresh its source before planning.",
                severity = "Stale",
                tint = semantic.indigo,
                modifier = Modifier.clip(RoundedCornerShape(UniDimensions.RadiusSm)).clickable(role = Role.Button) {
                    onOpenDetail(DetailSheetItem("1 workspace has stale context", "Attention", "Refresh its source before planning.", "Stale", UniSemanticTone.Info, "workspace"))
                }
            )
            UniAttentionItem(
                title = "Accessibility check is incomplete",
                detail = "Large text and focus order need evidence.",
                severity = "Open",
                tint = semantic.rose,
                modifier = Modifier.clip(RoundedCornerShape(UniDimensions.RadiusSm)).clickable(role = Role.Button) {
                    onOpenDetail(DetailSheetItem("Accessibility check is incomplete", "Attention", "Large text and focus order need evidence.", "Open", UniSemanticTone.Danger, "system"))
                }
            )
            UniActionButton(if (prioritiesOpened) "Review queue opened" else "Open review queue", onClick = onOpenPriorities)
            UniHoldToConfirmButton(
                label = if (batchApproved) "Batch approved" else "Hold to approve batch",
                onConfirmed = {
                    batchApproved = true
                    onActionApplied("Batch review") { batchApproved = false }
                },
                enabled = !batchApproved,
                reducedMotion = reducedMotion,
                tone = UniSemanticTone.Success,
                modifier = Modifier.fillMaxWidth().testTag("overview-hold-confirm")
            )
        }
        UniSignalTriageCard(
            entries = listOf(
                UniSignalTriageEntry("Low Stock: Vivo Y29 & Realme C63", "12 models below 3-day cover", "Reorder", semantic.danger, aiHandled = false),
                UniSignalTriageEntry("Distributor Due: Vivo India", "₹ 2,00,000 settlement window", "Due 2d", semantic.warning, aiHandled = false),
                UniSignalTriageEntry("Expiring Warranty Claims", "5 service jobs need sign-off", "Review", semantic.indigo, aiHandled = false),
                UniSignalTriageEntry("Token contrast verified", "42 WCAG pairs passed automatically.", "Done", semantic.success, aiHandled = true),
                UniSignalTriageEntry("Routine layout check", "No overflow detected across breakpoints.", "Synced", semantic.success, aiHandled = true)
            ),
            onEntryClick = { entry ->
                onOpenDetail(
                    DetailSheetItem(
                        title = entry.title,
                        category = "Signal Triage",
                        detail = entry.detail,
                        statusLabel = entry.severity,
                        tone = if (entry.aiHandled) UniSemanticTone.Success else UniSemanticTone.Warning
                    )
                )
            }
        )
        UniIntentThreadCard(
            activePhase = UniIntentThreadPhase.DraftingPlan,
            evidenceSummary = "42 WCAG contrast pairs & 14 conformance checks passed",
            reducedMotion = reducedMotion
        )
    }
}

@Composable
private fun ActiveSpaces(
    windowClass: ShowcaseWindowClass,
    onOpenDetail: (DetailSheetItem) -> Unit
) {
    Column(verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)) {
        SectionHeading("Active spaces", "Synthetic examples show how shared contracts can host different work.")
        val spaces = listOf(
            Triple("UniDesign", "Design system · Active", "overview"),
            Triple("UniCortex", "Intelligence · Review", "intelligence"),
            Triple("UniForge", "Engineering · Stable", "workspace"),
            Triple("Uni ecosystem", "Example space · Not connected", "apps")
        )
        val groups = if (windowClass == ShowcaseWindowClass.Expanded) listOf(spaces) else spaces.chunked(2)
        groups.forEach { group ->
            Row(horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)) {
                group.forEach { (title, detail, destination) ->
                    SpaceTile(title, detail, Modifier.weight(1f)) {
                        onOpenDetail(
                            DetailSheetItem(
                                title = title,
                                category = "Active Space",
                                detail = detail,
                                statusLabel = "Active",
                                tone = UniSemanticTone.Success,
                                destinationId = destination
                            )
                        )
                    }
                }
                if (group.size == 1 && windowClass != ShowcaseWindowClass.Expanded) Spacer(Modifier.weight(1f))
            }
        }
    }
}

@Composable
private fun SpaceTile(title: String, detail: String, modifier: Modifier, onClick: () -> Unit) {
    val isRtl = LocalLayoutDirection.current == LayoutDirection.Rtl
    val arrowTint = MaterialTheme.colorScheme.primary
    Surface(
        modifier = modifier
            .heightIn(min = 76.dp)
            .semantics(mergeDescendants = true) { contentDescription = "$title. $detail" }
            .clickable(role = Role.Button, onClick = onClick),
        color = MaterialTheme.colorScheme.surface,
        shape = RoundedCornerShape(UniDimensions.RadiusLg),
        border = androidx.compose.foundation.BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
        tonalElevation = 0.dp
    ) {
        Row(
            Modifier.fillMaxWidth().padding(UniDimensions.SpaceMd),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)
        ) {
            Box(
                Modifier
                    .size(40.dp)
                    .clip(RoundedCornerShape(UniDimensions.RadiusMd))
                    .background(MaterialTheme.colorScheme.primaryContainer)
                    .clearAndSetSemantics {},
                contentAlignment = Alignment.Center
            ) { Text(title.take(1), color = MaterialTheme.colorScheme.onPrimaryContainer, fontWeight = FontWeight.Bold) }
            Column(Modifier.weight(1f)) {
                Text(title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold, maxLines = 1, overflow = TextOverflow.Ellipsis)
                Text(detail, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, maxLines = 2, overflow = TextOverflow.Ellipsis)
            }
            Canvas(Modifier.size(16.dp)) {
                val strokePx = 1.75.dp.toPx()
                val startX = if (isRtl) size.width * 0.85f else size.width * 0.15f
                val tipX = if (isRtl) size.width * 0.15f else size.width * 0.85f
                val midY = size.height * 0.5f
                val headOffset = size.width * 0.28f * (if (isRtl) 1f else -1f)
                drawLine(
                    color = arrowTint,
                    start = Offset(startX, midY),
                    end = Offset(tipX, midY),
                    strokeWidth = strokePx,
                    cap = StrokeCap.Round
                )
                drawLine(
                    color = arrowTint,
                    start = Offset(tipX + headOffset, midY - size.height * 0.28f),
                    end = Offset(tipX, midY),
                    strokeWidth = strokePx,
                    cap = StrokeCap.Round
                )
                drawLine(
                    color = arrowTint,
                    start = Offset(tipX + headOffset, midY + size.height * 0.28f),
                    end = Offset(tipX, midY),
                    strokeWidth = strokePx,
                    cap = StrokeCap.Round
                )
            }
        }
    }
}

@Composable
private fun QuickInsights() {
    val semantic = UniTheme.semanticColors
    UniPanel("Quick insights", supportingText = "Evidence-linked observations from showcase fixtures") {
        UniDataRow("Task context survives reflow", "Stable reference · compact to expanded", "Ready", "Verified", statusTint = semantic.success)
        UniDataRow("Proposal needs a fresh check", "Source changed after the preview", "Review", "Pending", statusTint = semantic.warning)
        UniDataRow("No host action has run", "This showcase has no product connection", "L0", "Stable", statusTint = MaterialTheme.colorScheme.secondary)
    }
}

@Composable
private fun ExperienceLevelStrip(activeLevel: ExperienceLevel) {
    val compactScale = LocalDensity.current.fontScale < 1.4f
    UniPanel("Experience level", supportingText = "Current governed showcase state") {
        Row(horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)) {
            listOf("L0" to "Stable", "L1" to "Assistive", "L2" to "Bounded", "L3" to "Composed").forEachIndexed { index, (level, label) ->
                val active = when (index) {
                    0 -> activeLevel == ExperienceLevel.L0
                    1 -> activeLevel == ExperienceLevel.L1
                    2 -> activeLevel == ExperienceLevel.L2
                    else -> false
                }
                Surface(
                    modifier = Modifier.weight(1f).heightIn(min = 52.dp)
                        .semantics { contentDescription = "$level $label${if (active) ", current level" else ""}" },
                    color = if (active) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surfaceVariant,
                    shape = RoundedCornerShape(UniDimensions.RadiusMd)
                ) {
                    Column(
                        Modifier.fillMaxWidth().padding(UniDimensions.SpaceSm),
                        horizontalAlignment = Alignment.CenterHorizontally,
                        verticalArrangement = Arrangement.spacedBy(2.dp)
                    ) {
                        Text(
                            level,
                            style = MaterialTheme.typography.labelLarge,
                            fontWeight = FontWeight.Bold,
                            maxLines = if (compactScale) 1 else 3,
                            softWrap = !compactScale,
                            overflow = TextOverflow.Ellipsis
                        )
                        Text(
                            label,
                            style = MaterialTheme.typography.labelSmall,
                            maxLines = if (compactScale) 1 else 3,
                            softWrap = !compactScale,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                }
            }
        }
        Text(
            "L3 composition is a future governed capability; no generated layout is active here.",
            style = MaterialTheme.typography.bodySmall,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
    }
}

@Composable
private fun UniCortexPanel(mode: String, onModeSelected: (String) -> Unit) {
    val semantic = UniTheme.semanticColors
    val focusManager = LocalFocusManager.current
    var askInput by rememberSaveable { mutableStateOf("") }
    var activePrompt by rememberSaveable { mutableStateOf<String?>(null) }

    UniPanel(
        title = "UniCortex",
        modifier = Modifier
            .fillMaxWidth()
            .semantics { paneTitle = "UniCortex assistant" },
        supportingText = "Contextual intelligence · host-controlled"
    ) {
        ModeSelector(mode, onModeSelected)
        Surface(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(UniDimensions.RadiusMd),
            color = semantic.atmosphericPeach.copy(alpha = 0.45f),
            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
        ) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceSm),
                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Box(
                    Modifier
                        .size(28.dp)
                        .clip(RoundedCornerShape(UniDimensions.RadiusSm))
                        .background(MaterialTheme.colorScheme.primaryContainer),
                    contentAlignment = Alignment.Center
                ) {
                    UniNavDestinationIcon(
                        ShowcaseDestination.Intelligence,
                        MaterialTheme.colorScheme.primary,
                        modifier = Modifier.size(16.dp)
                    )
                }
                Text(
                    text = "Editorial context · Local L0–L2 preview",
                    modifier = Modifier.weight(1f),
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onSurface
                )
            }
        }
        Text(
            when (mode) {
                "Plan" -> "Review a proposed path before handing it to the host."
                "Run" -> "Run hands off an approved intent. The host decides and confirms the outcome."
                else -> "Ask about this workspace using only the context shown here."
            },
            style = MaterialTheme.typography.bodyMedium
        )
        listOf("Summarize workspace health", "Show pending reviews", "Explain the L0–L3 levels").forEach { prompt ->
            val selectedPrompt = activePrompt == prompt
            Surface(
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(min = 48.dp)
                    .clip(RoundedCornerShape(UniDimensions.RadiusMd))
                    .semantics { selected = selectedPrompt }
                    .clickable(role = Role.Button) { activePrompt = prompt },
                color = if (selectedPrompt) MaterialTheme.colorScheme.primaryContainer else MaterialTheme.colorScheme.surfaceVariant,
                shape = RoundedCornerShape(UniDimensions.RadiusMd),
                border = if (selectedPrompt) BorderStroke(1.dp, MaterialTheme.colorScheme.primary.copy(alpha = 0.35f)) else null
            ) {
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceSm),
                    contentAlignment = Alignment.CenterStart
                ) {
                    Text(
                        prompt,
                        style = MaterialTheme.typography.bodySmall,
                        color = if (selectedPrompt) MaterialTheme.colorScheme.onPrimaryContainer else MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
            }
        }
        if (activePrompt != null) {
            val previewResponse = when (activePrompt) {
                "Summarize workspace health" -> "Workspace health is 98% across 4 illustrative spaces with 0 host mutations."
                "Show pending reviews" -> "2 proposals and 1 stale context item are queued in Attention & next steps."
                "Explain the L0–L3 levels" -> "L0 is offline baseline, L1 highlights context, L2 proposes bounded reflow, L3 is governed future composition."
                else -> "Prepared \"$activePrompt\" in $mode mode. Host confirmation is required before any action."
            }
            Surface(
                modifier = Modifier
                    .fillMaxWidth()
                    .testTag("unicortex-prompt-response"),
                color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.6f),
                shape = RoundedCornerShape(UniDimensions.RadiusMd),
                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
            ) {
                Text(
                    text = previewResponse,
                    modifier = Modifier.padding(UniDimensions.SpaceMd),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurface
                )
            }
        }
        Surface(
            modifier = Modifier
                .fillMaxWidth()
                .heightIn(min = 48.dp),
            color = MaterialTheme.colorScheme.surface,
            shape = RoundedCornerShape(UniDimensions.RadiusXl),
            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
        ) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceSm),
                contentAlignment = Alignment.CenterStart
            ) {
                if (askInput.isEmpty()) {
                    Text(
                        "Ask UniCortex…",
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        style = MaterialTheme.typography.bodyMedium
                    )
                }
                BasicTextField(
                    value = askInput,
                    onValueChange = { askInput = it },
                    singleLine = true,
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Send),
                    keyboardActions = KeyboardActions(
                        onSend = {
                            if (askInput.isNotBlank()) {
                                activePrompt = askInput.trim()
                                askInput = ""
                                focusManager.clearFocus()
                            }
                        }
                    ),
                    textStyle = MaterialTheme.typography.bodyMedium.copy(
                        color = MaterialTheme.colorScheme.onSurface
                    ),
                    cursorBrush = SolidColor(MaterialTheme.colorScheme.primary),
                    modifier = Modifier
                        .fillMaxWidth()
                        .testTag("unicortex-ask-input")
                        .semantics { contentDescription = "Ask UniCortex" }
                )
            }
        }
        UniStatusBadge("No host action taken", tone = UniSemanticTone.Neutral)
    }
}

@Composable
private fun ModeSelector(mode: String, onModeSelected: (String) -> Unit) {
    Row(
        Modifier.fillMaxWidth().clip(RoundedCornerShape(UniDimensions.RadiusXl))
            .background(MaterialTheme.colorScheme.surfaceVariant).padding(3.dp),
        horizontalArrangement = Arrangement.spacedBy(2.dp)
    ) {
        listOf("Ask", "Plan", "Run").forEach { label ->
            val selected = label == mode
            Surface(
                modifier = Modifier.weight(1f).heightIn(min = 48.dp)
                    .clickable(role = Role.Tab, onClick = { onModeSelected(label) })
                    .semantics { this.selected = selected },
                color = if (selected) MaterialTheme.colorScheme.surface else MaterialTheme.colorScheme.surfaceVariant,
                shape = RoundedCornerShape(UniDimensions.RadiusXl)
            ) {
                Box(contentAlignment = Alignment.Center) {
                    Text(label, style = MaterialTheme.typography.labelLarge,
                        color = if (selected) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}

@Composable
private fun DestinationContent(
    title: String,
    description: String,
    detail: String,
    reducedMotion: Boolean,
    onOpenDetail: (DetailSheetItem) -> Unit,
    onActionApplied: (String, () -> Unit) -> Unit
) {
    val semantic = UniTheme.semanticColors
    Column(verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceLg)) {
        SectionHeading(title, "UniDesign Showcase")
        UniPanel(title, supportingText = description) {
            UniStatusIndicator("Local fixture", detail, tint = MaterialTheme.colorScheme.secondary)
            Text("No external product data or operations are connected.",
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        when (title) {
            "Workspace" -> {
                var showSkeleton by remember { mutableStateOf(false) }
                var syncState by remember { mutableStateOf<UniSyncState>(UniSyncState.Syncing) }
                var syncProgress by remember { mutableStateOf(0.68f) }
                var shakeTrigger by remember { mutableIntStateOf(0) }

                UniPanel("Workspace sync", supportingText = "Offline-first delta queue") {
                    UniSyncProgressRow(
                        title = "Local showcase state",
                        state = syncState,
                        progress = syncProgress,
                        onRetry = {
                            syncState = UniSyncState.Synced
                            syncProgress = 1f
                        },
                        detail = "Room WAL · zero host writes",
                        reducedMotion = reducedMotion,
                        modifier = Modifier.errorShake(shakeTrigger, reducedMotion)
                    )
                    @OptIn(ExperimentalLayoutApi::class)
                    FlowRow(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm),
                        verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
                    ) {
                        UniActionButton(
                            label = "Simulate error",
                            onClick = {
                                syncState = UniSyncState.Failed("Timeout on mock peer")
                                shakeTrigger += 1
                            },
                            variant = UniActionVariant.Secondary
                        )
                        UniActionButton(
                            label = "Mark synced",
                            onClick = {
                                syncState = UniSyncState.Synced
                                syncProgress = 1f
                            },
                            variant = UniActionVariant.Primary
                        )
                    }
                }

                UniPanel("Active work queue", supportingText = "Sample task continuity & loading states") {
                    UniActionButton(
                        label = if (showSkeleton) "Show live rows" else "Preview UniSkeleton",
                        onClick = { showSkeleton = !showSkeleton },
                        variant = UniActionVariant.Secondary
                    )
                    if (showSkeleton) {
                        UniMetricCard(
                            label = "Syncing workspace",
                            value = "...",
                            supporting = "Loading",
                            state = com.unidesign.showcase.ui.components.UniMetricState.Loading,
                            modifier = Modifier.fillMaxWidth()
                        )
                    } else {
                        UniDataRow(
                            "Priority review #01",
                            "Compare L2 proposal & reason",
                            "40%",
                            "Pending",
                            statusTint = semantic.warning,
                            variant = UniDataRowVariant.Actionable,
                            onClick = {
                                onOpenDetail(DetailSheetItem("Priority review #01", "Workspace Task", "Compare L2 proposal & reason", "Pending", UniSemanticTone.Warning))
                            }
                        )
                        UniDataRow(
                            "IMEI stock audit",
                            "312 verified · 12 low cover",
                            "Ready",
                            "Verified",
                            statusTint = semantic.success,
                            variant = UniDataRowVariant.Actionable,
                            onClick = {
                                onOpenDetail(DetailSheetItem("IMEI stock audit", "Workspace Task", "312 verified · 12 low cover", "Verified", UniSemanticTone.Success))
                            }
                        )
                        UniDataRow(
                            "Distributor settlement",
                            "Vivo India · 2-day window",
                            "Due 2d",
                            "Open",
                            statusTint = semantic.indigo,
                            variant = UniDataRowVariant.Actionable,
                            onClick = {
                                onOpenDetail(DetailSheetItem("Distributor settlement", "Workspace Task", "Vivo India · 2-day window", "Open", UniSemanticTone.Info))
                            }
                        )
                    }
                }
            }
            "Intelligence" -> {
                IntelligenceGateColumn(
                    reducedMotion = reducedMotion,
                    onOpenDetail = onOpenDetail,
                    onActionApplied = onActionApplied
                )
            }
            "System" -> {
                var previewOffline by rememberSaveable { mutableStateOf(false) }
                var localReducedMotion by rememberSaveable { mutableStateOf(reducedMotion) }

                UniPanel(
                    title = stringResource(R.string.settings_title),
                    supportingText = "Part 17.3 local showcase settings"
                ) {
                    UniSwitch(
                        checked = localReducedMotion,
                        onCheckedChange = { localReducedMotion = it },
                        label = stringResource(R.string.settings_reduced_motion),
                        reducedMotion = localReducedMotion
                    )
                    UniSwitch(
                        checked = previewOffline,
                        onCheckedChange = { previewOffline = it },
                        label = stringResource(R.string.settings_offline_preview),
                        reducedMotion = localReducedMotion
                    )
                }

                if (previewOffline) {
                    UniStateCard(
                        kind = UniStateKind.Offline,
                        title = "Offline preview active",
                        description = "Showcase continues on L0 baseline with queued deltas.",
                        primaryActionLabel = "Restore online",
                        onPrimaryAction = { previewOffline = false }
                    )
                }

                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)) {
                    UniPanel("Light roles", Modifier.weight(1f), "Validated") {
                        UniCountUpText(47, reducedMotion = localReducedMotion, color = MaterialTheme.colorScheme.primary)
                    }
                    UniPanel("Dark roles", Modifier.weight(1f), "Validated") {
                        UniCountUpText(46, reducedMotion = localReducedMotion, color = semantic.indigo)
                    }
                }
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)) {
                    UniPanel("WCAG pairs", Modifier.weight(1f), ">= 4.5:1") {
                        UniCountUpText(43, reducedMotion = localReducedMotion, color = semantic.success)
                    }
                    UniPanel("L0 baseline", Modifier.weight(1f), "Offline") {
                        UniCountUpText(100, format = { "$it%" }, reducedMotion = localReducedMotion, color = semantic.rose)
                    }
                }
                UniSyncProgressRow(
                    title = "Token registry parity",
                    state = UniSyncState.Synced,
                    progress = 1f,
                    onRetry = {},
                    detail = "Android · Web · Python",
                    reducedMotion = localReducedMotion
                )
                UniDataTable(
                    columns = listOf(
                        UniTableColumn("surface", "Surface", width = 148.dp),
                        UniTableColumn("suite", "Suite", width = 104.dp, numeric = true),
                        UniTableColumn("status", "Status", width = 84.dp, numeric = true)
                    ),
                    rows = listOf(
                        UniTableRowData("android", mapOf("surface" to "Android RMX3998", "suite" to "74/74", "status" to "PASS")),
                        UniTableRowData("web", mapOf("surface" to "Web SDK (TS)", "suite" to "20/20", "status" to "PASS")),
                        UniTableRowData("py", mapOf("surface" to "Python P3/P5/P6", "suite" to "14/14", "status" to "PASS"))
                    )
                )
            }
        }
    }
}

@Composable
private fun IntelligenceExperience(
    windowClass: ShowcaseWindowClass,
    assistantMode: String,
    reducedMotion: Boolean,
    onSelectAssistantMode: (String) -> Unit,
    onOpenDetail: (DetailSheetItem) -> Unit,
    onActionApplied: (String, () -> Unit) -> Unit
) {
    Column(verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceLg)) {
        SectionHeading(
            "Intelligence",
            "Ask, review a plan, then hand an approved intent to its host."
        )
        if (windowClass == ShowcaseWindowClass.Compact) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .testTag("intelligence-phone-stack"),
                verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceLg)
            ) {
                IntelligenceChatWorkspace(
                    assistantMode = assistantMode,
                    reducedMotion = reducedMotion,
                    onActionApplied = onActionApplied,
                    modifier = Modifier.fillMaxWidth()
                )
                UniCortexPanel(assistantMode, onSelectAssistantMode)
                IntelligenceGateColumn(
                    reducedMotion = reducedMotion,
                    onOpenDetail = onOpenDetail,
                    onActionApplied = onActionApplied
                )
            }
        } else {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .testTag("intelligence-tablet-split"),
                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceLg),
                verticalAlignment = Alignment.Top
            ) {
                IntelligenceChatWorkspace(
                    assistantMode = assistantMode,
                    reducedMotion = reducedMotion,
                    onActionApplied = onActionApplied,
                    modifier = Modifier.weight(1.3f)
                )
                Column(
                    modifier = Modifier.weight(0.9f),
                    verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceLg)
                ) {
                    UniCortexPanel(assistantMode, onSelectAssistantMode)
                    IntelligenceGateColumn(
                        reducedMotion = reducedMotion,
                        onOpenDetail = onOpenDetail,
                        onActionApplied = onActionApplied
                    )
                }
            }
        }
    }
}

@Composable
private fun IntelligenceChatWorkspace(
    assistantMode: String,
    reducedMotion: Boolean,
    onActionApplied: (String, () -> Unit) -> Unit,
    modifier: Modifier = Modifier
) {
    val starterPrompts = remember {
        listOf(
            UniAiStarterPrompt(
                id = "stock-runway",
                title = "Check showroom stock runway",
                subtitle = "Identify fast-moving SKUs below 7 days cover",
                tag = "Stock"
            ),
            UniAiStarterPrompt(
                id = "daily-close",
                title = "Summarize today's closing",
                subtitle = "Compare cash, UPI, and pending khata dues",
                tag = "Sales"
            ),
            UniAiStarterPrompt(
                id = "l2-plan",
                title = "Draft L2 restock proposal",
                subtitle = "Prepare host-gated purchase order draft",
                tag = "L2 Plan"
            )
        )
    }

    var isPaused by rememberSaveable { mutableStateOf(false) }
    var composerInput by rememberSaveable { mutableStateOf("") }
    var scanAttachment by rememberSaveable { mutableStateOf<String?>(null) }
    var isVoiceActive by rememberSaveable { mutableStateOf(false) }
    var voiceSeconds by rememberSaveable { mutableIntStateOf(0) }
    var errorMessage by rememberSaveable { mutableStateOf<String?>(null) }
    var activeEvidence by remember { mutableStateOf<UniAiEvidenceItem?>(null) }
    var messages by remember { mutableStateOf<List<UniAiChatMessage>>(emptyList()) }
    var nextId by rememberSaveable { mutableIntStateOf(1) }

    LaunchedEffect(isVoiceActive) {
        if (isVoiceActive) {
            voiceSeconds = 0
            while (isVoiceActive) {
                delay(1000L)
                voiceSeconds += 1
            }
        } else {
            voiceSeconds = 0
        }
    }

    fun buildAssistantReply(promptText: String, mode: String): UniAiChatMessage {
        val replyId = "msg-${nextId++}"
        val evidenceList = listOf(
            UniAiEvidenceItem(
                id = "ev-$replyId-1",
                title = "IMEI Ledger #04",
                source = "Room WAL · Local Snapshot",
                excerpt = "312 verified units in stock; 12 SKUs below 7-day sales velocity threshold.",
                confidenceLabel = "98% match",
                timestamp = "14:22"
            ),
            UniAiEvidenceItem(
                id = "ev-$replyId-2",
                title = "POS Day Book",
                source = "Local Register · Read-Only",
                excerpt = "Today's net receipts total ₹1,48,200 across 19 settled bills with 0 void conflicts.",
                confidenceLabel = "100% local",
                timestamp = "14:20"
            )
        )
        val traceSteps = listOf(
            UniAiToolTraceStep(
                id = "tr-$replyId-1",
                toolName = "inventory.runway",
                statusLabel = "OK",
                durationMs = 18,
                detail = "Scanned 42 active SKUs from local Room snapshot",
                tone = UniSemanticTone.Success
            ),
            UniAiToolTraceStep(
                id = "tr-$replyId-2",
                toolName = "cortex.gate",
                statusLabel = "L2",
                durationMs = 11,
                detail = "Prepared bounded proposal without host mutation",
                tone = UniSemanticTone.Info
            )
        )
        return UniAiChatMessage(
            id = replyId,
            role = UniAiMessageRole.Assistant,
            text = "**Local summary ($mode):** Analyzed **$promptText**. Fast-moving models show tight runway while daily register totals remain balanced.",
            timestamp = "14:22",
            keyValues = listOf(
                UniAiKeyValueMetric("Net Collections", "₹1,48,200", UniSemanticTone.Success),
                UniAiKeyValueMetric("Low Cover SKUs", "12 units", UniSemanticTone.Warning),
                UniAiKeyValueMetric("Host Mutations", "0 (L2 gated)", UniSemanticTone.Info)
            ),
            stockRunways = listOf(
                UniAiStockRunway("Vivo V40", 3, UniSemanticTone.Danger),
                UniAiStockRunway("Redmi Note 14", 6, UniSemanticTone.Warning),
                UniAiStockRunway("iPhone 16", 19, UniSemanticTone.Success)
            ),
            evidence = evidenceList,
            toolTrace = traceSteps,
            proposal = UniAiProposalItem(
                id = "prop-$replyId",
                title = "Reorder 8 units · Vivo V40 Pro",
                summary = "Drafts a purchase order to distributor without committing until host L2 confirmation.",
                impactLabel = "Est. ₹2,56,000 · +14d cover",
                gateLevel = "L2"
            )
        )
    }

    fun submitQuery(rawQuery: String) {
        val trimmed = rawQuery.trim()
        if (trimmed.isEmpty() && scanAttachment == null) return
        val combinedPrompt = buildString {
            if (trimmed.isNotEmpty()) append(trimmed)
            if (!scanAttachment.isNullOrBlank()) {
                if (isNotEmpty()) append(" · ")
                append("Scan: $scanAttachment")
            }
        }
        val userMsg = UniAiChatMessage(
            id = "msg-${nextId++}",
            role = UniAiMessageRole.User,
            text = combinedPrompt,
            timestamp = "14:22"
        )
        messages = messages + userMsg
        composerInput = ""
        scanAttachment = null

        if (isPaused) {
            errorMessage = "AI is paused at L0. Resume AI or view the offline summary."
            return
        }
        if (combinedPrompt.contains("offline", ignoreCase = true) ||
            combinedPrompt.contains("error", ignoreCase = true)
        ) {
            errorMessage = "Simulated network timeout. Local cache remains available."
            return
        }
        errorMessage = null
        messages = messages + buildAssistantReply(combinedPrompt, assistantMode)
    }

    Column(
        modifier = modifier.testTag("intelligence-chat-workspace"),
        verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)
    ) {
        UniAiHeaderStrip(
            isPaused = isPaused,
            onTogglePause = { paused ->
                isPaused = paused
                if (!paused) errorMessage = null
                onActionApplied(if (paused) "AI paused at L0" else "AI resumed") {
                    isPaused = !paused
                }
            },
            reducedMotion = reducedMotion
        )

        if (messages.isEmpty()) {
            UniAiWelcomeEmptyState(
                prompts = starterPrompts,
                onPromptClick = { prompt ->
                    submitQuery(prompt.title)
                }
            )
        } else {
            Column(verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceMd)) {
                messages.forEach { msg ->
                    UniAiMessageBubble(
                        message = msg,
                        onEvidenceClick = { activeEvidence = it },
                        onCopyClick = {
                            onActionApplied("Copied response") {}
                        },
                        onHelpfulClick = { target ->
                            val prev = messages
                            messages = messages.map {
                                if (it.id == target.id) it.copy(isHelpful = !it.isHelpful) else it
                            }
                            onActionApplied(
                                if (!target.isHelpful) "Marked helpful" else "Removed helpful mark"
                            ) { messages = prev }
                        },
                        onRetryClick = { target ->
                            if (isPaused) {
                                errorMessage = "AI is paused at L0. Resume AI or view the offline summary."
                            } else {
                                errorMessage = null
                                messages = messages + buildAssistantReply(target.text, assistantMode)
                            }
                        },
                        reducedMotion = reducedMotion
                    )
                    val proposal = msg.proposal
                    if (proposal != null) {
                        UniAiProposalActionCard(
                            proposal = proposal,
                            onConfirm = {
                                val prev = messages
                                messages = messages.map {
                                    if (it.id == msg.id && it.proposal != null) {
                                        it.copy(proposal = it.proposal.copy(confirmed = true))
                                    } else {
                                        it
                                    }
                                }
                                onActionApplied("Proposal ${proposal.gateLevel} confirmed") {
                                    messages = prev
                                }
                            },
                            onDismiss = {
                                val prev = messages
                                messages = messages.map {
                                    if (it.id == msg.id) it.copy(proposal = null) else it
                                }
                                onActionApplied("Proposal dismissed") {
                                    messages = prev
                                }
                            },
                            reducedMotion = reducedMotion
                        )
                    }
                }
            }
        }

        val currentError = errorMessage
        if (currentError != null) {
            UniAiErrorRetryBanner(
                message = currentError,
                onOfflineSummary = {
                    errorMessage = null
                    messages = messages + buildAssistantReply("Offline Summary", "L0")
                },
                onRetry = {
                    if (!isPaused) {
                        errorMessage = null
                        val lastUser = messages.lastOrNull { it.role == UniAiMessageRole.User }
                        messages = messages + buildAssistantReply(
                            lastUser?.text ?: "Workspace health",
                            assistantMode
                        )
                    }
                }
            )
        }

        UniAiComposerDock(
            input = composerInput,
            onInputChange = { composerInput = it },
            onSend = { submitQuery(composerInput) },
            onScanClick = {
                scanAttachment = "IMEI-8642-091"
            },
            onMicClick = {
                isVoiceActive = true
            },
            scanAttachmentLabel = scanAttachment,
            onClearScanAttachment = { scanAttachment = null },
            isVoiceActive = isVoiceActive,
            voiceDurationSeconds = voiceSeconds,
            onStopVoice = { isVoiceActive = false },
            onSubmitVoice = {
                isVoiceActive = false
                submitQuery("Voice: Check low stock Vivo models")
            },
            reducedMotion = reducedMotion
        )
    }

    val evidenceSheetItem = activeEvidence
    if (evidenceSheetItem != null) {
        UniAiEvidenceModalSheet(
            evidence = evidenceSheetItem,
            onDismiss = { activeEvidence = null }
        )
    }
}

@Composable
private fun IntelligenceGateColumn(
    reducedMotion: Boolean,
    onOpenDetail: (DetailSheetItem) -> Unit,
    onActionApplied: (String, () -> Unit) -> Unit
) {
    val semantic = UniTheme.semanticColors
    var activePhase by remember { mutableStateOf(UniIntentThreadPhase.DraftingPlan) }
    var intentHandedOff by rememberSaveable { mutableStateOf(false) }

    Column(verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceLg)) {
        UniPanel("Intent Thread Controls", supportingText = "Tap any phase to inspect calm progression") {
            Column(verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)) {
                UniIntentThreadPhase.entries.chunked(2).forEach { pair ->
                    Row(
                        Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
                    ) {
                        pair.forEach { phase ->
                            val selected = phase == activePhase
                            val phaseLabel = when (phase) {
                                UniIntentThreadPhase.Parsing -> "1. Parse"
                                UniIntentThreadPhase.CheckingEvidence -> "2. Check"
                                UniIntentThreadPhase.DraftingPlan -> "3. Draft"
                                UniIntentThreadPhase.AwaitingApproval -> "4. Gate"
                            }
                            UniActionButton(
                                label = phaseLabel,
                                onClick = { activePhase = phase },
                                variant = if (selected) UniActionVariant.Primary else UniActionVariant.Secondary,
                                modifier = Modifier
                                    .weight(1f)
                                    .testTag("intelligence-phase-${phase.name}")
                            )
                        }
                    }
                }
            }
        }
        UniIntentThreadCard(
            activePhase = activePhase,
            evidenceSummary = "Host confirmation required before any commit",
            reducedMotion = reducedMotion
        )
        UniHoldToConfirmButton(
            label = if (intentHandedOff) "Intent handed off" else "Hold to hand off intent",
            onConfirmed = {
                intentHandedOff = true
                onActionApplied("Intent handoff") { intentHandedOff = false }
            },
            enabled = !intentHandedOff,
            reducedMotion = reducedMotion,
            tone = UniSemanticTone.Info,
            modifier = Modifier.fillMaxWidth().testTag("intelligence-hold-confirm")
        )
        UniSignalTriageCard(
            entries = listOf(
                UniSignalTriageEntry("Proposal #12 awaiting host gate", "L2 Focus arrangement ready", "Review", semantic.warning, aiHandled = false),
                UniSignalTriageEntry("Context refresh scheduled", "Keep L0 fallback pinned offline", "Info", semantic.indigo, aiHandled = false),
                UniSignalTriageEntry("WCAG contrast gate passed", "42/42 token pairs >= 4.5:1", "Done", semantic.success, aiHandled = true)
            ),
            onEntryClick = { entry ->
                onOpenDetail(
                    DetailSheetItem(
                        title = entry.title,
                        category = "Intelligence Signal",
                        detail = entry.detail,
                        statusLabel = entry.severity,
                        tone = if (entry.aiHandled) UniSemanticTone.Success else UniSemanticTone.Warning
                    )
                )
            }
        )
    }
}

@Composable
private fun AppsWorkspace(onOpenSyntheticDomain: () -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(UniDimensions.SpaceLg)) {
        SectionHeading("Apps", "Synthetic host configurations for the UniDesign foundation")
        UniPanel("Cross-domain portability", supportingText = "No product code, account, service, or data is connected.") {
            Text(
                "Open a second synthetic workspace to inspect the same shell and component contracts with different content and navigation.",
                style = MaterialTheme.typography.bodyMedium
            )
            UniActionButton("Open learning operations specimen", onClick = onOpenSyntheticDomain)
        }
    }
}

@Composable
private fun UniNavDestinationIcon(
    destination: ShowcaseDestination,
    tint: Color,
    modifier: Modifier = Modifier.size(20.dp)
) {
    Canvas(modifier = modifier) {
        val u = size.minDimension / 24f
        val stroke = Stroke(
            width = 1.75.dp.toPx(),
            cap = StrokeCap.Round,
            join = StrokeJoin.Round
        )
        when (destination) {
            ShowcaseDestination.Overview -> {
                val house = Path().apply {
                    moveTo(3f * u, 10.5f * u)
                    lineTo(12f * u, 3f * u)
                    lineTo(21f * u, 10.5f * u)
                    moveTo(5f * u, 9.2f * u)
                    lineTo(5f * u, 20f * u)
                    lineTo(19f * u, 20f * u)
                    lineTo(19f * u, 9.2f * u)
                }
                drawPath(house, color = tint, style = stroke)
                val door = Path().apply {
                    moveTo(9.5f * u, 20f * u)
                    lineTo(9.5f * u, 14f * u)
                    lineTo(14.5f * u, 14f * u)
                    lineTo(14.5f * u, 20f * u)
                }
                drawPath(door, color = tint, style = stroke)
            }
            ShowcaseDestination.Workspace -> {
                val tileSize = Size(7.8f * u, 7.8f * u)
                val radius = CornerRadius(2.2f * u, 2.2f * u)
                listOf(
                    Offset(3.2f * u, 3.2f * u),
                    Offset(13f * u, 3.2f * u),
                    Offset(3.2f * u, 13f * u),
                    Offset(13f * u, 13f * u)
                ).forEach { topLeft ->
                    drawRoundRect(
                        color = tint,
                        topLeft = topLeft,
                        size = tileSize,
                        cornerRadius = radius,
                        style = stroke
                    )
                }
            }
            ShowcaseDestination.Apps -> {
                val topDiamond = Path().apply {
                    moveTo(12f * u, 3f * u)
                    lineTo(20.5f * u, 7.5f * u)
                    lineTo(12f * u, 12f * u)
                    lineTo(3.5f * u, 7.5f * u)
                    close()
                }
                drawPath(topDiamond, color = tint, style = stroke)
                val midLayer = Path().apply {
                    moveTo(3.5f * u, 12.2f * u)
                    lineTo(12f * u, 16.5f * u)
                    lineTo(20.5f * u, 12.2f * u)
                }
                drawPath(midLayer, color = tint, style = stroke)
                val bottomLayer = Path().apply {
                    moveTo(3.5f * u, 16.8f * u)
                    lineTo(12f * u, 21f * u)
                    lineTo(20.5f * u, 16.8f * u)
                }
                drawPath(bottomLayer, color = tint, style = stroke)
            }
            ShowcaseDestination.Intelligence -> {
                val star = Path().apply {
                    moveTo(12f * u, 2.8f * u)
                    quadraticTo(12f * u, 12f * u, 21.2f * u, 12f * u)
                    quadraticTo(12f * u, 12f * u, 12f * u, 21.2f * u)
                    quadraticTo(12f * u, 12f * u, 2.8f * u, 12f * u)
                    quadraticTo(12f * u, 12f * u, 12f * u, 2.8f * u)
                    close()
                }
                drawPath(star, color = tint, style = stroke)
                drawCircle(color = tint, radius = 1.3f * u, center = Offset(18.5f * u, 5.5f * u))
            }
            ShowcaseDestination.System -> {
                val center = Offset(12f * u, 12f * u)
                drawCircle(color = tint, radius = 7.2f * u, center = center, style = stroke)
                drawCircle(color = tint, radius = 2.7f * u, center = center, style = stroke)
                for (deg in 0 until 360 step 60) {
                    val rad = Math.toRadians(deg.toDouble())
                    val cos = kotlin.math.cos(rad).toFloat()
                    val sin = kotlin.math.sin(rad).toFloat()
                    drawLine(
                        color = tint,
                        start = Offset(center.x + 7.2f * u * cos, center.y + 7.2f * u * sin),
                        end = Offset(center.x + 10.2f * u * cos, center.y + 10.2f * u * sin),
                        strokeWidth = stroke.width,
                        cap = StrokeCap.Round
                    )
                }
            }
        }
    }
}
