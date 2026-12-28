"""E03 (Part 1): Four-Tier W3C DTCG Design Token Engine (`WS-05`)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

from ui_designer.core.intelligence_models import DTCGValidationResult
from ui_designer.design_intelligence.style_gate import (
    STYLE_PACK_CATALOG,
    ProjectStyleContract,
)
from ui_designer.design_system.color_engine import contrast_ratio, ensure_contrast

_ALIAS_RE = re.compile(r"^\{([a-zA-Z0-9_.-]+)\}$")
_HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")

_ARCHETYPE_PALETTES: Dict[str, Dict[str, str]] = {
    "WARM_EDITORIAL": {"primary": "#C24521", "secondary": "#0F766E", "error": "#DC2626", "success": "#16A34A", "warning": "#D97706"},
    "TACTILE_SHOP_POS": {"primary": "#0F766E", "secondary": "#0284C7", "error": "#DC2626", "success": "#16A34A", "warning": "#D97706"},
    "PHARMACY_PRECISION": {"primary": "#0369A1", "secondary": "#0D9488", "error": "#DC2626", "success": "#15803D", "warning": "#B45309"},
    "FINTECH_LEDGER": {"primary": "#1D4ED8", "secondary": "#047857", "error": "#DC2626", "success": "#16A34A", "warning": "#D97706"},
    "LINEAR_MINIMAL_WORKSPACE": {"primary": "#4F46E5", "secondary": "#0EA5E9", "error": "#DC2626", "success": "#16A34A", "warning": "#D97706"},
    "HIGH_CONTRAST_CLI": {"primary": "#0F766E", "secondary": "#2563EB", "error": "#B91C1C", "success": "#15803D", "warning": "#B45309"},
}


def _flatten_tokens(node: Dict[str, Any], prefix: str = "") -> Dict[str, Dict[str, Any]]:
    """Collect leaf DTCG token objects keyed by dotted path."""
    leaves: Dict[str, Dict[str, Any]] = {}
    for key, val in node.items():
        if key.startswith("$"):
            continue
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(val, dict):
            if "$value" in val:
                leaves[path] = val
            else:
                leaves.update(_flatten_tokens(val, path))
    return leaves


class TokenEngine:
    """Generates and validates 4-tier W3C DTCG (`2025.10`) design token documents."""

    DTCG_VERSION = "2025.10"

    def generate_dtcg(
        self,
        archetype: str = "LINEAR_MINIMAL_WORKSPACE",
        *,
        allow_contrast_healing: bool = True,
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        """Build a 4-tier DTCG document (primitive, semantic, component, theme) with WCAG checks."""
        brand = _ARCHETYPE_PALETTES.get(archetype, _ARCHETYPE_PALETTES["LINEAR_MINIMAL_WORKSPACE"])
        adjustments: List[Dict[str, Any]] = []

        light_surface = "#FFFFFF"
        dark_surface = "#111827"
        light_primary = brand["primary"]
        dark_primary = "#38BDF8" if archetype in {"FINTECH_LEDGER", "LINEAR_MINIMAL_WORKSPACE"} else "#2DD4BF"

        on_primary_light = "#FFFFFF"
        if contrast_ratio(on_primary_light, light_primary) < 4.5 and allow_contrast_healing:
            healed = ensure_contrast(on_primary_light, light_primary, 4.5)
            adjustments.append({"pair": "light.on-primary/primary", "original": on_primary_light, "adjusted": healed, "reason": "WCAG >= 4.5:1"})
            on_primary_light = healed

        on_primary_dark = "#0F172A"
        if contrast_ratio(on_primary_dark, dark_primary) < 4.5 and allow_contrast_healing:
            healed = ensure_contrast(on_primary_dark, dark_primary, 4.5)
            adjustments.append({"pair": "dark.on-primary/primary", "original": on_primary_dark, "adjusted": healed, "reason": "WCAG >= 4.5:1"})
            on_primary_dark = healed

        doc: Dict[str, Any] = {
            "$schema": "https://tr.designtokens.org/format/",
            "$extensions": {"uniforge.dtcg_version": self.DTCG_VERSION, "uniforge.archetype": archetype},
            "primitive": {
                "color": {
                    "brand": {
                        "light-primary": {"$type": "color", "$value": light_primary},
                        "dark-primary": {"$type": "color", "$value": dark_primary},
                        "on-light-primary": {"$type": "color", "$value": on_primary_light},
                        "on-dark-primary": {"$type": "color", "$value": on_primary_dark},
                        "secondary": {"$type": "color", "$value": brand["secondary"]},
                    },
                    "neutral": {
                        "white": {"$type": "color", "$value": light_surface},
                        "slate-50": {"$type": "color", "$value": "#F8FAFC"},
                        "slate-100": {"$type": "color", "$value": "#F1F5F9"},
                        "slate-300": {"$type": "color", "$value": "#CBD5E1"},
                        "slate-700": {"$type": "color", "$value": "#334155"},
                        "slate-900": {"$type": "color", "$value": "#0F172A"},
                        "gray-900": {"$type": "color", "$value": dark_surface},
                    },
                    "status": {
                        "error-light": {"$type": "color", "$value": brand["error"]},
                        "error-dark": {"$type": "color", "$value": "#F87171"},
                        "success": {"$type": "color", "$value": brand["success"]},
                        "warning": {"$type": "color", "$value": brand["warning"]},
                    },
                },
                "spacing": {
                    "1": {"$type": "dimension", "$value": "4dp"},
                    "2": {"$type": "dimension", "$value": "8dp"},
                    "4": {"$type": "dimension", "$value": "16dp"},
                    "6": {"$type": "dimension", "$value": "24dp"},
                },
                "radius": {
                    "md": {"$type": "dimension", "$value": "12dp"},
                    "lg": {"$type": "dimension", "$value": "16dp"},
                },
            },
            "semantic": {
                "surface": {"$type": "color", "$value": "{primitive.color.neutral.white}"},
                "surface-container": {"$type": "color", "$value": "{primitive.color.neutral.slate-50}"},
                "surface-variant": {"$type": "color", "$value": "{primitive.color.neutral.slate-100}"},
                "on-surface": {"$type": "color", "$value": "{primitive.color.neutral.slate-900}"},
                "primary": {"$type": "color", "$value": "{primitive.color.brand.light-primary}"},
                "on-primary": {"$type": "color", "$value": "{primitive.color.brand.on-light-primary}"},
                "secondary": {"$type": "color", "$value": "{primitive.color.brand.secondary}"},
                "error": {"$type": "color", "$value": "{primitive.color.status.error-light}"},
                "success": {"$type": "color", "$value": "{primitive.color.status.success}"},
                "warning": {"$type": "color", "$value": "{primitive.color.status.warning}"},
                "outline": {"$type": "color", "$value": "{primitive.color.neutral.slate-700}"},
                "focus-ring": {"$type": "color", "$value": "{primitive.color.brand.light-primary}"},
            },
            "component": {
                "button": {
                    "background": {"$type": "color", "$value": "{semantic.primary}"},
                    "foreground": {"$type": "color", "$value": "{semantic.on-primary}"},
                    "radius": {"$type": "dimension", "$value": "{primitive.radius.md}"},
                },
                "card": {
                    "background": {"$type": "color", "$value": "{semantic.surface-container}"},
                    "border": {"$type": "color", "$value": "{semantic.outline}"},
                    "padding": {"$type": "dimension", "$value": "{primitive.spacing.4}"},
                },
                "input": {
                    "background": {"$type": "color", "$value": "{semantic.surface}"},
                    "border": {"$type": "color", "$value": "{semantic.outline}"},
                    "focus": {"$type": "color", "$value": "{semantic.focus-ring}"},
                    "error": {"$type": "color", "$value": "{semantic.error}"},
                },
            },
            "theme": {
                "light": {
                    "surface": {"$type": "color", "$value": "{primitive.color.neutral.white}"},
                    "on-surface": {"$type": "color", "$value": "{primitive.color.neutral.slate-900}"},
                    "primary": {"$type": "color", "$value": "{primitive.color.brand.light-primary}"},
                    "on-primary": {"$type": "color", "$value": "{primitive.color.brand.on-light-primary}"},
                    "error": {"$type": "color", "$value": "{primitive.color.status.error-light}"},
                },
                "dark": {
                    "surface": {"$type": "color", "$value": "{primitive.color.neutral.gray-900}"},
                    "on-surface": {"$type": "color", "$value": "{primitive.color.neutral.slate-50}"},
                    "primary": {"$type": "color", "$value": "{primitive.color.brand.dark-primary}"},
                    "on-primary": {"$type": "color", "$value": "{primitive.color.brand.on-dark-primary}"},
                    "error": {"$type": "color", "$value": "{primitive.color.status.error-dark}"},
                },
            },
        }
        return doc, adjustments

    def validate_dtcg(self, doc: Dict[str, Any]) -> DTCGValidationResult:
        """Validate 4-tier presence, `$type`/`$value`, aliases, cycles, and theme contrast."""
        errors: List[str] = []
        warnings: List[str] = []
        for tier in ("primitive", "semantic", "component", "theme"):
            if tier not in doc or not isinstance(doc[tier], dict):
                errors.append(f"Missing required token tier '{tier}'")

        leaves = _flatten_tokens(doc)
        if not leaves:
            errors.append("No DTCG leaf tokens found")
            return DTCGValidationResult(valid=False, dtcg_version=self.DTCG_VERSION, errors=errors)

        resolved: Dict[str, Any] = {}
        for path, token in leaves.items():
            if "$type" not in token or not isinstance(token["$type"], str) or not token["$type"].strip():
                errors.append(f"{path}: missing or invalid '$type'")
            val = token.get("$value")
            if val is None or (isinstance(val, str) and not val.strip()):
                errors.append(f"{path}: missing '$value'")

        def _resolve(path: str, visiting: Set[str]) -> Tuple[Any, str | None]:
            if path in resolved:
                return resolved[path], leaves[path].get("$type")
            if path in visiting:
                raise ValueError(f"Circular token reference detected involving '{path}'")
            if path not in leaves:
                raise KeyError(f"Broken token reference '{path}'")
            visiting.add(path)
            raw = leaves[path].get("$value")
            expected_type = leaves[path].get("$type")
            if isinstance(raw, str):
                m = _ALIAS_RE.fullmatch(raw.strip())
                if m:
                    target_val, target_type = _resolve(m.group(1), visiting)
                    if expected_type and target_type and expected_type != target_type:
                        raise TypeError(f"Type mismatch at '{path}': {expected_type} != {target_type}")
                    resolved[path] = target_val
                    visiting.remove(path)
                    return target_val, expected_type or target_type
            resolved[path] = raw
            visiting.remove(path)
            return raw, expected_type

        for path in sorted(leaves.keys()):
            try:
                val, ttype = _resolve(path, set())
                if ttype == "color" and isinstance(val, str) and not _HEX_RE.fullmatch(val):
                    errors.append(f"{path}: invalid color value '{val}'")
            except (ValueError, KeyError, TypeError) as exc:
                errors.append(str(exc))

        # Validate resolved light/dark theme contrast pairs via P1 color_engine
        for mode in ("light", "dark"):
            for fg_k, bg_k in (("on-surface", "surface"), ("on-primary", "primary"), ("error", "surface")):
                fg_p = f"theme.{mode}.{fg_k}"
                bg_p = f"theme.{mode}.{bg_k}"
                if fg_p in resolved and bg_p in resolved:
                    fg_v, bg_v = resolved[fg_p], resolved[bg_p]
                    if isinstance(fg_v, str) and isinstance(bg_v, str) and _HEX_RE.fullmatch(fg_v) and _HEX_RE.fullmatch(bg_v):
                        ratio = contrast_ratio(fg_v, bg_v)
                        if ratio < 4.5:
                            errors.append(f"{fg_p}/{bg_p}: contrast {ratio}:1 < 4.5:1")

        return DTCGValidationResult(
            valid=len(errors) == 0,
            dtcg_version=self.DTCG_VERSION,
            resolved_count=len(resolved),
            errors=errors,
            warnings=warnings,
        )

    def serialize_dtcg(self, doc: Dict[str, Any]) -> str:
        """Deterministic JSON serialization of a DTCG document."""
        return json.dumps(doc, indent=2, sort_keys=True) + "\n"

    def generate_dtcg_for_style(
        self,
        contract: ProjectStyleContract,
        *,
        allow_contrast_healing: bool = True,
    ) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        """Build 9-axis W3C DTCG 2025.10 document bound to an explicit ProjectStyleContract."""
        doc, adjustments = self.generate_dtcg(
            archetype=contract.archetype,
            allow_contrast_healing=allow_contrast_healing,
        )
        pack = STYLE_PACK_CATALOG[contract.style_pack_id.value]
        blur_dp = 0 if contract.a11y_floor == "budget_no_blur" else int(pack["blur_dp"])
        min_touch = 56 if contract.operator_speed == "pos_rapid" or contract.a11y_floor == "aaa_52dp" else 48

        if contract.brand_seed:
            seed = contract.brand_seed.strip()
            doc["primitive"]["color"]["brand"]["light-primary"]["$value"] = seed
            on_seed = "#FFFFFF"
            if contrast_ratio(on_seed, seed) < 4.5 and allow_contrast_healing:
                if contrast_ratio("#0F172A", seed) >= 4.5:
                    healed = "#0F172A"
                else:
                    healed = ensure_contrast("#0F172A", seed, 4.5)
                adjustments.append({"pair": "brand_seed.on-primary/primary", "original": on_seed, "adjusted": healed, "reason": "WCAG >= 4.5:1"})
                on_seed = healed
            doc["primitive"]["color"]["brand"]["on-light-primary"]["$value"] = on_seed

        # Enforce WCAG 1.4.11 >= 3.0:1 non-text border contrast (especially critical for Neumorphism)
        surface_hex = doc["primitive"]["color"]["neutral"]["white"]["$value"]
        outline_hex = doc["primitive"]["color"]["neutral"]["slate-700"]["$value"]
        if contrast_ratio(outline_hex, surface_hex) < 3.0 and allow_contrast_healing:
            outline_hex = ensure_contrast(outline_hex, surface_hex, 3.0)
            doc["primitive"]["color"]["neutral"]["slate-700"]["$value"] = outline_hex
            adjustments.append({"pair": "non_text.outline/surface", "original": outline_hex, "adjusted": outline_hex, "reason": "WCAG 1.4.11 >= 3.0:1"})

        doc["$extensions"]["uniforge.style_pack"] = contract.style_pack_id.value
        doc["$extensions"]["uniforge.composition_mode"] = contract.composition_mode
        doc["$extensions"]["uniforge.schema_version"] = contract.schema_version

        # 9-axis surface physics, motion, touch, and scrim tokens
        doc["primitive"]["radius"]["card"] = {"$type": "dimension", "$value": f"{pack['card_radius_dp']}dp"}
        doc["semantic"]["border"] = {
            "width": {"$type": "dimension", "$value": f"{pack['border_width_dp']}dp"},
            "color": {"$type": "color", "$value": "{semantic.outline}"},
        }
        doc["semantic"]["elevation"] = {
            "mode": {"$type": "string", "$value": str(pack["elevation_mode"])},
            "blur-radius": {"$type": "dimension", "$value": f"{blur_dp}dp"},
            "shadow-offset": {"$type": "dimension", "$value": f"{pack['shadow_offset_dp']}dp"},
        }
        doc["semantic"]["motion"] = {
            "stiffness": {"$type": "number", "$value": float(pack["spring_stiffness"])},
            "damping-ratio": {"$type": "number", "$value": float(pack["spring_damping"])},
            "reduced-motion-ms": {"$type": "number", "$value": 90},
        }
        doc["semantic"]["touch"] = {
            "min-target": {"$type": "dimension", "$value": f"{min_touch}dp"},
        }
        doc["semantic"]["scrim"] = {
            "fallback": {"$type": "color", "$value": "{primitive.color.neutral.white}"},
        }
        return doc, adjustments

    def emit_style_artifacts(
        self,
        contract: ProjectStyleContract,
        output_dir: Path,
        *,
        package_name: str = "dev.uniforge.uniui.tokens",
    ) -> Dict[str, Path]:
        """Emit Kotlin UniStylePack.kt and CSS uniui-tokens.css for zero-logic re-skinning."""
        doc, _ = self.generate_dtcg_for_style(contract)
        pack = STYLE_PACK_CATALOG[contract.style_pack_id.value]
        budget_no_blur = contract.a11y_floor == "budget_no_blur"
        blur_dp = 0 if budget_no_blur else int(pack["blur_dp"])
        min_touch = 56 if contract.operator_speed == "pos_rapid" or contract.a11y_floor == "aaa_52dp" else 48
        primary_hex = doc["primitive"]["color"]["brand"]["light-primary"]["$value"].lstrip("#")
        on_primary_hex = doc["primitive"]["color"]["brand"]["on-light-primary"]["$value"].lstrip("#")
        surface_hex = doc["primitive"]["color"]["neutral"]["white"]["$value"].lstrip("#")
        on_surface_hex = doc["primitive"]["color"]["neutral"]["slate-900"]["$value"].lstrip("#")
        surface_container_hex = doc["primitive"]["color"]["neutral"]["slate-50"]["$value"].lstrip("#")
        outline_hex = doc["primitive"]["color"]["neutral"]["slate-700"]["$value"].lstrip("#")
        error_hex = doc["primitive"]["color"]["status"]["error-light"]["$value"].lstrip("#")
        success_hex = doc["primitive"]["color"]["status"]["success"]["$value"].lstrip("#")
        warning_hex = doc["primitive"]["color"]["status"]["warning"]["$value"].lstrip("#")
        scrim_fallback_hex = surface_hex
        elevation_enum = str(pack["elevation_mode"]).upper()
        composition_enum = contract.composition_mode.upper()

        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        kt_path = out / "UniStylePack.kt"
        css_path = out / "uniui-tokens.css"

        token_imports = (
            ""
            if package_name == "dev.uniforge.uniui.tokens"
            else (
                "import dev.uniforge.uniui.tokens.UniColorTokens\n"
                "import dev.uniforge.uniui.tokens.UniCompositionMode\n"
                "import dev.uniforge.uniui.tokens.UniElevationMode\n"
                "import dev.uniforge.uniui.tokens.UniMotionTokens\n"
                "import dev.uniforge.uniui.tokens.UniStyleContract\n"
                "import dev.uniforge.uniui.tokens.UniSurfacePhysics\n"
            )
        )

        kt_src = (
            f"package {package_name}\n\n"
            "import androidx.compose.ui.graphics.Color\n"
            f"{token_imports}\n"
            f"// Auto-generated by UniDesign StyleGate ({contract.style_pack_id.value})\n"
            "object GeneratedUniStylePack {\n"
            f'    const val STYLE_PACK_ID: String = "{contract.style_pack_id.value}"\n'
            f'    const val COMPOSITION_MODE: String = "{contract.composition_mode}"\n'
            f'    const val ELEVATION_MODE: String = "{pack["elevation_mode"]}"\n'
            f"    const val CARD_RADIUS_DP: Int = {pack['card_radius_dp']}\n"
            f"    const val BORDER_WIDTH_DP: Int = {pack['border_width_dp']}\n"
            f"    const val BLUR_RADIUS_DP: Int = {blur_dp}\n"
            f"    const val SHADOW_OFFSET_DP: Int = {pack['shadow_offset_dp']}\n"
            f"    const val MIN_TOUCH_TARGET_DP: Int = {min_touch}\n"
            f"    const val BUDGET_NO_BLUR: Boolean = {str(budget_no_blur).lower()}\n"
            f"    const val SPRING_STIFFNESS: Float = {pack['spring_stiffness']}f\n"
            f"    const val SPRING_DAMPING: Float = {pack['spring_damping']}f\n"
            f"    const val TABULAR_NUMERALS: Boolean = {str(contract.numeric_precision == 'financial_tabular').lower()}\n"
            f"    const val PRIMARY_HEX: Long = 0xFF{primary_hex.upper()}L\n"
            f"    const val ON_PRIMARY_HEX: Long = 0xFF{on_primary_hex.upper()}L\n"
            f"    const val SURFACE_HEX: Long = 0xFF{surface_hex.upper()}L\n"
            f"    const val ON_SURFACE_HEX: Long = 0xFF{on_surface_hex.upper()}L\n"
            f"    const val SURFACE_CONTAINER_HEX: Long = 0xFF{surface_container_hex.upper()}L\n"
            f"    const val OUTLINE_HEX: Long = 0xFF{outline_hex.upper()}L\n"
            f"    const val ERROR_HEX: Long = 0xFF{error_hex.upper()}L\n"
            f"    const val SUCCESS_HEX: Long = 0xFF{success_hex.upper()}L\n"
            f"    const val WARNING_HEX: Long = 0xFF{warning_hex.upper()}L\n"
            f"    const val SCRIM_FALLBACK_HEX: Long = 0xFF{scrim_fallback_hex.upper()}L\n"
            "}\n\n"
            "val GeneratedUniStyleContract: UniStyleContract = UniStyleContract(\n"
            f'    stylePackId = "{contract.style_pack_id.value}",\n'
            f"    compositionMode = UniCompositionMode.{composition_enum},\n"
            "    colors = UniColorTokens(\n"
            f"        primary = Color(0xFF{primary_hex.upper()}),\n"
            f"        onPrimary = Color(0xFF{on_primary_hex.upper()}),\n"
            f"        surface = Color(0xFF{surface_hex.upper()}),\n"
            f"        onSurface = Color(0xFF{on_surface_hex.upper()}),\n"
            f"        surfaceContainer = Color(0xFF{surface_container_hex.upper()}),\n"
            f"        outline = Color(0xFF{outline_hex.upper()}),\n"
            f"        error = Color(0xFF{error_hex.upper()}),\n"
            f"        success = Color(0xFF{success_hex.upper()}),\n"
            f"        warning = Color(0xFF{warning_hex.upper()}),\n"
            f"        scrimFallback = Color(0xFF{scrim_fallback_hex.upper()}),\n"
            "    ),\n"
            "    surfacePhysics = UniSurfacePhysics(\n"
            f"        elevationMode = UniElevationMode.{elevation_enum},\n"
            f"        cardRadiusDp = {pack['card_radius_dp']},\n"
            f"        borderWidthDp = {pack['border_width_dp']},\n"
            f"        blurRadiusDp = {blur_dp},\n"
            f"        shadowOffsetDp = {pack['shadow_offset_dp']},\n"
            f"        minTouchTargetDp = {min_touch},\n"
            f"        budgetNoBlur = {str(budget_no_blur).lower()},\n"
            "    ),\n"
            "    motion = UniMotionTokens(\n"
            f"        springStiffness = {pack['spring_stiffness']}f,\n"
            f"        springDampingRatio = {pack['spring_damping']}f,\n"
            "    ),\n"
            f"    tabularNumerals = {str(contract.numeric_precision == 'financial_tabular').lower()},\n"
            ")\n"
        )
        css_src = (
            f"/* Auto-generated by UniDesign StyleGate ({contract.style_pack_id.value}) */\n"
            ":root {\n"
            f"  --uni-style-pack: {contract.style_pack_id.value};\n"
            f"  --uni-composition-mode: {contract.composition_mode};\n"
            f"  --uni-elevation-mode: {pack['elevation_mode']};\n"
            f"  --uni-primary: #{primary_hex.upper()};\n"
            f"  --uni-on-primary: #{on_primary_hex.upper()};\n"
            f"  --uni-surface: #{surface_hex.upper()};\n"
            f"  --uni-on-surface: #{on_surface_hex.upper()};\n"
            f"  --uni-outline: #{outline_hex.upper()};\n"
            f"  --uni-radius-card: {pack['card_radius_dp']}px;\n"
            f"  --uni-border-width: {pack['border_width_dp']}px;\n"
            f"  --uni-blur-radius: {blur_dp}px;\n"
            f"  --uni-shadow-offset: {pack['shadow_offset_dp']}px;\n"
            f"  --uni-touch-min: {min_touch}px;\n"
            "}\n"
        )
        kt_path.write_text(kt_src, encoding="utf-8")
        css_path.write_text(css_src, encoding="utf-8")
        return {"kotlin": kt_path, "css": css_path}

    def validate_token_references(self, token_refs: List[str], dtcg_doc: Dict[str, Any]) -> List[str]:
        """Validate that every semantic token reference resolves in the shared DTCG document."""
        leaves = _flatten_tokens(dtcg_doc)
        spacing_aliases = {"xs": "1", "sm": "2", "md": "4", "lg": "6"}
        missing: List[str] = []
        for ref in token_refs:
            if ref in leaves:
                continue
            parts = ref.split(".", 1)
            candidates = [f"primitive.{ref}", f"semantic.{ref}", f"theme.light.{ref}"]
            if len(parts) == 2 and parts[0] == "color":
                candidates.append(f"theme.light.{parts[1]}")
            if len(parts) == 2 and parts[0] == "spacing" and parts[1] in spacing_aliases:
                candidates.append(f"primitive.spacing.{spacing_aliases[parts[1]]}")
            if not any(c in leaves for c in candidates):
                missing.append(f"Unknown token reference '{ref}'")
        return missing
