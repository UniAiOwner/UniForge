"""E03 (Part 2): Typography & Motion Intelligence Engine (`WS-05`)."""

from __future__ import annotations

from typing import Dict

from ui_designer.core.intelligence_models import MotionSpec, TypographySpec, TypographyStyleSpec

_ARCHETYPE_FONTS: Dict[str, str] = {
    "TACTILE_SHOP_POS": "Inter",
    "PHARMACY_PRECISION": "IBM Plex Sans",
    "FINTECH_LEDGER": "Inter",
    "LINEAR_MINIMAL_WORKSPACE": "Plus Jakarta Sans",
    "HIGH_CONTRAST_CLI": "JetBrains Mono",
}


class TypographyEngine:
    """Produces deterministic typography and motion specs aligned with UDC context."""

    def build_typography(
        self,
        archetype: str,
        *,
        tabular_numerals_required: bool = False,
    ) -> TypographySpec:
        font = _ARCHETYPE_FONTS.get(archetype, "Inter")
        tnum_default = tabular_numerals_required or archetype in {"TACTILE_SHOP_POS", "PHARMACY_PRECISION", "FINTECH_LEDGER"}
        styles = [
            TypographyStyleSpec(role="display", font_family=font, weight=700, size_sp=32.0, line_height_sp=40.0),
            TypographyStyleSpec(role="headline", font_family=font, weight=600, size_sp=24.0, line_height_sp=32.0),
            TypographyStyleSpec(role="title", font_family=font, weight=600, size_sp=18.0, line_height_sp=24.0),
            TypographyStyleSpec(role="body", font_family=font, weight=400, size_sp=14.0, line_height_sp=20.0),
            TypographyStyleSpec(role="label", font_family=font, weight=500, size_sp=12.0, line_height_sp=16.0),
            TypographyStyleSpec(
                role="numeric_currency",
                font_family=font,
                weight=600,
                size_sp=18.0,
                line_height_sp=24.0,
                tabular_numerals=tnum_default,
            ),
        ]
        return TypographySpec(
            font_family_primary=font,
            tabular_numerals_required=tnum_default,
            styles=styles,
        )

    def build_motion(self, archetype: str) -> MotionSpec:
        if archetype == "HIGH_CONTRAST_CLI":
            return MotionSpec(physics="minimal_instant", stiffness=800.0, damping_ratio=1.0)
        if archetype == "TACTILE_SHOP_POS":
            return MotionSpec(physics="M3 Expressive Snappy Spring", stiffness=500.0, damping_ratio=0.82)
        return MotionSpec(physics="M3 Expressive Harmonic Spring", stiffness=420.0, damping_ratio=0.88)
