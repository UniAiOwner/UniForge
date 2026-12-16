"""L05: Adaptive Form Factors & Insets Compiler (`WS-10`) + Auto-Adaptive Display Engine."""

from __future__ import annotations

from typing import Dict, List

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr

from uniforge.ui_designer.architecture.device_profile import (
    DeviceEnvironmentProfile,
    DisplayBand,
    WindowWidthClass,
)
from uniforge.ui_designer.architecture.layout_decision import AdaptiveLayoutDecisionEngine


class AutoLayoutPolicy(BaseModel):
    """Runtime-derived layout policy governing columns, navigation shell, and touch bounds."""

    model_config = ConfigDict(extra="forbid")

    display_band: DisplayBand
    width_class: WindowWidthClass
    columns: StrictInt = Field(ge=1, le=3)
    navigation_mode: StrictStr
    horizontal_padding_dp: StrictInt = Field(ge=12, le=48)
    max_content_width_dp: StrictInt = Field(ge=320, le=1440)
    min_touch_target_dp: StrictInt = Field(ge=48, le=96)
    font_scale_collapsed: StrictBool = False
    anti_starvation_weight: StrictBool = True
    ime_padding_required: StrictBool = True
    scroll_required: StrictBool = True


def compute_auto_layout_policy(
    profile: DeviceEnvironmentProfile,
    screen_type: str = "dashboard",
) -> AutoLayoutPolicy:
    """Compute a deterministic AutoLayoutPolicy from a DeviceEnvironmentProfile."""
    plan = AdaptiveLayoutDecisionEngine().decide(screen_type, profile)
    return AutoLayoutPolicy(
        display_band=profile.display_band,
        width_class=plan.width_class,
        columns=plan.columns,
        navigation_mode=plan.navigation_mode,
        horizontal_padding_dp=plan.horizontal_padding_dp,
        max_content_width_dp=plan.max_content_width_dp,
        min_touch_target_dp=plan.touch_target_dp,
        font_scale_collapsed=profile.accessibility.font_scale >= 1.3,
    )


