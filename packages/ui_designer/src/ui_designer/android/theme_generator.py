"""WS-05 & WS-13: DTCG-to-Compose Theme Generator (`Color.kt`, `Type.kt`, `Shape.kt`, `Motion.kt`, `Theme.kt`)."""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any, Dict, Optional, Tuple

from ui_designer.android.ir import AndroidThemeIR, SurfacePhysicsIR
from ui_designer.core.intelligence_models import DesignSystemSpec
from ui_designer.design_intelligence.style_gate import (
    STYLE_PACK_CATALOG,
    ProjectStyleContract,
    validate_style_schema_compatibility,
)
from ui_designer.design_system.token_engine import TokenEngine, _flatten_tokens

_HEX_RE = re.compile(r"^#([0-9a-fA-F]{6})$")
_ALIAS_RE = re.compile(r"^\{([a-zA-Z0-9_.-]+)\}$")

_ELEVATION_ENUM_MAP = {
    "flat_tonal": "FLAT_TONAL",
    "dual_soft_bevel": "DUAL_SOFT_BEVEL",
    "controlled_glass_blur": "CONTROLLED_GLASS_BLUR",
    "hairline_border": "HAIRLINE_BORDER",
    "hard_offset_border": "HARD_OFFSET_BORDER",
    "tonal_container": "TONAL_CONTAINER",
}

_COMPOSITION_ENUM_MAP = {
    "bento_grid": "BENTO_GRID",
    "pos_split": "POS_SPLIT",
    "master_detail": "MASTER_DETAIL",
    "single_column": "SINGLE_COLUMN",
    "dense_table": "DENSE_TABLE",
}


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


def _resolve_optional_dtcg_value(leaves: Dict[str, Dict[str, Any]], path: str, default: str) -> str:
    if path not in leaves:
        return default
    return _resolve_dtcg_value(leaves, path)


def _hex_to_compose_color(hex_val: str) -> str:
    m = _HEX_RE.fullmatch(hex_val.strip())
    if not m:
        raise ValueError(f"Invalid hex color for Compose Color: '{hex_val}'")
    return f"Color(0xFF{m.group(1).upper()})"


def _dp_int(dim_val: str) -> int:
    cleaned = dim_val.strip().lower().removesuffix("dp").removesuffix("px")
    return int(float(cleaned))


