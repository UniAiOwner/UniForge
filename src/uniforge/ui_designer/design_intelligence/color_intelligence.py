"""OKLCH-Inspired Perceptual Color Intelligence & WCAG 2.2 Palette Engine."""

from __future__ import annotations

import math
from typing import Dict, List, Literal, Tuple

from uniforge.ui_designer.design_intelligence.models import ColorPalette
from uniforge.ui_designer.design_system.color_engine import contrast_ratio, ensure_contrast


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, v))


def oklch_to_hex(lightness: float, chroma: float, hue_deg: float) -> str:
    """Deterministic OKLCH -> sRGB hex conversion with gamut clamping."""
    h_rad = math.radians(hue_deg % 360.0)
    a = chroma * math.cos(h_rad)
    b = chroma * math.sin(h_rad)

    l_ = lightness + 0.3963377774 * a + 0.2158037573 * b
    m_ = lightness - 0.1055613458 * a - 0.0638541728 * b
    s_ = lightness - 0.0894841775 * a - 1.2914855480 * b

    l_c = l_ ** 3
    m_c = m_ ** 3
    s_c = s_ ** 3

    r_lin = +4.0767416621 * l_c - 3.3077115913 * m_c + 0.2309699292 * s_c
    g_lin = -1.2684380046 * l_c + 2.6097574011 * m_c - 0.3413193965 * s_c
    b_lin = -0.0041960863 * l_c - 0.7034186147 * m_c + 1.7076147010 * s_c

    def _encode(c_lin: float) -> int:
        c = _clamp01(c_lin)
        srgb = 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055
        return int(round(_clamp01(srgb) * 255.0))

    return f"#{_encode(r_lin):02X}{_encode(g_lin):02X}{_encode(b_lin):02X}"


_PALETTE_SPECS: List[Tuple[str, str, Literal["monochromatic", "analogous", "complementary", "split_complementary", "triadic", "neutral"], float, float]] = [
    ("warm_neutrals", "Warm Neutrals", "neutral", 75.0, 0.03),
    ("cool_neutrals", "Cool Neutrals", "neutral", 245.0, 0.03),
    ("earth_tones", "Earth Tones", "analogous", 55.0, 0.09),
    ("botanical_greens", "Botanical Greens", "analogous", 155.0, 0.12),
    ("ocean_blues", "Ocean Blues", "monochromatic", 235.0, 0.13),
    ("indigo_violet", "Indigo & Violet", "analogous", 275.0, 0.14),
    ("warm_terracotta", "Warm Terracotta", "complementary", 35.0, 0.13),
    ("coral_rose", "Coral & Rose", "split_complementary", 18.0, 0.14),
    ("amber_gold", "Amber Gold", "analogous", 82.0, 0.13),
    ("pastel_soft", "Soft Pastel", "analogous", 200.0, 0.08),
    ("muted_pro", "Muted Professional", "monochromatic", 215.0, 0.07),
    ("high_contrast_mono", "High Contrast Mono", "monochromatic", 240.0, 0.01),
    ("teal_clinical", "Clinical Teal", "complementary", 180.0, 0.12),
    ("emerald_fintech", "Emerald Fintech", "split_complementary", 148.0, 0.13),
    ("crimson_brutalist", "Brutalist Crimson", "triadic", 28.0, 0.16),
    ("obsidian_cyan", "Obsidian Cyan", "complementary", 198.0, 0.12),
]


