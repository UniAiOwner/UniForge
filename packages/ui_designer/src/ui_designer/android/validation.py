"""Safety, identifier normalization, and resource-bound validators for P4 (`WS-12`/`WS-20`)."""

from __future__ import annotations

import re
from typing import Dict, Iterable, Set

KOTLIN_KEYWORDS: Set[str] = {
    "as", "break", "class", "continue", "do", "else", "false", "for", "fun",
    "if", "in", "interface", "is", "null", "object", "package", "return",
    "super", "this", "throw", "true", "try", "typealias", "typeof", "val",
    "var", "when", "while",
}

_PACKAGE_SEG_RE = re.compile(r"^[a-z][a-z0-9_]*$")
_IDENT_PART_RE = re.compile(r"[A-Za-z0-9]+")
_MAX_SCREENS = 64
_MAX_COMPONENTS = 256


def validate_package_name(pkg: str) -> str:
    """Validate a Kotlin/Android package name safely (no traversal or keywords)."""
    if not isinstance(pkg, str) or not pkg.strip():
        raise ValueError("Package name must be a non-empty string")
    cleaned = pkg.strip()
    if ".." in cleaned or "/" in cleaned or "\\" in cleaned:
        raise ValueError(f"Unsafe path characters in package name: '{pkg}'")
    segments = cleaned.split(".")
    if len(segments) < 2:
        raise ValueError(f"Package name must have at least two dot-separated segments: '{pkg}'")
    for seg in segments:
        if seg in KOTLIN_KEYWORDS:
            raise ValueError(f"Package segment '{seg}' is a reserved Kotlin keyword")
        if not _PACKAGE_SEG_RE.fullmatch(seg):
            raise ValueError(f"Invalid package segment '{seg}' in '{pkg}'")
    return cleaned


def to_pascal_identifier(raw: str, suffix: str = "") -> str:
    """Convert an arbitrary UDC identifier into a safe Kotlin PascalCase identifier."""
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("Identifier cannot be empty")
    if ".." in raw or "/" in raw or "\\" in raw:
        raise ValueError(f"Unsafe path characters in identifier: '{raw}'")
    parts = _IDENT_PART_RE.findall(raw)
    if not parts:
        raise ValueError(f"Cannot normalize identifier '{raw}' into Kotlin symbol")
    joined = "".join(p[:1].upper() + p[1:] for p in parts)
    if joined[0].isdigit():
        joined = f"Ui{joined}"
    candidate = f"{joined}{suffix}"
    if candidate.lower() in KOTLIN_KEYWORDS:
        candidate = f"{candidate}Component"
    return candidate


def check_unique_normalized_names(raw_ids: Iterable[str], suffix: str = "") -> Dict[str, str]:
    """Normalize identifiers deterministically and fail closed on collisions."""
    mapping: Dict[str, str] = {}
    reverse: Dict[str, str] = {}
    for rid in raw_ids:
        norm = to_pascal_identifier(rid, suffix=suffix)
        if norm in reverse and reverse[norm] != rid:
            raise ValueError(f"Identifier normalization collision: '{rid}' and '{reverse[norm]}' both map to '{norm}'")
        mapping[rid] = norm
        reverse[norm] = rid
    return mapping


def enforce_compiler_bounds(screen_count: int, component_count: int) -> None:
    """Reject pathological input sizes safely."""
    if screen_count <= 0:
        raise ValueError("At least one screen is required for Android compilation")
    if screen_count > _MAX_SCREENS:
        raise ValueError(f"Screen count {screen_count} exceeds compiler bound {_MAX_SCREENS}")
    if component_count > _MAX_COMPONENTS:
        raise ValueError(f"Component count {component_count} exceeds compiler bound {_MAX_COMPONENTS}")


def escape_xml_text(value: str) -> str:
    """Escape XML special characters safely."""
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )
