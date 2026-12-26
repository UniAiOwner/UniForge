"""P11.3: Visual-to-Design-System & DTCG Token Mapping Engine."""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import numpy as np

from ui_designer.core.intelligence_models import MeasurementMethod
from ui_designer.visual_intelligence.models import (
    DesignTokenMapping,
    VisualElement,
    VisualElementRole,
)
from ui_designer.visual_intelligence.structure import rgb_to_hex


def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    cleaned = hex_color.lstrip("#")
    if len(cleaned) == 3:
        cleaned = "".join(c * 2 for c in cleaned)
    return int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16)


def _rgb_distance(c1: str, c2: str) -> float:
    r1, g1, b1 = _hex_to_rgb(c1)
    r2, g2, b2 = _hex_to_rgb(c2)
    return math.sqrt((r1 - r2) ** 2 + (g1 - g2) ** 2 + (b1 - b2) ** 2)


class VisualDesignMapper:
    """Maps extracted visual palette, spacing rhythm, and scale to TokenEngine tokens."""

    def map_to_tokens(
        self,
        *,
        screen_id: str,
        rgb_array: np.ndarray,
        elements: List[VisualElement],
        expected_token_colors: Dict[str, str],
        expected_spacing_grid_px: int = 8,
    ) -> DesignTokenMapping:
        palette = self._extract_palette(rgb_array, top_k=6)
        matched_tokens: Dict[str, str] = {}
        unmatched: List[str] = []

        for color_hex in palette:
            best_name: Optional[str] = None
            best_dist = 999.0
            for token_name, token_hex in expected_token_colors.items():
                if not token_hex.startswith("#") or len(token_hex) not in {4, 7}:
                    continue
                dist = _rgb_distance(color_hex, token_hex)
                if dist < best_dist:
                    best_dist = dist
                    best_name = token_name
            if best_name is not None and best_dist <= 48.0:
                matched_tokens[color_hex] = best_name
            else:
                unmatched.append(color_hex)

        spacing_px = self._estimate_spacing_grid(elements, fallback=expected_spacing_grid_px)
        radius_px = self._estimate_corner_radius(elements)
        scale_ratio = self._estimate_typography_ratio(elements)

        notes: List[str] = []
        if expected_token_colors:
            align_score = round(len(matched_tokens) / max(1, len(palette)), 3)
        else:
            align_score = 0.5
            notes.append("No expected_token_colors supplied; alignment score is heuristic neutral baseline.")

        if spacing_px is not None and expected_spacing_grid_px > 0 and spacing_px % expected_spacing_grid_px != 0:
            notes.append(
                f"Estimated spacing rhythm {spacing_px}px is off the {expected_spacing_grid_px}px baseline grid."
            )

        return DesignTokenMapping(
            screen_id=screen_id,
            extracted_palette_hex=palette,
            matched_tokens=matched_tokens,
            unmatched_colors=unmatched,
            estimated_base_spacing_px=spacing_px,
            estimated_corner_radius_px=radius_px,
            estimated_heading_to_body_ratio=scale_ratio,
            token_alignment_score=align_score,
            measurement_method=MeasurementMethod.STRUCTURALLY_INFERRED,
            notes=notes,
        )

    def _extract_palette(self, arr: np.ndarray, *, top_k: int = 6) -> List[str]:
        h, w, _ = arr.shape
        sampled = arr[:: max(1, h // 48), :: max(1, w // 48)].reshape(-1, 3)
        quantized = np.clip((sampled // 16) * 16 + 8, 0, 255)
        vals, counts = np.unique(quantized, axis=0, return_counts=True)
        order = np.argsort(-counts)
        out: List[str] = []
        for idx in order[:top_k]:
            c = vals[int(idx)]
            out.append(rgb_to_hex((int(c[0]), int(c[1]), int(c[2]))))
        return out

    def _estimate_spacing_grid(self, elements: List[VisualElement], *, fallback: int) -> Optional[int]:
        if len(elements) < 2:
            return fallback
        gaps: List[int] = []
        sorted_els = sorted(elements, key=lambda e: (e.bounds.y1, e.bounds.x1))
        for prev, curr in zip(sorted_els, sorted_els[1:]):
            v_gap = curr.bounds.y1 - prev.bounds.y2
            if 4 <= v_gap <= 64:
                gaps.append(v_gap)
        if not gaps:
            return fallback
        median_gap = int(np.median(gaps))
        return max(4, round(median_gap / 4) * 4)

    def _estimate_corner_radius(self, elements: List[VisualElement]) -> Optional[int]:
        cards = [e for e in elements if e.role in {VisualElementRole.CARD, VisualElementRole.BUTTON}]
        if not cards:
            return None
        # Heuristic: standard M3 card/button corner radius bucket based on control height
        min_h = min(c.bounds.height for c in cards)
        return 12 if min_h >= 40 else 8

    def _estimate_typography_ratio(self, elements: List[VisualElement]) -> Optional[float]:
        headers = [e.bounds.height for e in elements if e.role == VisualElementRole.TOP_BAR]
        body = [e.bounds.height for e in elements if e.role in {VisualElementRole.TEXT_BLOCK, VisualElementRole.LIST_ITEM}]
        if not headers or not body:
            return None
        return round(max(1.0, float(np.median(headers)) / max(1.0, float(np.median(body)))), 2)
