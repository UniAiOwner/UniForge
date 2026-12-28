#!/usr/bin/env python3
"""Validate UniDesign JSON tokens against Android Compose semantic declarations."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ROOT.parents[1]
REGISTRY = ROOT / "design/tokens/unidesign.tokens.json"
THEME = REPO_ROOT / "sdk/uniui/uniui-tokens/src/commonMain/kotlin/dev/uniforge/uniui/tokens/UniDesignTheme.kt"

COLOR_SYMBOLS = {
    "canvas": "CanvasLight", "surface": "SurfaceLight",
    "surfaceSubtle": "SurfaceSubtleLight", "surfaceRaised": "SurfaceRaisedLight",
    "text": "Ink", "textSecondary": "InkSecondary", "border": "BorderLight",
    "borderStrong": "BorderStrongLight", "primary": "Primary",
    "onPrimary": None, "primaryContainer": "PrimarySoft",
    "onPrimaryContainer": "Evergreen", "peach": "Peach", "sage": "Sage",
    "evergreen": "Evergreen", "marigold": "Marigold", "mistBlue": "MistBlue",
    "success": "Success", "warning": "Warning", "danger": "Danger", "info": "Info",
    "secondary": "Evergreen", "onSecondary": None,
    "secondaryContainer": "SecondaryContainerLight",
    "onSecondaryContainer": "Evergreen", "tertiary": "MistBlue",
    "onTertiary": "Evergreen", "error": "Danger", "onError": "ErrorOnLight",
    "atmosphericPeach": "AtmosphericPeachLight",
    "atmosphericLavender": "AtmosphericLavenderLight",
    "coralSoft": "CoralSoftLight", "onCoralSoft": "OnCoralSoftLight",
    "rose": "RoseLight", "onRose": None,
    "roseSoft": "RoseSoftLight", "onRoseSoft": "OnRoseSoftLight",
    "indigo": "IndigoLight", "onIndigo": None,
    "indigoSoft": "IndigoSoftLight", "onIndigoSoft": "OnIndigoSoftLight",
    "amberSoft": "AmberSoftLight", "onAmberSoft": "OnAmberSoftLight",
    "emeraldSoft": "EmeraldSoftLight", "onEmeraldSoft": "OnEmeraldSoftLight",
    "skeletonBase": "SkeletonBaseLight",
    "skeletonHighlight": "SkeletonHighlightLight",
}
DARK_SYMBOLS = {
    "canvas": "CanvasDark", "surface": "SurfaceDark",
    "surfaceRaised": "SurfaceRaisedDark",
    "surfaceSubtle": "SurfaceSubtleDark", "text": "InkDark",
    "textSecondary": "InkSecondaryDark", "border": "BorderDark",
    "borderStrong": "BorderStrongDark", "primary": "PrimaryDark",
    "onPrimary": "OnPrimaryDark", "primaryContainer": "PrimaryContainerDark",
    "onPrimaryContainer": "OnPrimaryContainerDark", "secondary": "SecondaryDark",
    "onSecondary": "OnSecondaryDark", "secondaryContainer": "SecondaryContainerDark",
    "onSecondaryContainer": "OnSecondaryContainerDark", "tertiary": "TertiaryDark",
    "onTertiary": "OnTertiaryDark", "error": "ErrorDark", "onError": "OnErrorDark",
    "success": "SuccessDark", "onSuccess": "OnSuccessDark",
    "warning": "WarningDark", "onWarning": "OnWarningDark",
    "info": "InfoDark", "onInfo": "OnInfoDark",
    "danger": "ErrorDark", "onDanger": "OnErrorDark",
    "atmosphericPeach": "AtmosphericPeachDark",
    "atmosphericLavender": "AtmosphericLavenderDark",
    "coralSoft": "CoralSoftDark", "onCoralSoft": "OnCoralSoftDark",
    "rose": "RoseDark", "onRose": "OnRoseDark",
    "roseSoft": "RoseSoftDark", "onRoseSoft": "OnRoseSoftDark",
    "indigo": "IndigoDark", "onIndigo": "OnIndigoDark",
    "indigoSoft": "IndigoSoftDark", "onIndigoSoft": "OnIndigoSoftDark",
    "amberSoft": "AmberSoftDark", "onAmberSoft": "OnAmberSoftDark",
    "emeraldSoft": "EmeraldSoftDark", "onEmeraldSoft": "OnEmeraldSoftDark",
    "skeletonBase": "SkeletonBaseDark",
    "skeletonHighlight": "SkeletonHighlightDark",
}
SHAPE_SYMBOLS = {"xs": "RadiusXs", "sm": "RadiusSm", "md": "RadiusMd",
                 "lg": "RadiusLg", "xl": "RadiusXl"}
SPACING_SYMBOLS = {"xs": "SpaceXs", "sm": "SpaceSm", "md": "SpaceMd",
                   "lg": "SpaceLg", "xl": "SpaceXl", "xxl": "SpaceXxl",
                   "xxxl": "SpaceXxxl"}
MOTION_SYMBOLS = {"instant": "InstantMs", "short": "ShortMs",
                  "standard": "StandardMs", "emphasized": "EmphasizedMs"}
TYPOGRAPHY_SYMBOLS = {
    "displayLarge": (57, 64), "headlineLarge": (32, 40),
    "headlineMedium": (28, 36), "titleLarge": (22, 28),
    "titleMedium": (16, 24), "bodyLarge": (16, 24),
    "bodyMedium": (14, 20), "bodySmall": (12, 16),
    "labelLarge": (14, 20), "labelMedium": (12, 16),
}


def fail(message: str) -> None:
    print(f"FAIL: {message}", file=sys.stderr)
    raise SystemExit(1)


def parse_hex(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    if len(value) != 6:
        fail(f"Expected #RRGGBB token, got {value!r}")
    return tuple(int(value[index:index + 2], 16) for index in (0, 2, 4))


def luminance(value: str) -> float:
    channels = []
    for channel in parse_hex(value):
        normalized = channel / 255
        channels.append(normalized / 12.92 if normalized <= 0.04045
                        else ((normalized + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast(foreground: str, background: str) -> float:
    first, second = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (first + 0.05) / (second + 0.05)


def assert_color(theme_name: str, key: str, value: str, symbol: str | None,
                 source: str) -> None:
    if symbol is None or symbol == "ErrorOnLight":
        expected = "Color.White"
        if value.upper() != "#FFFFFF" or expected not in source:
            fail(f"{theme_name}.{key} expects {expected} for {value}")
        if symbol == "ErrorOnLight" and not re.search(r"val\s+ErrorOnLight\s*=\s*Color\.White", source):
            fail("Compose token declaration missing: UniColors.ErrorOnLight")
        return
    match = re.search(
        rf"val\s+{re.escape(symbol)}\s*=\s*Color\(0xFF([0-9A-Fa-f]{{6}})\)",
        source,
    )
    if not match:
        fail(f"Compose token declaration missing: UniColors.{symbol}")
    actual = "#" + match.group(1).upper()
    if actual != value.upper():
        fail(f"Token drift {theme_name}.{key}: JSON {value}, Compose {actual}")


def main() -> None:
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    source = THEME.read_text(encoding="utf-8")

    for key, value in registry["themes"]["light"]["color"].items():
        if key not in COLOR_SYMBOLS:
            fail(f"No Compose mapping defined for light color role: {key}")
        assert_color("light", key, value, COLOR_SYMBOLS[key], source)
    for key, value in registry["themes"]["dark"]["color"].items():
        symbol = DARK_SYMBOLS.get(key)
        if symbol is None:
            fail(f"No Compose mapping defined for dark color role: {key}")
        assert_color("dark", key, value, symbol, source)

    for key, value in registry["shape"]["radiusDp"].items():
        symbol = SHAPE_SYMBOLS[key]
        if not re.search(rf"val\s+{symbol}\s*=\s*{value}\.dp", source):
            fail(f"Shape token drift: {key} expected {value}.dp in {symbol}")

    for key, value in registry["spacing"]["valuesDp"].items():
        if key == "none":
            continue
        symbol = SPACING_SYMBOLS[key]
        if not re.search(rf"val\s+{symbol}\s*=\s*{value}\.dp", source):
            fail(f"Spacing token drift: {key} expected {value}.dp in {symbol}")

    for key, value in registry["motion"]["durationMs"].items():
        symbol = MOTION_SYMBOLS[key]
        if not re.search(rf"const\s+val\s+{symbol}\s*=\s*{value}\b", source):
            fail(f"Motion token drift: {key} expected {value}ms in {symbol}")

    elevation_symbols = {"none": "None", "low": "Low", "raised": "Raised", "overlay": "Overlay"}
    for key, value in registry["elevation"]["levelDp"].items():
        symbol = elevation_symbols[key]
        if not re.search(rf"val\s+{symbol}\s*=\s*{value}\.dp", source):
            fail(f"Elevation token drift: {key} expected {value}.dp")

    for role, (size, line_height) in TYPOGRAPHY_SYMBOLS.items():
        pattern = rf"{role}\s*=\s*TextStyle\(fontSize\s*=\s*{size}\.sp,\s*lineHeight\s*=\s*{line_height}\.sp"
        if not re.search(pattern, source):
            fail(f"Typography token drift: {role} expected {size}/{line_height}sp")

    checked = 0
    for pair in registry["contrastPairs"]:
        measured = contrast(pair["foreground"], pair["background"])
        if abs(measured - pair["ratio"]) > 0.025:
            fail(f"Incorrect recorded contrast for {pair['name']}: "
                 f"registry {pair['ratio']}, measured {measured:.2f}")
        if measured < pair["target"]:
            fail(f"Contrast target failed for {pair['name']}: {measured:.2f} < {pair['target']}")
        checked += 1

    print(
        f"PASS: {len(registry['themes']['light']['color'])} light and "
        f"{len(registry['themes']['dark']['color'])} dark color roles, "
        f"{len(SHAPE_SYMBOLS)} radii, {len(SPACING_SYMBOLS)} spacing values, "
        f"{len(MOTION_SYMBOLS)} motion values, {len(TYPOGRAPHY_SYMBOLS)} typography roles, "
        f"and {checked} contrast pairs validated."
    )


if __name__ == "__main__":
    main()