def _style_contract_sha256(contract: ProjectStyleContract) -> str:
    canonical = json.dumps(
        contract.model_dump(mode="json", exclude={"locked_at"}),
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _physics_from_contract(contract: ProjectStyleContract) -> SurfacePhysicsIR:
    pack = STYLE_PACK_CATALOG[contract.style_pack_id.value]
    budget_no_blur = contract.a11y_floor == "budget_no_blur"
    blur_dp = 0.0 if budget_no_blur else float(pack["blur_dp"])
    min_touch = 56 if contract.operator_speed == "pos_rapid" or contract.a11y_floor == "aaa_52dp" else 48
    return SurfacePhysicsIR(
        elevation_mode=str(pack["elevation_mode"]),
        card_radius_dp=int(pack["card_radius_dp"]),
        border_width_dp=int(pack["border_width_dp"]),
        blur_dp=blur_dp,
        shadow_offset_dp=int(pack["shadow_offset_dp"]),
        min_touch_target_dp=min_touch,
        budget_no_blur=budget_no_blur,
        composition_mode=contract.composition_mode,
    )


class ThemeGenerator:
    """Compiles a validated P3 DesignSystemSpec into Material 3 Compose theme files."""

    def build_ir(
        self,
        design_system: DesignSystemSpec,
        package_name: str,
        style_contract: Optional[ProjectStyleContract] = None,
    ) -> AndroidThemeIR:
        """Resolve DTCG tokens into AndroidThemeIR (fails closed on missing/broken tokens)."""
        engine = TokenEngine()
        val_res = engine.validate_dtcg(design_system.dtcg_tokens)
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
        light["surface-container"] = _resolve_optional_dtcg_value(leaves, "semantic.surface-container", "#F8FAFC")
        light["outline"] = _resolve_optional_dtcg_value(leaves, "semantic.outline", "#334155")
        light["success"] = _resolve_optional_dtcg_value(leaves, "semantic.success", "#16A34A")
        light["warning"] = _resolve_optional_dtcg_value(leaves, "semantic.warning", "#D97706")
        dark["surface-container"] = "#1E293B"
        dark["outline"] = "#475569"
        dark["success"] = "#4ADE80"
        dark["warning"] = "#FBBF24"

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

        tabular_numerals = design_system.typography.tabular_numerals_required
        motion_stiffness = float(design_system.motion.stiffness)
        motion_damping_ratio = float(design_system.motion.damping_ratio)
        style_pack_id: Optional[str] = None
        style_lock_sha256: Optional[str] = None
        surface_physics = SurfacePhysicsIR()

        if style_contract is not None:
            validate_style_schema_compatibility(style_contract)
            style_doc, _ = engine.generate_dtcg_for_style(style_contract)
            style_val = engine.validate_dtcg(style_doc)
            if not style_val.valid:
                raise ValueError(f"Invalid style-bound DTCG tokens: {'; '.join(style_val.errors)}")
            style_leaves = _flatten_tokens(style_doc)
            for k in ("surface", "on-surface", "primary", "on-primary", "error"):
                light[k] = _resolve_dtcg_value(style_leaves, f"theme.light.{k}")
                dark[k] = _resolve_dtcg_value(style_leaves, f"theme.dark.{k}")
            light["surface-container"] = _resolve_optional_dtcg_value(style_leaves, "semantic.surface-container", light["surface-container"])
            light["outline"] = _resolve_optional_dtcg_value(style_leaves, "semantic.outline", light["outline"])
            light["success"] = _resolve_optional_dtcg_value(style_leaves, "semantic.success", light["success"])
            light["warning"] = _resolve_optional_dtcg_value(style_leaves, "semantic.warning", light["warning"])

            pack = STYLE_PACK_CATALOG[style_contract.style_pack_id.value]
            surface_physics = _physics_from_contract(style_contract)
            radius_dp["card"] = surface_physics.card_radius_dp
            motion_stiffness = float(pack["spring_stiffness"])
            motion_damping_ratio = float(pack["spring_damping"])
            tabular_numerals = style_contract.numeric_precision == "financial_tabular"
            style_pack_id = style_contract.style_pack_id.value
            style_lock_sha256 = _style_contract_sha256(style_contract)

        return AndroidThemeIR(
            package_name=package_name,
            light_colors=light,
            dark_colors=dark,
            spacing_dp=spacing_dp,
            radius_dp=radius_dp,
            font_family=design_system.typography.font_family_primary,
            tabular_numerals_required=tabular_numerals,
            typography_styles=[s.model_dump() for s in design_system.typography.styles],
            motion_physics=design_system.motion.physics,
            motion_stiffness=motion_stiffness,
            motion_damping_ratio=motion_damping_ratio,
            style_pack_id=style_pack_id,
            style_lock_sha256=style_lock_sha256,
            surface_physics=surface_physics,
        )

    def emit_files(
        self,
        theme_ir: AndroidThemeIR,
        app_pascal: str,
        style_contract: Optional[ProjectStyleContract] = None,
    ) -> Tuple[Tuple[str, str], ...]:
        """Emit deterministic `Color.kt`, `Type.kt`, `Shape.kt`, `Motion.kt`, `Theme.kt`."""
        pkg = f"{theme_ir.package_name}.design"
        lc = theme_ir.light_colors
        dc = theme_ir.dark_colors

        physics = theme_ir.surface_physics
        style_pack_id = theme_ir.style_pack_id or "pack_bento_grid"
        tabular = theme_ir.tabular_numerals_required
        stiffness = theme_ir.motion_stiffness
        damping = theme_ir.motion_damping_ratio

        if style_contract is not None:
            validate_style_schema_compatibility(style_contract)
            physics = _physics_from_contract(style_contract)
            style_pack_id = style_contract.style_pack_id.value
            tabular = style_contract.numeric_precision == "financial_tabular"
            pack = STYLE_PACK_CATALOG[style_pack_id]
            stiffness = float(pack["spring_stiffness"])
            damping = float(pack["spring_damping"])

        elevation_enum = _ELEVATION_ENUM_MAP.get(physics.elevation_mode, "FLAT_TONAL")
        composition_enum = _COMPOSITION_ENUM_MAP.get(physics.composition_mode, "BENTO_GRID")

        light_container = lc.get("surface-container", "#F8FAFC")
        light_outline = lc.get("outline", "#334155")
        light_success = lc.get("success", "#16A34A")
        light_warning = lc.get("warning", "#D97706")
        dark_container = dc.get("surface-container", "#1E293B")
        dark_outline = dc.get("outline", "#475569")
        dark_success = dc.get("success", "#4ADE80")
        dark_warning = dc.get("warning", "#FBBF24")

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
                f"val LightSurfaceContainer = {_hex_to_compose_color(light_container)}",
                f"val LightOutline = {_hex_to_compose_color(light_outline)}",
                f"val LightSuccess = {_hex_to_compose_color(light_success)}",
                f"val LightWarning = {_hex_to_compose_color(light_warning)}",
                "",
                f"val DarkSurface = {_hex_to_compose_color(dc['surface'])}",
                f"val DarkOnSurface = {_hex_to_compose_color(dc['on-surface'])}",
                f"val DarkPrimary = {_hex_to_compose_color(dc['primary'])}",
                f"val DarkOnPrimary = {_hex_to_compose_color(dc['on-primary'])}",
                f"val DarkError = {_hex_to_compose_color(dc['error'])}",
                f"val DarkSurfaceContainer = {_hex_to_compose_color(dark_container)}",
                f"val DarkOutline = {_hex_to_compose_color(dark_outline)}",
                f"val DarkSuccess = {_hex_to_compose_color(dark_success)}",
                f"val DarkWarning = {_hex_to_compose_color(dark_warning)}",
                "",
            ]
        )

        tnum_prop = '    fontFeatureSettings = "tnum",\n' if tabular else ""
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
                f"        else spring(stiffness = {stiffness}f, dampingRatio = {damping}f, visibilityThreshold = 0.5.dp)",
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
                "import androidx.compose.runtime.CompositionLocalProvider",
                "import androidx.compose.ui.platform.LocalContext",
                "import dev.uniforge.uniui.tokens.LocalUniStyle",
                "import dev.uniforge.uniui.tokens.UniColorTokens",
                "import dev.uniforge.uniui.tokens.UniCompositionMode",
                "import dev.uniforge.uniui.tokens.UniElevationMode",
                "import dev.uniforge.uniui.tokens.UniMotionTokens",
                "import dev.uniforge.uniui.tokens.UniStyleContract",
                "import dev.uniforge.uniui.tokens.UniSurfacePhysics",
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
                "fun generatedUniStyleContract(darkTheme: Boolean = false): UniStyleContract = UniStyleContract(",
                f'    stylePackId = "{style_pack_id}",',
                f"    compositionMode = UniCompositionMode.{composition_enum},",
                "    colors = UniColorTokens(",
                "        primary = if (darkTheme) DarkPrimary else LightPrimary,",
                "        onPrimary = if (darkTheme) DarkOnPrimary else LightOnPrimary,",
                "        surface = if (darkTheme) DarkSurface else LightSurface,",
                "        onSurface = if (darkTheme) DarkOnSurface else LightOnSurface,",
                "        surfaceContainer = if (darkTheme) DarkSurfaceContainer else LightSurfaceContainer,",
                "        outline = if (darkTheme) DarkOutline else LightOutline,",
                "        error = if (darkTheme) DarkError else LightError,",
                "        success = if (darkTheme) DarkSuccess else LightSuccess,",
                "        warning = if (darkTheme) DarkWarning else LightWarning,",
                "        scrimFallback = if (darkTheme) DarkSurface else LightSurface,",
                "    ),",
                "    surfacePhysics = UniSurfacePhysics(",
                f"        elevationMode = UniElevationMode.{elevation_enum},",
                f"        cardRadiusDp = {physics.card_radius_dp},",
                f"        borderWidthDp = {physics.border_width_dp},",
                f"        blurRadiusDp = {int(physics.blur_dp)},",
                f"        shadowOffsetDp = {physics.shadow_offset_dp},",
                f"        minTouchTargetDp = {physics.min_touch_target_dp},",
                f"        budgetNoBlur = {str(physics.budget_no_blur).lower()},",
                "    ),",
                "    motion = UniMotionTokens(",
                f"        springStiffness = {stiffness}f,",
                f"        springDampingRatio = {damping}f,",
                "    ),",
                f"    tabularNumerals = {str(tabular).lower()},",
                ")",
                "",
                "val GeneratedUniStyleContract: UniStyleContract = generatedUniStyleContract(darkTheme = false)",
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
                "    val baseStyle = generatedUniStyleContract(darkTheme = resolvedDark)",
                "    val uniStyle = if (dynamicColor && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {",
                "        baseStyle.copy(",
                "            colors = baseStyle.colors.copy(",
                "                primary = colors.primary,",
                "                onPrimary = colors.onPrimary,",
                "                surface = colors.surface,",
                "                onSurface = colors.onSurface,",
                "                error = colors.error,",
                "                scrimFallback = colors.surface,",
                "            ),",
                "        )",
                "    } else {",
                "        baseStyle",
                "    }",
                "    CompositionLocalProvider(LocalUniStyle provides uniStyle) {",
                "        MaterialTheme(",
                "            colorScheme = colors,",
                f"            typography = {app_pascal}Typography,",
                f"            shapes = {app_pascal}Shapes,",
                "            content = content,",
                "        )",
                "    }",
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
