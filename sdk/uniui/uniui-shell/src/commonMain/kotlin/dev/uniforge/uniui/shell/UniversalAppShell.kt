package dev.uniforge.uniui.shell

import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.spring
import androidx.compose.runtime.getValue
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.exclude
import androidx.compose.foundation.layout.ime
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.DrawerState
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalDrawerSheet
import androidx.compose.material3.ModalNavigationDrawer
import androidx.compose.material3.NavigationRail
import androidx.compose.material3.NavigationRailItem
import androidx.compose.material3.NavigationRailItemDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalLayoutDirection
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.paneTitle
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import dev.uniforge.uniui.tokens.LocalUniStyle
import dev.uniforge.uniui.tokens.UniDimensions
import dev.uniforge.uniui.tokens.UniElevation
import dev.uniforge.uniui.tokens.UniMotion
import dev.uniforge.uniui.tokens.UniTheme
import kotlinx.coroutines.launch

/** Shared adaptive window classes; independent of any showcase or product domain. */
enum class UniWindowClass { Compact, Medium, Expanded }

/**
 * Product-neutral navigation contract. Domain identity and authorization remain host-owned.
 */
data class UniversalNavigationItem(
    val id: String,
    val label: String,
    val iconLabel: String = "•",
    val section: String? = null,
    val badge: String? = null,
    val icon: (@Composable (tint: Color) -> Unit)? = null
)

@Composable
private fun NavItemIcon(item: UniversalNavigationItem, tint: Color) {
    Box(Modifier.clearAndSetSemantics {}) {
        if (item.icon != null) {
            item.icon.invoke(tint)
        } else {
            Text(
                text = item.iconLabel,
                color = tint,
                style = MaterialTheme.typography.titleSmall
            )
        }
    }
}

/**
 * Responsive shared shell for Uni products.
 *
 * Header and contextualPanel are optional product-owned slots. At wide widths the panel
 * sits beside the workspace; at narrower widths it stacks below it. The host owns scrolling,
 * destination state, business data and all action semantics.
 */
