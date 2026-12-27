"""Zero-Leakage Pattern Sanitizer & 6-D Mathematical Aesthetic Scorer (Phase U3)."""

from __future__ import annotations

import math
import re
from typing import Dict, List, Sequence

from pydantic import BaseModel, Field

_RE_IMEI_15 = re.compile(r"\b\d{15}\b")
_RE_PHONE_IN = re.compile(r"(?:\+91[\s-]?)?\b[6-9]\d{9}\b")
_RE_CURRENCY_LIT = re.compile(r"₹\s*\d[\d,]*(?:\.\d{1,2})?")


class LayoutAestheticScore(BaseModel):
    """6-dimensional deterministic layout & aesthetic quality vector in [0, 1]^6."""

    s_fitts: float = Field(ge=0.0, le=1.0)
    s_hier: float = Field(ge=0.0, le=1.0)
    s_grid: float = Field(ge=0.0, le=1.0)
    s_a11y: float = Field(ge=0.0, le=1.0)
    s_load: float = Field(ge=0.0, le=1.0)
    s_motion: float = Field(ge=0.0, le=1.0)
    composite_score: float = Field(ge=0.0, le=1.0)


class SanitizedPatternPack(BaseModel):
    pattern_id: str
    title: str
    sanitized_template: str
    slots: Dict[str, str] = Field(default_factory=dict)
    sanitization_verified: bool
    trust_tier: str
    leak_findings: List[str] = Field(default_factory=list)
    score_vector: LayoutAestheticScore


def compute_6d_aesthetic_score(
    *,
    touch_target_dp: float = 48.0,
    thumb_distance_dp: float = 120.0,
    h1_sp: float = 24.0,
    body_sp: float = 14.0,
    grid_aligned_ratio: float = 1.0,
    contrast_ratio_val: float = 7.0,
    visible_chunks: int = 5,
    spring_damping: float = 0.85,
) -> LayoutAestheticScore:
    """Compute reproducible 6-D aesthetic score vector S in [0, 1]^6."""
    fitts_idx = math.log2((thumb_distance_dp / max(1.0, touch_target_dp)) + 1.0)
    s_fitts = round(max(0.0, min(1.0, 1.0 - (fitts_idx / 4.0))), 4)
    scale_ratio = h1_sp / max(1.0, body_sp)
    s_hier = round(max(0.0, min(1.0, scale_ratio / 1.6)), 4)
    s_grid = round(max(0.0, min(1.0, grid_aligned_ratio)), 4)
    s_a11y = round(max(0.0, min(1.0, contrast_ratio_val / 7.0)), 4)
    # Miller's Law: optimal <= 6 simultaneous chunks
    s_load = round(max(0.0, min(1.0, 1.0 if visible_chunks <= 6 else max(0.2, 1.0 - 0.1 * (visible_chunks - 6)))), 4)
    s_motion = round(max(0.0, min(1.0, 1.0 - abs(0.85 - spring_damping))), 4)
    composite = round((s_fitts + s_hier + s_grid + s_a11y + s_load + s_motion) / 6.0, 4)
    return LayoutAestheticScore(
        s_fitts=s_fitts,
        s_hier=s_hier,
        s_grid=s_grid,
        s_a11y=s_a11y,
        s_load=s_load,
        s_motion=s_motion,
        composite_score=composite,
    )


class PatternSanitizer:
    """Strips shop/phone/IMEI/currency literals into typed slots and fails closed on leakage."""

    @staticmethod
    def sanitize_and_score(
        pattern_id: str,
        title: str,
        raw_template: str,
        *,
        extra_forbidden_literals: Sequence[str] = (),
        score_vector: LayoutAestheticScore | None = None,
    ) -> SanitizedPatternPack:
        text = raw_template
        slots: Dict[str, str] = {}

        if _RE_IMEI_15.search(text):
            text = _RE_IMEI_15.sub("{slot:serial_code_15}", text)
            slots["serial_code_15"] = "str(len=15)"
        if _RE_PHONE_IN.search(text):
            text = _RE_PHONE_IN.sub("{slot:customer_phone}", text)
            slots["customer_phone"] = "str(masked)"
        if _RE_CURRENCY_LIT.search(text):
            text = _RE_CURRENCY_LIT.sub("{slot:amount_paise}", text)
            slots["amount_paise"] = "currency_paise_i64"

        for idx, lit in enumerate(extra_forbidden_literals):
            if lit and lit in text:
                slot_name = f"entity_label_{idx}"
                text = text.replace(lit, f"{{slot:{slot_name}}}")
                slots[slot_name] = "FlexText"

        # Fail-closed post-sanitization residual check
        leaks: List[str] = []
        if _RE_IMEI_15.search(text):
            leaks.append("RESIDUAL_15_DIGIT_IMEI")
        if _RE_PHONE_IN.search(text):
            leaks.append("RESIDUAL_PHONE_NUMBER")
        if _RE_CURRENCY_LIT.search(text):
            leaks.append("RESIDUAL_CURRENCY_LITERAL")
        for lit in extra_forbidden_literals:
            if lit and lit in text:
                leaks.append(f"RESIDUAL_LITERAL:{lit[:16]}")

        clean = len(leaks) == 0
        sv = score_vector or compute_6d_aesthetic_score()
        return SanitizedPatternPack(
            pattern_id=pattern_id,
            title=title,
            sanitized_template=text,
            slots=slots,
            sanitization_verified=clean,
            trust_tier="T2_STAGED" if clean else "T1_QUARANTINED",
            leak_findings=leaks,
            score_vector=sv,
        )
