"""E03 (Part 1): Four-Tier W3C DTCG Design Token Engine (`WS-05`)."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Set, Tuple

from ui_designer.core.intelligence_models import DTCGValidationResult
from ui_designer.design_system.color_engine import contrast_ratio, ensure_contrast

_ALIAS_RE = re.compile(r"^\{([a-zA-Z0-9_.-]+)\}$")
_HEX_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")

_ARCHETYPE_PALETTES: Dict[str, Dict[str, str]] = {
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
