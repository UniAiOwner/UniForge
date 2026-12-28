"""Deterministic WCAG 2.2 color luminance, contrast ratio, and auto-heal engine."""

from __future__ import annotations

import math
import re
from typing import Any, Dict, Sequence, Tuple, Union

ColorInput = Union[str, Sequence[float], Any]

_HEX6_RE = re.compile(r"[0-9a-fA-F]{6}")


def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    if not isinstance(hex_color, str):
        raise ValueError(f"Invalid hex color type: {type(hex_color).__name__}")
    cleaned = hex_color.strip().lstrip("#")
    if len(cleaned) == 3:
        cleaned = "".join(ch * 2 for ch in cleaned)
    if len(cleaned) != 6 or not _HEX6_RE.fullmatch(cleaned):
        raise ValueError(f"Invalid hex color: {hex_color}")
    return int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16)


def _rgb_to_hex(r: int, g: int, b: int) -> str:
    return f"#{max(0, min(255, r)):02X}{max(0, min(255, g)):02X}{max(0, min(255, b)):02X}"


def relative_luminance(hex_color: str) -> float:
    """Compute WCAG 2.2 relative luminance in [0.0, 1.0]."""
    r, g, b = _hex_to_rgb(hex_color)
    channels = []
    for c in (r / 255.0, g / 255.0, b / 255.0):
        channels.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def contrast_ratio(fg_hex: str, bg_hex: str) -> float:
    """Compute WCAG 2.2 contrast ratio between foreground and background hex colors."""
    l1 = relative_luminance(fg_hex)
    l2 = relative_luminance(bg_hex)
    lighter, darker = max(l1, l2), min(l1, l2)
    return round((lighter + 0.05) / (darker + 0.05), 2)


def ensure_contrast(fg_hex: str, bg_hex: str, min_ratio: float = 4.5) -> str:
    """Adjust foreground brightness deterministically until contrast_ratio >= min_ratio."""
    if isinstance(min_ratio, bool) or not isinstance(min_ratio, (int, float)) or not math.isfinite(float(min_ratio)):
        raise ValueError("min_ratio must be a finite number")
    if float(min_ratio) < 1.0 or float(min_ratio) > 21.0:
        raise ValueError("min_ratio must be between 1.0 and 21.0")
    if contrast_ratio(fg_hex, bg_hex) >= min_ratio:
        return fg_hex.upper()
    bg_lum = relative_luminance(bg_hex)
    r, g, b = _hex_to_rgb(fg_hex)
    # Darken on light backgrounds, lighten on dark backgrounds
    step_toward = (0, 0, 0) if bg_lum > 0.4 else (255, 255, 255)
    for step in range(1, 26):
        t = step / 25.0
        nr = int(round(r + (step_toward[0] - r) * t))
        ng = int(round(g + (step_toward[1] - g) * t))
        nb = int(round(b + (step_toward[2] - b) * t))
        candidate = _rgb_to_hex(nr, ng, nb)
        if contrast_ratio(candidate, bg_hex) >= min_ratio:
            return candidate
    return "#0F172A" if bg_lum > 0.4 else "#F8FAFC"


# --- SAPC-APCA (0.0.98G-4g) Perceptual Contrast & CIE L* Tonal Palette ---

_APCA_SA_98G_NORM_BG = 0.56
_APCA_SA_98G_NORM_TXT = 0.57
_APCA_SA_98G_REV_TXT = 0.62
_APCA_SA_98G_REV_BG = 0.65
_APCA_BLK_THRS = 0.022
_APCA_BLK_CLMP = 1.414
_APCA_SCALE_BOW = 1.14
_APCA_SCALE_WOB = 1.14
_APCA_LO_BOW_OFFSET = 0.027
_APCA_LO_WOB_OFFSET = 0.027
_APCA_LO_CLIP = 0.1
_APCA_DELTA_Y_MIN = 0.0005

_M3_TONE_STOPS = (0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 99, 100)


def _to_srgb_tuple(color: ColorInput) -> Tuple[float, float, float]:
    """Normalize `#RRGGBB` hex strings or 3-channel `(R, G, B)` sequences/arrays to `[0, 255]`."""
    if isinstance(color, str):
        r, g, b = _hex_to_rgb(color)
        return float(r), float(g), float(b)
    if len(color) < 3:
        raise ValueError(f"Expected 3-channel sRGB color, got length {len(color)}")
    return (
        max(0.0, min(255.0, float(color[0]))),
        max(0.0, min(255.0, float(color[1]))),
        max(0.0, min(255.0, float(color[2]))),
    )


def _apca_luminance(color: ColorInput) -> float:
    """Compute SAPC-APCA Y luminance using 2.4 sRGB exponent."""
    r, g, b = _to_srgb_tuple(color)
    y = (
        0.2126729 * ((r / 255.0) ** 2.4)
        + 0.7151522 * ((g / 255.0) ** 2.4)
        + 0.0721750 * ((b / 255.0) ** 2.4)
    )
    if y < _APCA_BLK_THRS:
        y += (_APCA_BLK_THRS - y) ** _APCA_BLK_CLMP
    return y


