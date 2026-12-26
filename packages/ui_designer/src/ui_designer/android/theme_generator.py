"""WS-05 & WS-13: DTCG-to-Compose Theme Generator (`Color.kt`, `Type.kt`, `Shape.kt`, `Motion.kt`, `Theme.kt`)."""

from __future__ import annotations

import re
from typing import Any, Dict, Tuple

from ui_designer.android.ir import AndroidThemeIR
from ui_designer.core.intelligence_models import DesignSystemSpec
from ui_designer.design_system.token_engine import TokenEngine, _flatten_tokens

_HEX_RE = re.compile(r"^#([0-9a-fA-F]{6})$")
_ALIAS_RE = re.compile(r"^\{([a-zA-Z0-9_.-]+)\}$")


def _resolve_dtcg_value(leaves: Dict[str, Dict[str, Any]], path: str) -> str:
    if path not in leaves:
        raise KeyError(f"Missing mandatory DTCG token '{path}'")
    seen: set[str] = set()
    cur = path
    while True:
        if cur in seen:
            raise ValueError(f"Circular DTCG reference at '{cur}'")
        seen.add(cur)
        val = str(leaves[cur]["$value"]).strip()
        m = _ALIAS_RE.fullmatch(val)
        if not m:
            return val
        cur = m.group(1)
        if cur not in leaves:
            raise KeyError(f"Broken DTCG alias '{cur}' referenced by '{path}'")


def _hex_to_compose_color(hex_val: str) -> str:
    m = _HEX_RE.fullmatch(hex_val.strip())
    if not m:
        raise ValueError(f"Invalid hex color for Compose Color: '{hex_val}'")
    return f"Color(0xFF{m.group(1).upper()})"


def _dp_int(dim_val: str) -> int:
    cleaned = dim_val.strip().lower().removesuffix("dp").removesuffix("px")
    return int(float(cleaned))


