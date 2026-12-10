"""Context-Aware Multi-Direction Design Decision Engine (`UDS-OVERNIGHT-2026-01`)."""

from __future__ import annotations

from typing import Dict, List, Tuple

from uniforge.ui_designer.design_intelligence.color_intelligence import palette_map_by_id
from uniforge.ui_designer.design_intelligence.knowledge_corpus import (
    get_layout_patterns,
    get_motion_patterns,
    get_typography_scales,
    get_visual_languages,
)
from uniforge.ui_designer.design_intelligence.models import (
    DesignDirectionProfile,
    DesignEvidence,
    DesignRecommendation,
    DesignSystemProfile,
)

_PROFILE_BINDINGS: Dict[DesignDirectionProfile, Tuple[str, str, str, str]] = {
    # profile -> (palette_base, typography_id, layout_id, motion_id)
    DesignDirectionProfile.PREMIUM_MINIMAL: ("warm_neutrals", "type_minimal_swiss", "lay_spacious_card", "mot_crisp_functional"),
    DesignDirectionProfile.EXPRESSIVE_MODERN: ("indigo_violet", "type_expressive_editorial", "lay_bento_grid", "mot_spring_expressive"),
    DesignDirectionProfile.ENTERPRISE_PRO: ("teal_clinical", "type_clinical_tabular", "lay_enterprise_master_detail", "mot_crisp_functional"),
    DesignDirectionProfile.SOFT_DEPTH: ("ocean_blues", "type_a11y_large", "lay_pos_split", "mot_crisp_functional"),
    DesignDirectionProfile.GLASS_MODERN: ("obsidian_cyan", "type_minimal_swiss", "lay_bento_grid", "mot_spring_expressive"),
    DesignDirectionProfile.EDITORIAL: ("earth_tones", "type_expressive_editorial", "lay_editorial_split", "mot_crisp_functional"),
    DesignDirectionProfile.DATA_DENSE: ("muted_pro", "type_clinical_tabular", "lay_dense_console", "mot_instant_console"),
    DesignDirectionProfile.ORGANIC_MODERN: ("botanical_greens", "type_a11y_large", "lay_spacious_card", "mot_spring_expressive"),
    DesignDirectionProfile.COMMERCE_PREMIUM: ("warm_terracotta", "type_expressive_editorial", "lay_pos_split", "mot_spring_expressive"),
    DesignDirectionProfile.ACCESSIBILITY_FIRST: ("high_contrast_mono", "type_a11y_large", "lay_spacious_card", "mot_instant_console"),
    DesignDirectionProfile.NEO_BRUTALIST: ("crimson_brutalist", "type_minimal_swiss", "lay_bento_grid", "mot_instant_console"),
    DesignDirectionProfile.DARK_PROFESSIONAL: ("emerald_fintech", "type_clinical_tabular", "lay_dense_console", "mot_crisp_functional"),
}


class DesignDecisionEngine:
    """Recommends multiple genuinely distinct, provenance-backed design directions for any brief."""

    def build_profile(self, profile: DesignDirectionProfile) -> DesignSystemProfile:
        palettes = palette_map_by_id()
        vl_map = {v.profile: v for v in get_visual_languages()}
        type_map = {t.scale_id: t for t in get_typography_scales()}
        lay_map = {l.layout_id: l for l in get_layout_patterns()}
        mot_map = {m.motion_id: m for m in get_motion_patterns()}

        pal_base, type_id, lay_id, mot_id = _PROFILE_BINDINGS[profile]
        return DesignSystemProfile(
            profile=profile,
            visual_language=vl_map[profile],
            light_palette=palettes[f"{pal_base}_light"],
            dark_palette=palettes[f"{pal_base}_dark"],
            typography=type_map[type_id],
            layout=lay_map[lay_id],
            motion=mot_map[mot_id],
        )

    def recommend_directions(
        self,
        *,
        domain: str,
        purpose: str = "",
        density_preference: str = "balanced",
        accessibility_priority: bool = False,
        top_k: int = 5,
    ) -> List[DesignRecommendation]:
        """Rank and return `top_k` genuinely distinct design directions with reasoning."""
        d_low = f"{domain} {purpose}".lower()
        scored: List[Tuple[float, DesignDirectionProfile, List[str], List[str]]] = []

        for vl in get_visual_languages():
            score = 0.55
            reasons: List[str] = []
            trade_offs: List[str] = list(vl.accessibility_risks)

            matches = [dom for dom in vl.suitable_domains if dom in d_low]
            if matches:
                score += min(0.35, 0.20 + 0.08 * (len(matches) - 1))
                reasons.append(
                    f"Visual language '{vl.name}' aligns with {', '.join(matches)} in '{domain}'."
                )

            if accessibility_priority and vl.profile == DesignDirectionProfile.ACCESSIBILITY_FIRST:
                score += 0.20
                reasons.append("Accessibility-first priority favors AAA contrast and >=52dp hit targets.")

            if density_preference == "high_density" and vl.profile in {
                DesignDirectionProfile.DATA_DENSE,
                DesignDirectionProfile.ENTERPRISE_PRO,
                DesignDirectionProfile.DARK_PROFESSIONAL,
            }:
                score += 0.15
                reasons.append("Supports high-density tabular/console scanning.")
            elif density_preference == "spacious" and vl.profile in {
                DesignDirectionProfile.PREMIUM_MINIMAL,
                DesignDirectionProfile.EDITORIAL,
                DesignDirectionProfile.ORGANIC_MODERN,
            }:
                score += 0.15
                reasons.append("Supports spacious breathing rhythm and low cognitive load.")

            if not reasons:
                reasons.append(f"Provides a distinct '{vl.category}' composition alternative ({vl.layout_geometry}).")

            scored.append((round(min(0.99, score), 3), vl.profile, reasons, trade_offs))

        scored.sort(key=lambda item: (-item[0], item[1].value))
        selected = scored[: max(1, min(top_k, len(scored)))]

        recommendations: List[DesignRecommendation] = []
        for idx, (fit, prof, reasons, trade_offs) in enumerate(selected, start=1):
            sys_prof = self.build_profile(prof)
            recommendations.append(
                DesignRecommendation(
                    rank=idx,
                    profile=prof,
                    fit_score=fit,
                    system_profile=sys_prof,
                    reasoning=reasons,
                    trade_offs=trade_offs or ["No major accessibility trade-offs when tokens are preserved."],
                    evidence=DesignEvidence(
                        source_ids=sys_prof.visual_language.source_ids,
                        rule_ids=["DQR-CONTRAST-AA", "DQR-TOUCH-48DP", "DQR-GRID-4PT"],
                        rationale=f"Derived from {', '.join(sys_prof.visual_language.source_ids)} principles.",
                    ),
                    metadata={
                        "domain": domain,
                        "density": sys_prof.layout.density,
                        "composition": sys_prof.layout.composition_type,
                    },
                )
            )
        return recommendations