class AdaptiveLayoutCompiler:
    """Emits centralized WindowSizeClass & Auto-Adaptive runtime display helpers."""

    def _kotlin_models_block(self, package_name: str, form_factors: List[str]) -> List[str]:
        ff_literals = ", ".join(f'"{ff}"' for ff in form_factors)
        return [
            f"package {package_name}.adaptive",
            "",
            "import androidx.compose.foundation.layout.Arrangement",
            "import androidx.compose.foundation.layout.Box",
            "import androidx.compose.foundation.layout.BoxWithConstraints",
            "import androidx.compose.foundation.layout.Column",
            "import androidx.compose.foundation.layout.Row",
            "import androidx.compose.foundation.layout.WindowInsets",
            "import androidx.compose.foundation.layout.fillMaxSize",
            "import androidx.compose.foundation.layout.imePadding",
            "import androidx.compose.foundation.layout.navigationBarsPadding",
            "import androidx.compose.foundation.layout.padding",
            "import androidx.compose.foundation.layout.safeDrawing",
            "import androidx.compose.foundation.layout.statusBarsPadding",
            "import androidx.compose.foundation.layout.widthIn",
            "import androidx.compose.foundation.layout.windowInsetsPadding",
            "import androidx.compose.runtime.Composable",
            "import androidx.compose.runtime.CompositionLocalProvider",
            "import androidx.compose.runtime.staticCompositionLocalOf",
            "import androidx.compose.ui.Alignment",
            "import androidx.compose.ui.Modifier",
            "import androidx.compose.ui.platform.LocalConfiguration",
            "import androidx.compose.ui.unit.dp",
            "",
            "enum class WindowWidthBand { COMPACT, MEDIUM, EXPANDED }",
            "",
            "enum class DisplayBand { COMPACT_NARROW, COMPACT, MEDIUM, EXPANDED }",
            "",
            "enum class FoldPostureState { FLAT, HALF_OPEN_BOOK, HALF_OPEN_TABLETOP }",
            "",
            "data class RuntimeDisplayProfile(",
            "    val displayBand: DisplayBand = DisplayBand.COMPACT,",
            "    val band: WindowWidthBand = WindowWidthBand.COMPACT,",
            "    val widthDp: Int = 360,",
            "    val heightDp: Int = 800,",
            "    val fontScale: Float = 1.0f,",
            "    val isLargeFontScale: Boolean = false,",
            "    val columns: Int = 1,",
            "    val maxContentWidthDp: Int = 600,",
            "    val horizontalPaddingDp: Int = 16,",
            "    val minTouchTargetDp: Int = 48,",
            "    val useTwoPane: Boolean = false,",
            "    val useNavigationRail: Boolean = false,",
            "    val foldPosture: FoldPostureState = FoldPostureState.FLAT,",
            ")",
            "",
            "data class AdaptiveLayoutConfig(",
            "    val band: WindowWidthBand,",
            "    val columns: Int,",
            "    val maxContentWidthDp: Int,",
            "    val isLargeFontScale: Boolean,",
            "    val useTwoPane: Boolean,",
            "    val foldPosture: FoldPostureState = FoldPostureState.FLAT,",
            ")",
            "",
            "val LocalDisplayProfile = staticCompositionLocalOf { RuntimeDisplayProfile() }",
            "",
            "object AdaptiveBreakpoints {",
            "    val COMPACT_MIN_DP = 360.dp",
            "    val MEDIUM_MIN_DP = 600.dp",
            "    val EXPANDED_MIN_DP = 840.dp",
            f"    val SUPPORTED_FORM_FACTORS = listOf({ff_literals})",
            "}",
            "",
            "internal fun resolveRuntimeDisplayProfile(",
            "    maxWidthDp: Int,",
            "    maxHeightDp: Int,",
            "    fontScale: Float,",
            "    foldPosture: FoldPostureState,",
            "): RuntimeDisplayProfile {",
            "    val largeFont = fontScale >= 1.3f",
            "    val displayBand = when {",
            "        maxWidthDp >= 840 -> DisplayBand.EXPANDED",
            "        maxWidthDp >= 600 -> DisplayBand.MEDIUM",
            "        maxWidthDp < 360 -> DisplayBand.COMPACT_NARROW",
            "        else -> DisplayBand.COMPACT",
            "    }",
            "    val band = when (displayBand) {",
            "        DisplayBand.EXPANDED -> WindowWidthBand.EXPANDED",
            "        DisplayBand.MEDIUM -> WindowWidthBand.MEDIUM",
            "        DisplayBand.COMPACT_NARROW, DisplayBand.COMPACT -> WindowWidthBand.COMPACT",
            "    }",
            "    val columns = when (displayBand) {",
            "        DisplayBand.COMPACT_NARROW, DisplayBand.COMPACT -> 1",
            "        DisplayBand.MEDIUM -> if (largeFont) 1 else 2",
            "        DisplayBand.EXPANDED -> if (largeFont) 2 else 3",
            "    }",
            "    val maxContentDp = when (band) {",
            "        WindowWidthBand.COMPACT -> 600",
            "        WindowWidthBand.MEDIUM -> 720",
            "        WindowWidthBand.EXPANDED -> 1040",
            "    }",
            "    val hPad = when (displayBand) {",
            "        DisplayBand.COMPACT_NARROW -> 12",
            "        DisplayBand.COMPACT -> 16",
            "        DisplayBand.MEDIUM -> 20",
            "        DisplayBand.EXPANDED -> 24",
            "    }",
            "    val useSplit = band == WindowWidthBand.EXPANDED || foldPosture == FoldPostureState.HALF_OPEN_BOOK",
            "    return RuntimeDisplayProfile(",
            "        displayBand = displayBand,",
            "        band = band,",
            "        widthDp = maxWidthDp,",
            "        heightDp = maxHeightDp,",
            "        fontScale = fontScale,",
            "        isLargeFontScale = largeFont,",
            "        columns = columns,",
            "        maxContentWidthDp = maxContentDp,",
            "        horizontalPaddingDp = hPad,",
            "        minTouchTargetDp = 48,",
            "        useTwoPane = useSplit && columns >= 2,",
            "        useNavigationRail = band != WindowWidthBand.COMPACT,",
            "        foldPosture = foldPosture,",
            "    )",
            "}",
            "",
        ]

    def _kotlin_scaffold_block(self, ime_padding_required: bool) -> List[str]:
        ime_mod = ".imePadding()" if ime_padding_required else ""
        return [
            "@Composable",
            "fun AutoAdaptiveProvider(",
            "    modifier: Modifier = Modifier,",
            "    foldPosture: FoldPostureState = FoldPostureState.FLAT,",
            "    content: @Composable () -> Unit,",
            ") {",
            "    val config = LocalConfiguration.current",
            "    BoxWithConstraints(",
            "        modifier = modifier",
            "            .fillMaxSize()",
            "            .windowInsetsPadding(WindowInsets.safeDrawing)",
            f"            {ime_mod}".rstrip(),
            "    ) {",
            "        val profile = resolveRuntimeDisplayProfile(",
            "            maxWidthDp = maxWidth.value.toInt(),",
            "            maxHeightDp = maxHeight.value.toInt(),",
            "            fontScale = config.fontScale,",
            "            foldPosture = foldPosture,",
            "        )",
            "        CompositionLocalProvider(LocalDisplayProfile provides profile) {",
            "            content()",
            "        }",
            "    }",
            "}",
            "",
            "@Composable",
            "fun AdaptiveLayoutScaffold(",
            "    modifier: Modifier = Modifier,",
            "    navigationRail: @Composable () -> Unit = {},",
            "    supportingPane: @Composable () -> Unit = {},",
            "    foldPosture: FoldPostureState = FoldPostureState.FLAT,",
            "    content: @Composable (WindowWidthBand) -> Unit,",
            ") {",
            "    val config = LocalConfiguration.current",
            "    BoxWithConstraints(",
            "        modifier = modifier",
            "            .fillMaxSize()",
            "            .statusBarsPadding()",
            f"            .navigationBarsPadding(){ime_mod}",
            "    ) {",
            "        val profile = resolveRuntimeDisplayProfile(",
            "            maxWidthDp = maxWidth.value.toInt(),",
            "            maxHeightDp = maxHeight.value.toInt(),",
            "            fontScale = config.fontScale,",
            "            foldPosture = foldPosture,",
            "        )",
            "        val band = profile.band",
            "        val maxContentDp = profile.maxContentWidthDp",
            "        val effectiveCols = profile.columns",
            "        val useSplit = band == WindowWidthBand.EXPANDED || foldPosture == FoldPostureState.HALF_OPEN_BOOK",
            "        CompositionLocalProvider(LocalDisplayProfile provides profile) {",
            "            when (band) {",
            "                WindowWidthBand.COMPACT -> Column(",
            "                    modifier = Modifier.fillMaxSize().widthIn(max = maxContentDp.dp).padding(horizontal = profile.horizontalPaddingDp.dp),",
            "                    verticalArrangement = Arrangement.spacedBy(12.dp),",
            "                ) { content(band) }",
            "                WindowWidthBand.MEDIUM -> Row(",
            "                    modifier = Modifier.fillMaxSize().padding(horizontal = profile.horizontalPaddingDp.dp),",
            "                    horizontalArrangement = Arrangement.spacedBy(16.dp),",
            "                ) {",
            "                    navigationRail()",
            "                    Box(",
            "                        modifier = Modifier.weight(1f, fill = false),",
            "                        contentAlignment = Alignment.TopCenter,",
            "                    ) {",
            "                        Box(modifier = Modifier.widthIn(max = maxContentDp.dp)) { content(band) }",
            "                    }",
            "                }",
            "                WindowWidthBand.EXPANDED -> Row(",
            "                    modifier = Modifier.fillMaxSize().padding(horizontal = profile.horizontalPaddingDp.dp),",
            "                    horizontalArrangement = Arrangement.spacedBy(20.dp),",
            "                ) {",
            "                    navigationRail()",
            "                    Box(modifier = Modifier.weight(1f, fill = false).widthIn(max = maxContentDp.dp)) { content(band) }",
            "                    if (useSplit && effectiveCols >= 2) {",
            "                        Box(modifier = Modifier.weight(1f, fill = false)) { supportingPane() }",
            "                    }",
            "                }",
            "            }",
            "        }",
            "    }",
            "}",
            "",
        ]

    def emit_adaptive_kotlin(
        self,
        *,
        package_name: str,
        form_factors: List[str],
        ime_padding_required: bool = True,
    ) -> str:
        """Emit `AdaptiveLayoutScaffold.kt` with centralized breakpoints, LocalDisplayProfile, and insets."""
        lines = self._kotlin_models_block(package_name, form_factors)
        lines.extend(self._kotlin_scaffold_block(ime_padding_required))
        return "\n".join(lines)

    def emit_adaptive_web(self, app_name: str = "App") -> Dict[str, str]:
        """Emit self-contained Web ResizeObserver hook + responsive CSS with 48px touch targets."""
        css = "\n".join(
            [
                f"/* Auto-Adaptive Display CSS for {app_name} */",
                ":root {",
                "  --uf-pad: 16px;",
                "  --uf-cols: 1;",
                "  --uf-touch-min: 48px;",
                "  --uf-safe-top: env(safe-area-inset-top, 0px);",
                "  --uf-safe-bottom: env(safe-area-inset-bottom, 0px);",
                "}",
                ".uf-adaptive-shell {",
                "  display: flex;",
                "  flex-direction: column;",
                "  min-height: 100dvh;",
                "  padding: var(--uf-safe-top) var(--uf-pad) var(--uf-safe-bottom);",
                "  box-sizing: border-box;",
                "}",
                ".uf-adaptive-grid {",
                "  display: grid;",
                "  grid-template-columns: repeat(var(--uf-cols), minmax(0, 1fr));",
                "  gap: 16px;",
                "  min-width: 0;",
                "}",
                ".uf-touch-target {",
                "  min-width: var(--uf-touch-min);",
                "  min-height: var(--uf-touch-min);",
                "}",
                "@media (max-width: 359px) { :root { --uf-pad: 12px; --uf-cols: 1; } }",
                "@media (min-width: 600px) { :root { --uf-pad: 20px; --uf-cols: 2; } }",
                "@media (min-width: 840px) { :root { --uf-pad: 24px; --uf-cols: 3; } }",
                "",
            ]
        )
        ts = "\n".join(
            [
                "export type WebDisplayBand = 'compact_narrow' | 'compact' | 'medium' | 'expanded';",
                "",
                "export interface WebDisplayProfile {",
                "  band: WebDisplayBand;",
                "  widthPx: number;",
                "  heightPx: number;",
                "  columns: number;",
                "  useNavigationRail: boolean;",
                "  minTouchTargetPx: number;",
                "}",
                "",
                "export function classifyWebViewport(widthPx: number, heightPx: number): WebDisplayProfile {",
                "  const band: WebDisplayBand =",
                "    widthPx >= 840 ? 'expanded' : widthPx >= 600 ? 'medium' : widthPx < 360 ? 'compact_narrow' : 'compact';",
                "  const columns = band === 'expanded' ? 3 : band === 'medium' ? 2 : 1;",
                "  return {",
                "    band,",
                "    widthPx,",
                "    heightPx,",
                "    columns,",
                "    useNavigationRail: widthPx >= 600,",
                "    minTouchTargetPx: 48,",
                "  };",
                "}",
                "",
                "export function observeViewport(target: HTMLElement, onChange: (p: WebDisplayProfile) => void): () => void {",
                "  const update = () => onChange(classifyWebViewport(target.clientWidth, target.clientHeight));",
                "  update();",
                "  const ro = new ResizeObserver(update);",
                "  ro.observe(target);",
                "  return () => ro.disconnect();",
                "}",
                "",
            ]
        )
        return {"auto-adaptive.css": css, "useAutoDisplayProfile.ts": ts}