@Composable
fun UniversalAppShell(
    windowClass: UniWindowClass,
    navigationItems: List<UniversalNavigationItem>,
    selectedDestinationId: String,
    onDestinationSelected: (String) -> Unit,
    modifier: Modifier = Modifier,
    header: (@Composable () -> Unit)? = null,
    contextualPanel: (@Composable () -> Unit)? = null,
    contextualPanelWidth: Dp = 300.dp,
    contextualPanelMinWorkspaceWidth: Dp = 420.dp,
    navigationHeader: (@Composable () -> Unit)? = null,
    navigationFooter: (@Composable () -> Unit)? = null,
    drawerState: DrawerState? = null,
    content: @Composable () -> Unit
) {
    val compact = windowClass == UniWindowClass.Compact
    val expanded = windowClass == UniWindowClass.Expanded
    val scope = rememberCoroutineScope()

    val shellSurface: @Composable () -> Unit = {
        val uniStyle = LocalUniStyle.current
        val compactScale = LocalDensity.current.fontScale < 1.4f
        Surface(
            modifier = modifier.fillMaxSize().windowInsetsPadding(WindowInsets.safeDrawing.exclude(WindowInsets.ime)),
            color = uniStyle.colors.surfaceSubtle,
            contentColor = uniStyle.colors.onSurface,
        ) {
            Row(
                Modifier.fillMaxSize().padding(
                    if (expanded) UniDimensions.SpaceXl else UniDimensions.SpaceLg
                ),
                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXl)
            ) {
                if (expanded) {
                    SideNavigationPanel(
                        navigationItems = navigationItems,
                        selectedDestinationId = selectedDestinationId,
                        onDestinationSelected = onDestinationSelected,
                        itemTagPrefix = "navigation-",
                        navigationHeader = navigationHeader,
                        navigationFooter = navigationFooter,
                        modifier = Modifier.width(216.dp).fillMaxHeight()
                    )
                } else if (!compact) {
                    NavigationRail(
                        containerColor = MaterialTheme.colorScheme.surface
                    ) {
                        navigationItems.forEach { item ->
                            val itemSelected = selectedDestinationId == item.id
                            NavigationRailItem(
                                selected = itemSelected,
                                onClick = { onDestinationSelected(item.id) },
                                modifier = Modifier.testTag("navigation-${item.id}"),
                                icon = {
                                    NavItemIcon(
                                        item,
                                        if (itemSelected) MaterialTheme.colorScheme.primary
                                        else MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                },
                                label = {
                                    Text(
                                        item.label,
                                        maxLines = if (compactScale) 1 else 3,
                                        softWrap = !compactScale,
                                        overflow = TextOverflow.Ellipsis
                                    )
                                },
                                colors = NavigationRailItemDefaults.colors(
                                    indicatorColor = MaterialTheme.colorScheme.primaryContainer,
                                    selectedIconColor = MaterialTheme.colorScheme.primary,
                                    selectedTextColor = MaterialTheme.colorScheme.primary,
                                    unselectedIconColor = MaterialTheme.colorScheme.onSurfaceVariant,
                                    unselectedTextColor = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            )
                        }
                    }
                }
                Column(Modifier.weight(1f).fillMaxSize()) {
                    if (header != null) {
                        Box(Modifier.fillMaxWidth()) { header() }
                    }
                    BoxWithConstraints(Modifier.weight(1f).fillMaxWidth()) {
                        val panel = contextualPanel
                        val maxWorkspaceHeight = maxHeight
                        if (panel != null &&
                            maxWidth >= contextualPanelWidth + contextualPanelMinWorkspaceWidth
                        ) {
                            Row(
                                Modifier.fillMaxSize(),
                                horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXl)
                            ) {
                                Box(Modifier.weight(1f).fillMaxSize()) { content() }
                                Box(Modifier.width(contextualPanelWidth).testTag("contextual-panel-side")) { panel() }
                            }
                        } else {
                            Column(Modifier.fillMaxSize()) {
                                Box(Modifier.weight(1f).fillMaxWidth()) { content() }
                                if (panel != null) {
                                    Box(
                                        Modifier
                                            .fillMaxWidth()
                                            .heightIn(max = maxWorkspaceHeight * 0.40f)
                                            .verticalScroll(rememberScrollState())
                                            .testTag("contextual-panel-stacked")
                                    ) { panel() }
                                }
                            }
                        }
                    }
                    if (compact) {
                        val semantic = UniTheme.semanticColors
                        val pillContainerColor = if (semantic.isDark) {
                            semantic.surfaceRaised
                        } else {
                            MaterialTheme.colorScheme.surface
                        }
                        val pillBorderColor = if (semantic.isDark) {
                            semantic.borderStrong
                        } else {
                            MaterialTheme.colorScheme.outlineVariant
                        }
                        val activePillColor = if (semantic.isDark) {
                            semantic.coralSoft
                        } else {
                            MaterialTheme.colorScheme.primaryContainer
                        }

                        Box(
                            Modifier
                                .fillMaxWidth()
                                .padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceSm)
                        ) {
                            Surface(
                                modifier = Modifier.fillMaxWidth(),
                                shape = RoundedCornerShape(28.dp),
                                shadowElevation = UniElevation.Raised,
                                border = BorderStroke(1.dp, pillBorderColor),
                                color = pillContainerColor
                            ) {
                                Row(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .padding(horizontal = UniDimensions.SpaceXs, vertical = UniDimensions.SpaceXs),
                                    horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceXs),
                                    verticalAlignment = Alignment.CenterVertically
                                ) {
                                    navigationItems.forEach { item ->
                                        val itemSelected = selectedDestinationId == item.id
                                        val itemPillColor by animateColorAsState(
                                            targetValue = if (itemSelected) activePillColor else Color.Transparent,
                                            animationSpec = spring(
                                                stiffness = UniMotion.PillStiffness,
                                                dampingRatio = UniMotion.PillDampingRatio
                                            ),
                                            label = "compact-nav-pill-${item.id}"
                                        )
                                        val contentTint = if (itemSelected) {
                                            if (semantic.isDark) semantic.onCoralSoft else MaterialTheme.colorScheme.primary
                                        } else {
                                            MaterialTheme.colorScheme.onSurfaceVariant
                                        }
                                        val itemShape = RoundedCornerShape(22.dp)

                                        Column(
                                            modifier = Modifier
                                                .weight(1f)
                                                .defaultMinSize(minHeight = 48.dp)
                                                .clip(itemShape)
                                                .background(itemPillColor)
                                                .testTag("navigation-${item.id}")
                                                .semantics(mergeDescendants = true) {
                                                    contentDescription = item.label
                                                    this[androidx.compose.ui.semantics.SemanticsProperties.Text] =
                                                        listOf(androidx.compose.ui.text.AnnotatedString(item.label))
                                                }
                                                .selectable(
                                                    selected = itemSelected,
                                                    onClick = { onDestinationSelected(item.id) },
                                                    role = Role.Tab
                                                )
                                                .padding(horizontal = UniDimensions.SpaceXs, vertical = 6.dp),
                                            horizontalAlignment = Alignment.CenterHorizontally,
                                            verticalArrangement = Arrangement.Center
                                        ) {
                                            NavItemIcon(item = item, tint = contentTint)
                                            if (itemSelected) {
                                                Spacer(Modifier.height(2.dp))
                                                Text(
                                                    text = item.label,
                                                    color = contentTint,
                                                    style = MaterialTheme.typography.labelSmall.copy(
                                                        fontSize = 10.sp,
                                                        letterSpacing = 0.sp,
                                                        fontWeight = FontWeight.SemiBold
                                                    ),
                                                    maxLines = 1,
                                                    softWrap = false,
                                                    overflow = TextOverflow.Ellipsis
                                                )
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    if (compact && drawerState != null) {
        ModalNavigationDrawer(
            drawerState = drawerState,
            scrimColor = MaterialTheme.colorScheme.scrim.copy(alpha = 0.45f),
            drawerContent = {
                ModalDrawerSheet(
                    drawerContainerColor = MaterialTheme.colorScheme.background,
                    drawerShape = RoundedCornerShape(topEnd = 28.dp, bottomEnd = 28.dp),
                    modifier = Modifier
                        .width(288.dp)
                        .semantics { paneTitle = "Navigation menu" }
                ) {
                    if (drawerState.isOpen || drawerState.isAnimationRunning) {
                        SideNavigationPanel(
                            navigationItems = navigationItems,
                            selectedDestinationId = selectedDestinationId,
                            onDestinationSelected = { id ->
                                onDestinationSelected(id)
                                scope.launch { drawerState.close() }
                            },
                            itemTagPrefix = "drawer-navigation-",
                            navigationHeader = navigationHeader,
                            navigationFooter = navigationFooter,
                            onCloseDrawer = { scope.launch { drawerState.close() } },
                            isModal = true,
                            modifier = Modifier.fillMaxSize()
                        )
                    }
                }
            },
            content = shellSurface
        )
    } else {
        shellSurface()
    }
}

@Composable
private fun SideNavigationPanel(
    navigationItems: List<UniversalNavigationItem>,
    selectedDestinationId: String,
    onDestinationSelected: (String) -> Unit,
    itemTagPrefix: String,
    navigationHeader: (@Composable () -> Unit)?,
    navigationFooter: (@Composable () -> Unit)?,
    onCloseDrawer: (() -> Unit)? = null,
    isModal: Boolean = false,
    modifier: Modifier = Modifier
) {
    val isRtl = LocalLayoutDirection.current == LayoutDirection.Rtl
    val contentContainerModifier = if (isModal) {
        Modifier
            .fillMaxSize()
            .windowInsetsPadding(WindowInsets.safeDrawing)
    } else {
        Modifier.fillMaxSize()
    }

    Surface(
        modifier = modifier,
        color = if (isModal) MaterialTheme.colorScheme.background else MaterialTheme.colorScheme.surface,
        shape = if (isModal) RoundedCornerShape(topEnd = 28.dp, bottomEnd = 28.dp) else RoundedCornerShape(UniDimensions.RadiusXl),
        border = if (isModal) null else BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
    ) {
        BoxWithConstraints(contentContainerModifier) {
            val minPanelHeight = maxHeight
            Column(
                Modifier
                    .fillMaxWidth()
                    .heightIn(min = minPanelHeight)
                    .verticalScroll(rememberScrollState())
                    .padding(horizontal = UniDimensions.SpaceMd, vertical = UniDimensions.SpaceLg),
                verticalArrangement = Arrangement.SpaceBetween
            ) {
                Column(
                    Modifier.fillMaxWidth(),
                    verticalArrangement = Arrangement.spacedBy(2.dp)
                ) {
                    if (navigationHeader != null || onCloseDrawer != null) {
                        Row(
                            Modifier.fillMaxWidth().padding(bottom = UniDimensions.SpaceSm),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(UniDimensions.SpaceSm)
                        ) {
                            Box(Modifier.weight(1f)) {
                                if (navigationHeader != null) navigationHeader()
                            }
                            if (onCloseDrawer != null) {
                                Box(
                                    modifier = Modifier
                                        .size(48.dp)
                                        .clip(CircleShape)
                                        .testTag("close-side-navigation")
                                        .semantics { contentDescription = "Close side navigation" }
                                        .clickable(role = Role.Button, onClick = onCloseDrawer),
                                    contentAlignment = Alignment.Center
                                ) {
                                    Surface(
                                        modifier = Modifier.size(36.dp),
                                        color = MaterialTheme.colorScheme.surface,
                                        shape = CircleShape,
                                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
                                    ) {
                                        Box(
                                            Modifier.fillMaxSize().clearAndSetSemantics {},
                                            contentAlignment = Alignment.Center
                                        ) {
                                            val closeTint = MaterialTheme.colorScheme.onSurfaceVariant
                                            Canvas(Modifier.size(14.dp)) {
                                                val strokePx = 1.75.dp.toPx()
                                                val inset = size.minDimension * 0.18f
                                                val end = size.minDimension - inset
                                                drawLine(
                                                    color = closeTint,
                                                    start = Offset(inset, inset),
                                                    end = Offset(end, end),
                                                    strokeWidth = strokePx,
                                                    cap = StrokeCap.Round
                                                )
                                                drawLine(
                                                    color = closeTint,
                                                    start = Offset(end, inset),
                                                    end = Offset(inset, end),
                                                    strokeWidth = strokePx,
                                                    cap = StrokeCap.Round
                                                )
                                            }
                                        }
                                    }
                                }
                            }
                        }
                        HorizontalDivider(
                            modifier = Modifier.padding(bottom = UniDimensions.SpaceSm),
                            color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.7f)
                        )
                    }

                    var lastSection: String? = null
                    navigationItems.forEachIndexed { index, item ->
                        if (item.section != null && item.section != lastSection) {
                            if (index > 0) {
                                HorizontalDivider(
                                    modifier = Modifier.padding(top = 12.dp, bottom = 10.dp),
                                    color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.65f)
                                )
                            }
                            Text(
                                text = item.section.uppercase(),
                                modifier = Modifier
                                    .padding(horizontal = 12.dp, vertical = 4.dp)
                                    .semantics { heading() },
                                fontSize = 11.sp,
                                lineHeight = 14.sp,
                                fontWeight = FontWeight.SemiBold,
                                letterSpacing = 0.8.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.72f)
                            )
                            lastSection = item.section
                        } else if (item.section == null && index == navigationItems.lastIndex && navigationItems.size > 2) {
                            HorizontalDivider(
                                modifier = Modifier.padding(vertical = UniDimensions.SpaceSm),
                                color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.65f)
                            )
                        }

                        val isSelected = selectedDestinationId == item.id
                        val pillShape = RoundedCornerShape(12.dp)
                        val pillStart by animateColorAsState(
                            targetValue = if (isSelected) MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.88f) else Color.Transparent,
                            animationSpec = spring(
                                stiffness = UniMotion.PillStiffness,
                                dampingRatio = UniMotion.PillDampingRatio
                            ),
                            label = "nav-pill-start"
                        )
                        val pillBorder by animateColorAsState(
                            targetValue = if (isSelected) MaterialTheme.colorScheme.primary.copy(alpha = 0.24f) else Color.Transparent,
                            animationSpec = spring(
                                stiffness = UniMotion.PillStiffness,
                                dampingRatio = UniMotion.PillDampingRatio
                            ),
                            label = "nav-pill-border"
                        )
                        val gradientColors = listOf(
                            pillStart,
                            if (isSelected) MaterialTheme.colorScheme.primaryContainer.copy(alpha = 0.36f) else Color.Transparent
                        )
                        val bgModifier = if (isSelected) {
                            Modifier.background(
                                Brush.horizontalGradient(
                                    if (isRtl) gradientColors.reversed() else gradientColors
                                )
                            )
                        } else Modifier

                        Surface(
                            modifier = Modifier
                                .fillMaxWidth()
                                .padding(vertical = 2.dp)
                                .heightIn(min = 48.dp)
                                .clip(pillShape)
                                .testTag("$itemTagPrefix${item.id}")
                                .semantics {
                                    selected = isSelected
                                    contentDescription = if (item.badge != null) {
                                        "${item.label}, ${item.badge}"
                                    } else {
                                        item.label
                                    }
                                }
                                .clickable(role = Role.Button) { onDestinationSelected(item.id) },
                            shape = pillShape,
                            color = Color.Transparent,
                            border = if (isSelected) BorderStroke(1.dp, pillBorder) else null
                        ) {
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .then(bgModifier)
                                    .padding(horizontal = 12.dp, vertical = 10.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(12.dp)
                            ) {
                                Box(
                                    Modifier
                                        .width(3.dp)
                                        .height(18.dp)
                                        .clip(CircleShape)
                                        .background(
                                            if (isSelected) MaterialTheme.colorScheme.primary
                                            else Color.Transparent
                                        )
                                )
                                NavItemIcon(
                                    item = item,
                                    tint = if (isSelected) {
                                        MaterialTheme.colorScheme.primary
                                    } else {
                                        MaterialTheme.colorScheme.onSurfaceVariant.copy(alpha = 0.85f)
                                    }
                                )
                                val largeFont = LocalDensity.current.fontScale > 1.3f
                                Text(
                                    item.label,
                                    modifier = Modifier.weight(1f),
                                    maxLines = if (largeFont) 2 else 1,
                                    softWrap = largeFont,
                                    overflow = TextOverflow.Ellipsis,
                                    color = if (isSelected) {
                                        MaterialTheme.colorScheme.primary
                                    } else {
                                        MaterialTheme.colorScheme.onSurface.copy(alpha = 0.88f)
                                    },
                                    fontWeight = if (isSelected) FontWeight.SemiBold else FontWeight.Medium,
                                    style = MaterialTheme.typography.labelLarge
                                )
                                if (item.badge != null) {
                                    Surface(
                                        shape = RoundedCornerShape(999.dp),
                                        color = if (isSelected) {
                                            MaterialTheme.colorScheme.primary.copy(alpha = 0.14f)
                                        } else {
                                            MaterialTheme.colorScheme.surfaceVariant
                                        }
                                    ) {
                                        Text(
                                            text = item.badge,
                                            modifier = Modifier.padding(horizontal = 7.dp, vertical = 2.dp),
                                            fontSize = 11.sp,
                                            fontWeight = FontWeight.SemiBold,
                                            maxLines = 1,
                                            softWrap = false,
                                            color = if (isSelected) {
                                                MaterialTheme.colorScheme.primary
                                            } else {
                                                MaterialTheme.colorScheme.onSurfaceVariant
                                            }
                                        )
                                    }
                                }
                            }
                        }
                    }
                }

                if (navigationFooter != null) {
                    Column(
                        Modifier.fillMaxWidth().padding(top = UniDimensions.SpaceMd),
                        verticalArrangement = Arrangement.spacedBy(12.dp)
                    ) {
                        HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.55f))
                        Box(Modifier.fillMaxWidth()) { navigationFooter() }
                    }
                }
            }
        }
    }
}