class ThemeGenerator:
    """Compiles a validated P3 DesignSystemSpec into Material 3 Compose theme files."""

    def build_ir(self, design_system: DesignSystemSpec, package_name: str) -> AndroidThemeIR:
        """Resolve DTCG tokens into AndroidThemeIR (fails closed on missing/broken tokens)."""
        val_res = TokenEngine().validate_dtcg(design_system.dtcg_tokens)
        if not val_res.valid:
            raise ValueError(f"Invalid DTCG tokens: {'; '.join(val_res.errors)}")

        leaves = _flatten_tokens(design_system.dtcg_tokens)
        light = {
            k: _resolve_dtcg_value(leaves, f"theme.light.{k}")
            for k in ("surface", "on-surface", "primary", "on-primary", "error")
        }
        dark = {
            k: _resolve_dtcg_value(leaves, f"theme.dark.{k}")
            for k in ("surface", "on-surface", "primary", "on-primary", "error")
        }
        spacing_dp = {
            "xs": _dp_int(_resolve_dtcg_value(leaves, "primitive.spacing.1")),
            "sm": _dp_int(_resolve_dtcg_value(leaves, "primitive.spacing.2")),
            "md": _dp_int(_resolve_dtcg_value(leaves, "primitive.spacing.4")),
            "lg": _dp_int(_resolve_dtcg_value(leaves, "primitive.spacing.6")),
        }
        radius_dp = {
            "md": _dp_int(_resolve_dtcg_value(leaves, "primitive.radius.md")),
            "lg": _dp_int(_resolve_dtcg_value(leaves, "primitive.radius.lg")),
        }

        return AndroidThemeIR(
            package_name=package_name,
            light_colors=light,
            dark_colors=dark,
            spacing_dp=spacing_dp,
            radius_dp=radius_dp,
            font_family=design_system.typography.font_family_primary,
            tabular_numerals_required=design_system.typography.tabular_numerals_required,
            typography_styles=[s.model_dump() for s in design_system.typography.styles],
            motion_physics=design_system.motion.physics,
            motion_stiffness=float(design_system.motion.stiffness),
            motion_damping_ratio=float(design_system.motion.damping_ratio),
        )

    def emit_files(self, theme_ir: AndroidThemeIR, app_pascal: str) -> Tuple[Tuple[str, str], ...]:
        """Emit deterministic `Color.kt`, `Type.kt`, `Shape.kt`, `Motion.kt`, `Theme.kt`."""
        pkg = f"{theme_ir.package_name}.design"
        lc = theme_ir.light_colors
        dc = theme_ir.dark_colors

        color_kt = "\n".join(
            [
                f"package {pkg}",
                "",
                "import androidx.compose.ui.graphics.Color",
                "",
                f"val LightSurface = {_hex_to_compose_color(lc['surface'])}",
                f"val LightOnSurface = {_hex_to_compose_color(lc['on-surface'])}",
                f"val LightPrimary = {_hex_to_compose_color(lc['primary'])}",
                f"val LightOnPrimary = {_hex_to_compose_color(lc['on-primary'])}",
                f"val LightError = {_hex_to_compose_color(lc['error'])}",
                "",
                f"val DarkSurface = {_hex_to_compose_color(dc['surface'])}",
                f"val DarkOnSurface = {_hex_to_compose_color(dc['on-surface'])}",
                f"val DarkPrimary = {_hex_to_compose_color(dc['primary'])}",
                f"val DarkOnPrimary = {_hex_to_compose_color(dc['on-primary'])}",
                f"val DarkError = {_hex_to_compose_color(dc['error'])}",
                "",
            ]
        )

        tnum_prop = '    fontFeatureSettings = "tnum",\n' if theme_ir.tabular_numerals_required else ""
        type_kt = "\n".join(
            [
                f"package {pkg}",
                "",
                "import androidx.compose.material3.Typography",
                "import androidx.compose.ui.text.TextStyle",
                "import androidx.compose.ui.text.font.FontFamily",
                "import androidx.compose.ui.text.font.FontWeight",
                "import androidx.compose.ui.unit.sp",
                "",
                f"val {app_pascal}Typography = Typography(",
                "    headlineMedium = TextStyle(",
                "        fontFamily = FontFamily.SansSerif,",
                "        fontWeight = FontWeight.SemiBold,",
                "        fontSize = 24.sp,",
                "        lineHeight = 32.sp,",
                "    ),",
                "    titleMedium = TextStyle(",
                "        fontFamily = FontFamily.SansSerif,",
                "        fontWeight = FontWeight.SemiBold,",
                "        fontSize = 18.sp,",
                "        lineHeight = 24.sp,",
                tnum_prop.rstrip("\n"),
                "    ),",
                "    bodyMedium = TextStyle(",
                "        fontFamily = FontFamily.SansSerif,",
                "        fontWeight = FontWeight.Normal,",
                "        fontSize = 14.sp,",
                "        lineHeight = 20.sp,",
                tnum_prop.rstrip("\n"),
                "    ),",
                "    labelMedium = TextStyle(",
                "        fontFamily = FontFamily.SansSerif,",
                "        fontWeight = FontWeight.Medium,",
                "        fontSize = 12.sp,",
                "        lineHeight = 16.sp,",
                "    ),",
                ")",
                "",
            ]
        )

        shape_kt = "\n".join(
            [
                f"package {pkg}",
                "",
                "import androidx.compose.foundation.shape.RoundedCornerShape",
                "import androidx.compose.material3.Shapes",
                "import androidx.compose.ui.unit.dp",
                "",
                f"val {app_pascal}Shapes = Shapes(",
                f"    medium = RoundedCornerShape({theme_ir.radius_dp['md']}.dp),",
                f"    large = RoundedCornerShape({theme_ir.radius_dp['lg']}.dp),",
                ")",
                "",
                "object DesignSpacing {",
                f"    val xs = {theme_ir.spacing_dp['xs']}.dp",
                f"    val sm = {theme_ir.spacing_dp['sm']}.dp",
                f"    val md = {theme_ir.spacing_dp['md']}.dp",
                f"    val lg = {theme_ir.spacing_dp['lg']}.dp",
                "}",
                "",
            ]
        )

        motion_kt = "\n".join(
            [
                f"package {pkg}",
                "",
                "import androidx.compose.animation.core.SpringSpec",
                "import androidx.compose.animation.core.spring",
                "import androidx.compose.ui.unit.Dp",
                "import androidx.compose.ui.unit.dp",
                "",
                "object DesignMotion {",
                "    fun standardSpring(reducedMotion: Boolean = false): SpringSpec<Dp> =",
                "        if (reducedMotion) spring(stiffness = 10000f, dampingRatio = 1.0f)",
                f"        else spring(stiffness = {theme_ir.motion_stiffness}f, dampingRatio = {theme_ir.motion_damping_ratio}f, visibilityThreshold = 0.5.dp)",
                "}",
                "",
            ]
        )

        theme_kt = "\n".join(
            [
                f"package {pkg}",
                "",
                "import android.os.Build",
                "import androidx.compose.foundation.isSystemInDarkTheme",
                "import androidx.compose.material3.MaterialTheme",
                "import androidx.compose.material3.darkColorScheme",
                "import androidx.compose.material3.dynamicDarkColorScheme",
                "import androidx.compose.material3.dynamicLightColorScheme",
                "import androidx.compose.material3.lightColorScheme",
                "import androidx.compose.runtime.Composable",
                "import androidx.compose.ui.platform.LocalContext",
                "",
                "enum class ThemeModePreference { SYSTEM, LIGHT, DARK }",
                "",
                "private val LightColors = lightColorScheme(",
                "    primary = LightPrimary,",
                "    onPrimary = LightOnPrimary,",
                "    surface = LightSurface,",
                "    onSurface = LightOnSurface,",
                "    background = LightSurface,",
                "    error = LightError,",
                ")",
                "",
                "private val DarkColors = darkColorScheme(",
                "    primary = DarkPrimary,",
                "    onPrimary = DarkOnPrimary,",
                "    surface = DarkSurface,",
                "    onSurface = DarkOnSurface,",
                "    background = DarkSurface,",
                "    error = DarkError,",
                ")",
                "",
                "@Composable",
                f"fun {app_pascal}Theme(",
                "    darkTheme: Boolean = isSystemInDarkTheme(),",
                "    themePreference: ThemeModePreference = ThemeModePreference.SYSTEM,",
                "    dynamicColor: Boolean = false,",
                "    content: @Composable () -> Unit,",
                ") {",
                "    val resolvedDark = when (themePreference) {",
                "        ThemeModePreference.LIGHT -> false",
                "        ThemeModePreference.DARK -> true",
                "        ThemeModePreference.SYSTEM -> darkTheme",
                "    }",
                "    val context = LocalContext.current",
                "    val colors = when {",
                "        dynamicColor && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S -> {",
                "            if (resolvedDark) dynamicDarkColorScheme(context) else dynamicLightColorScheme(context)",
                "        }",
                "        resolvedDark -> DarkColors",
                "        else -> LightColors",
                "    }",
                "    MaterialTheme(",
                "        colorScheme = colors,",
                f"        typography = {app_pascal}Typography,",
                f"        shapes = {app_pascal}Shapes,",
                "        content = content,",
                "    )",
                "}",
                "",
            ]
        )

        return (
            ("design/Color.kt", color_kt),
            ("design/Type.kt", type_kt),
            ("design/Shape.kt", shape_kt),
            ("design/Motion.kt", motion_kt),
            ("design/Theme.kt", theme_kt),
        )