def apca_contrast(fg_color: ColorInput, bg_color: ColorInput) -> float:
    """
    Compute SAPC-APCA (0.0.98G-4g) perceptual lightness contrast (Lc in [-108, +106]).
    Accepts `#RRGGBB` hex strings or 3-channel `(R, G, B)` sequences/arrays in `[0, 255]`.
    Positive Lc = dark text on light background; negative Lc = light text on dark background.
    """
    y_txt = _apca_luminance(fg_color)
    y_bg = _apca_luminance(bg_color)
    if abs(y_bg - y_txt) < _APCA_DELTA_Y_MIN:
        return 0.0

    if y_bg > y_txt:
        sapc = ((y_bg ** _APCA_SA_98G_NORM_BG) - (y_txt ** _APCA_SA_98G_NORM_TXT)) * _APCA_SCALE_BOW
        if sapc < _APCA_LO_CLIP:
            return 0.0
        return round((sapc - _APCA_LO_BOW_OFFSET) * 100.0, 2)

    sapc = ((y_bg ** _APCA_SA_98G_REV_BG) - (y_txt ** _APCA_SA_98G_REV_TXT)) * _APCA_SCALE_WOB
    if sapc > -_APCA_LO_CLIP:
        return 0.0
    return round((sapc + _APCA_LO_WOB_OFFSET) * 100.0, 2)


def meets_apca_body(fg_color: ColorInput, bg_color: ColorInput, min_lc: float = 75.0) -> bool:
    """Returns True when |Lc| >= min_lc (GATE-APCA-BODY standard for body/ledger text)."""
    return abs(apca_contrast(fg_color, bg_color)) >= min_lc


def meets_apca_ui(fg_color: ColorInput, bg_color: ColorInput, min_lc: float = 60.0) -> bool:
    """Returns True when |Lc| >= min_lc (APCA standard for UI labels/CTA fills)."""
    return abs(apca_contrast(fg_color, bg_color)) >= min_lc


def meets_apca_large(fg_color: ColorInput, bg_color: ColorInput, min_lc: float = 45.0) -> bool:
    """Returns True when |Lc| >= min_lc (APCA large/display text readability standard)."""
    return abs(apca_contrast(fg_color, bg_color)) >= min_lc


def meets_wcag_border(fg_hex: str, bg_hex: str, min_ratio: float = 3.0) -> bool:
    """Returns True when WCAG non-text border/focus contrast >= 3.0:1 (GATE-WCAG-BORDER)."""
    return contrast_ratio(fg_hex, bg_hex) >= min_ratio


def hex_to_cie_tone(hex_color: str) -> float:
    """Compute Material 3 CIE L* perceptual tone in [0.0, 100.0] from sRGB hex."""
    y = relative_luminance(hex_color)
    kappa = 24389.0 / 27.0
    epsilon = 216.0 / 24389.0
    ft = y * kappa / 100.0 if y <= epsilon else (1.16 * (y ** (1.0 / 3.0)) - 0.16) * 100.0 / 100.0
    if y <= epsilon:
        l_star = y * kappa
    else:
        l_star = 116.0 * (y ** (1.0 / 3.0)) - 16.0
    _ = ft
    return round(max(0.0, min(100.0, l_star)), 2)


def _tone_to_relative_y(tone: float) -> float:
    t = max(0.0, min(100.0, tone))
    if t <= 8.0:
        return t / (24389.0 / 27.0)
    return ((t + 16.0) / 116.0) ** 3


def cie_tonal_palette(seed_hex: str) -> Dict[int, str]:
    """
    Generate a Material 3 13-stop CIE L* tonal palette (0..100) from a seed hex color,
    preserving hue ratios while binary-searching scale to hit exact CIE L* tone.
    """
    r0, g0, b0 = _hex_to_rgb(seed_hex)
    lin0 = [
        (c / 255.0) / 12.92 if (c / 255.0) <= 0.03928 else (((c / 255.0) + 0.055) / 1.055) ** 2.4
        for c in (r0, g0, b0)
    ]
    y0 = 0.2126 * lin0[0] + 0.7152 * lin0[1] + 0.0722 * lin0[2]
    if y0 <= 1e-6:
        lin0 = [1.0, 1.0, 1.0]

    palette: Dict[int, str] = {}
    for stop in _M3_TONE_STOPS:
        if stop == 0:
            palette[0] = "#000000"
            continue
        if stop == 100:
            palette[100] = "#FFFFFF"
            continue
        target_y = _tone_to_relative_y(float(stop))
        lo, hi = 0.0, 1.0
        best_rgb = (0, 0, 0)
        # Mix toward black (if target_y < y0) or white (if target_y >= y0) to hit exact target_y
        anchor = [0.0, 0.0, 0.0] if target_y < y0 else [1.0, 1.0, 1.0]
        for _ in range(24):
            mid = 0.5 * (lo + hi)
            mix_lin = [lin0[i] + (anchor[i] - lin0[i]) * mid for i in range(3)]
            y_cur = 0.2126 * mix_lin[0] + 0.7152 * mix_lin[1] + 0.0722 * mix_lin[2]
            if (target_y < y0 and y_cur > target_y) or (target_y >= y0 and y_cur < target_y):
                lo = mid
            else:
                hi = mid
            srgb = [
                12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055
                for c in mix_lin
            ]
            best_rgb = (
                int(round(max(0.0, min(1.0, srgb[0])) * 255.0)),
                int(round(max(0.0, min(1.0, srgb[1])) * 255.0)),
                int(round(max(0.0, min(1.0, srgb[2])) * 255.0)),
            )
        palette[stop] = _rgb_to_hex(*best_rgb)
    return palette
