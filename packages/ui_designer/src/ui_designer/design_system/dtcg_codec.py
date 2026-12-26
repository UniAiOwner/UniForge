"""
W3C Design Tokens Community Group (DTCG) Codec & Compose Kotlin Emitter.
Provides pure-Python Style Dictionary / Terrazzo parity without Node.js runtime bloat:
  - Parses W3C DTCG JSON ($value, $type, $description) with alias resolution ({group.token}).
  - Exports flat token maps back to W3C DTCG JSON.
  - Compiles resolved color/dimension tokens to Jetpack Compose DesignTokens.kt.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


_ALIAS_RE = re.compile(r"^\{([A-Za-z0-9_.-]+)\}$")


class DTCGToken(BaseModel):
    path: str
    token_type: str
    raw_value: Any
    resolved_value: Any
    description: str = ""


class DTCGDocument(BaseModel):
    tokens: Dict[str, DTCGToken] = Field(default_factory=dict)


def _flatten_dtcg(node: Dict[str, Any], prefix: str = "", inherited_type: Optional[str] = None) -> List[DTCGToken]:
    current_type = str(node["$type"]) if "$type" in node else inherited_type
    if "$value" in node:
        return [
            DTCGToken(
                path=prefix,
                token_type=current_type or "unknown",
                raw_value=node["$value"],
                resolved_value=node["$value"],
                description=str(node.get("$description", "")),
            )
        ]

    collected: List[DTCGToken] = []
    for key, val in node.items():
        if key.startswith("$") or not isinstance(val, dict):
            continue
        next_prefix = f"{prefix}.{key}" if prefix else key
        collected.extend(_flatten_dtcg(val, prefix=next_prefix, inherited_type=current_type))
    return collected


def parse_dtcg_json(json_text: str) -> DTCGDocument:
    """Parses W3C DTCG JSON and resolves {alias.path} references (fail-closed on cycles)."""
    raw_obj = json.loads(json_text)
    if not isinstance(raw_obj, dict):
        raise ValueError("DTCG root must be a JSON object")

    flat_list = _flatten_dtcg(raw_obj)
    token_map: Dict[str, DTCGToken] = {t.path: t for t in flat_list}

    def _resolve(path: str, seen: set[str]) -> Any:
        if path in seen:
            raise ValueError(f"Cyclic DTCG token alias detected at '{path}'")
        tok = token_map[path]
        val = tok.raw_value
        if isinstance(val, str):
            m = _ALIAS_RE.match(val.strip())
            if m:
                target_path = m.group(1)
                if target_path not in token_map:
                    raise KeyError(f"Unresolved DTCG alias '{target_path}' referenced by '{path}'")
                return _resolve(target_path, seen | {path})
        return val

    for path, tok in token_map.items():
        tok.resolved_value = _resolve(path, set())

    return DTCGDocument(tokens=token_map)


def export_dtcg_json(doc: DTCGDocument, indent: int = 2) -> str:
    """Exports a DTCGDocument back into nested W3C DTCG JSON format."""
    root: Dict[str, Any] = {}
    for path, tok in sorted(doc.tokens.items()):
        parts = path.split(".")
        cursor = root
        for part in parts[:-1]:
            cursor = cursor.setdefault(part, {})
        leaf: Dict[str, Any] = {"$type": tok.token_type, "$value": tok.raw_value}
        if tok.description:
            leaf["$description"] = tok.description
        cursor[parts[-1]] = leaf
    return json.dumps(root, indent=indent)


def _to_pascal_case(token_path: str) -> str:
    parts = re.split(r"[._-]+", token_path)
    return "".join(p[:1].upper() + p[1:] for p in parts if p)


def _format_compose_color(hex_str: str) -> Optional[str]:
    cleaned = hex_str.strip().lstrip("#")
    if len(cleaned) == 6 and re.fullmatch(r"[0-9A-Fa-f]{6}", cleaned):
        return f"Color(0xFF{cleaned.upper()})"
    if len(cleaned) == 8 and re.fullmatch(r"[0-9A-Fa-f]{8}", cleaned):
        return f"Color(0x{cleaned.upper()})"
    return None


def compile_dtcg_to_compose_kotlin(
    doc: DTCGDocument,
    package_name: str = "com.uniai.design.tokens",
    object_name: str = "DesignTokens",
) -> str:
    """Compiles resolved W3C DTCG tokens into a Jetpack Compose Kotlin object."""
    lines = [
        f"package {package_name}",
        "",
        "import androidx.compose.ui.graphics.Color",
        "import androidx.compose.ui.unit.dp",
        "",
        f"object {object_name} {{",
    ]

    for path, tok in sorted(doc.tokens.items()):
        prop_name = _to_pascal_case(path)
        val_str = str(tok.resolved_value).strip()
        if tok.token_type == "color":
            color_expr = _format_compose_color(val_str)
            if color_expr:
                lines.append(f"    val {prop_name} = {color_expr}")
        elif tok.token_type == "dimension":
            num_match = re.match(r"^([0-9]+(?:\.[0-9]+)?)\s*(?:dp|px)?$", val_str, re.IGNORECASE)
            if num_match:
                lines.append(f"    val {prop_name} = {num_match.group(1)}.dp")

    lines.append("}")
    lines.append("")
    return "\n".join(lines)