def build_palette_family(
    palette_id: str,
    family_name: str,
    harmony: Literal["monochromatic", "analogous", "complementary", "split_complementary", "triadic", "neutral"],
    hue_deg: float,
    chroma: float,
    *,
    mode: Literal["light", "dark", "high_contrast"] = "light",
) -> ColorPalette:
    """Generate a deterministic, WCAG-checked palette from OKLCH parameters."""
    sec_shift = {"monochromatic": 0.0, "neutral": 5.0, "analogous": 28.0, "complementary": 180.0, "split_complementary": 150.0, "triadic": 120.0}[harmony]
    ter_shift = {"monochromatic": 0.0, "neutral": 10.0, "analogous": -28.0, "complementary": 150.0, "split_complementary": 210.0, "triadic": 240.0}[harmony]

    if mode == "light":
        bg = oklch_to_hex(0.985, min(0.012, chroma * 0.2), hue_deg)
        surface = "#FFFFFF"
        surf_cont = oklch_to_hex(0.955, min(0.02, chroma * 0.3), hue_deg)
        elevated = "#FFFFFF"
        outline = oklch_to_hex(0.76, min(0.03, chroma * 0.4), hue_deg)
        primary = ensure_contrast(oklch_to_hex(0.46, chroma, hue_deg), surface, min_ratio=4.5)
        secondary = ensure_contrast(oklch_to_hex(0.50, chroma * 0.85, hue_deg + sec_shift), surface, min_ratio=3.5)
        tertiary = ensure_contrast(oklch_to_hex(0.52, chroma * 0.8, hue_deg + ter_shift), surface, min_ratio=3.5)
        text_primary = ensure_contrast(oklch_to_hex(0.20, min(0.02, chroma * 0.25), hue_deg), surface, min_ratio=7.0)
        text_secondary = ensure_contrast(oklch_to_hex(0.42, min(0.02, chroma * 0.25), hue_deg), surface, min_ratio=4.5)
        muted = ensure_contrast(oklch_to_hex(0.52, min(0.015, chroma * 0.2), hue_deg), surface, min_ratio=3.2)
    elif mode == "dark":
        bg = oklch_to_hex(0.14, min(0.02, chroma * 0.25), hue_deg + 8.0)
        surface = oklch_to_hex(0.18, min(0.022, chroma * 0.3), hue_deg + 8.0)
        surf_cont = oklch_to_hex(0.23, min(0.025, chroma * 0.35), hue_deg + 8.0)
        elevated = oklch_to_hex(0.27, min(0.03, chroma * 0.4), hue_deg + 8.0)
        outline = oklch_to_hex(0.46, min(0.03, chroma * 0.35), hue_deg)
        primary = ensure_contrast(oklch_to_hex(0.76, chroma * 0.9, hue_deg), surface, min_ratio=4.5)
        secondary = ensure_contrast(oklch_to_hex(0.74, chroma * 0.8, hue_deg + sec_shift), surface, min_ratio=3.5)
        tertiary = ensure_contrast(oklch_to_hex(0.74, chroma * 0.75, hue_deg + ter_shift), surface, min_ratio=3.5)
        text_primary = ensure_contrast(oklch_to_hex(0.95, 0.01, hue_deg), surface, min_ratio=7.0)
        text_secondary = ensure_contrast(oklch_to_hex(0.80, 0.015, hue_deg), surface, min_ratio=4.5)
        muted = ensure_contrast(oklch_to_hex(0.68, 0.015, hue_deg), surface, min_ratio=3.2)
    else:  # high_contrast
        bg = "#000000"
        surface = "#0A0A0A"
        surf_cont = "#141414"
        elevated = "#1F1F1F"
        outline = "#FFFFFF"
        primary = ensure_contrast("#38BDF8", surface, min_ratio=7.0)
        secondary = ensure_contrast("#FACC15", surface, min_ratio=7.0)
        tertiary = ensure_contrast("#4ADE80", surface, min_ratio=7.0)
        text_primary = "#FFFFFF"
        text_secondary = "#E5E7EB"
        muted = "#D1D5DB"

    p_ratio = round(contrast_ratio(primary, surface), 2)
    t_ratio = round(contrast_ratio(text_primary, surface), 2)
    return ColorPalette(
        palette_id=f"{palette_id}_{mode}",
        family=family_name,
        harmony=harmony,
        mode=mode,
        primary=primary,
        secondary=secondary,
        tertiary=tertiary,
        background=bg,
        surface=surface,
        surface_container=surf_cont,
        elevated_surface=elevated,
        outline=outline,
        text_primary=text_primary,
        text_secondary=text_secondary,
        muted_text=muted,
        success=ensure_contrast("#15803D" if mode == "light" else "#4ADE80", surface, min_ratio=4.5),
        warning=ensure_contrast("#B45309" if mode == "light" else "#FBBF24", surface, min_ratio=4.5),
        error=ensure_contrast("#B91C1C" if mode == "light" else "#F87171", surface, min_ratio=4.5),
        info=ensure_contrast("#1D4ED8" if mode == "light" else "#60A5FA", surface, min_ratio=4.5),
        primary_contrast_ratio=p_ratio,
        text_contrast_ratio=t_ratio,
        wcag_aa_compliant=(p_ratio >= 4.5 and t_ratio >= 4.5),
    )


def generate_all_palettes() -> List[ColorPalette]:
    """Generate light + dark palettes for all 16 families plus high-contrast mode."""
    palettes: List[ColorPalette] = []
    for pid, name, harmony, hue, chroma in _PALETTE_SPECS:
        palettes.append(build_palette_family(pid, name, harmony, hue, chroma, mode="light"))
        palettes.append(build_palette_family(pid, name, harmony, hue, chroma, mode="dark"))
    palettes.append(build_palette_family("a11y_max", "High Contrast WCAG AAA", "neutral", 210.0, 0.05, mode="high_contrast"))
    return palettes


def palette_map_by_id() -> Dict[str, ColorPalette]:
    return {p.palette_id: p for p in generate_all_palettes()}
