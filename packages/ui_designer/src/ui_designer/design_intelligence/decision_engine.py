"""Context-Aware Multi-Direction Design Decision Engine (`UDS-OVERNIGHT-2026-01`)."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from pydantic import BaseModel, Field

from ui_designer.design_intelligence.color_intelligence import palette_map_by_id
from ui_designer.design_intelligence.knowledge_corpus import (
    get_layout_patterns,
    get_motion_patterns,
    get_typography_scales,
    get_visual_languages,
)
from ui_designer.design_intelligence.models import (
    DesignDirectionProfile,
    DesignEvidence,
    DesignRecommendation,
    DesignSystemProfile,
)
from ui_designer.design_intelligence.style_gate import ProjectStyleContract
from ui_designer.intelligence.design_learning import (
    DesignLearningEngine,
    guard_autonomous_tuning,
)
from ui_designer.intelligence.pattern_sanitizer import (
    LayoutAestheticScore,
    compute_6d_aesthetic_score,
)

_DENSITY_CHUNKS: Dict[str, int] = {
    "spacious": 4,
    "balanced": 5,
    "compact": 6,
    "high_density": 7,
}


def score_vector_to_tuple(
    score: LayoutAestheticScore,
) -> Tuple[float, float, float, float, float, float]:
    """Extract the 6-D aesthetic vector S in [0, 1]^6 as a numeric tuple."""
    return (
        score.s_fitts,
        score.s_hier,
        score.s_grid,
        score.s_a11y,
        score.s_load,
        score.s_motion,
    )


def cosine_similarity_6d(a: Sequence[float], b: Sequence[float]) -> float:
    """Compute cosine similarity between two 6-D aesthetic vectors in [0.0, 1.0]."""
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a <= 1e-12 or norm_b <= 1e-12:
        return 0.0
    sim = dot / (norm_a * norm_b)
    return max(0.0, min(1.0, sim))


def profile_to_6d_score(sys_prof: DesignSystemProfile) -> LayoutAestheticScore:
    """Compute deterministic 6-D aesthetic score vector for a DesignSystemProfile."""
    touch_dp = 52.0 if sys_prof.profile == DesignDirectionProfile.ACCESSIBILITY_FIRST else 48.0
    chunks = _DENSITY_CHUNKS.get(sys_prof.layout.density, 5)
    grid_ratio = 1.0 if sys_prof.layout.base_unit_dp in {4, 8} else 0.85
    damping = 0.85 if sys_prof.motion.duration_ms <= 250 else 0.75
    return compute_6d_aesthetic_score(
        touch_target_dp=touch_dp,
        h1_sp=float(sys_prof.typography.headline_sp),
        body_sp=float(sys_prof.typography.body_sp),
        grid_aligned_ratio=grid_ratio,
        contrast_ratio_val=float(sys_prof.light_palette.text_contrast_ratio),
        visible_chunks=chunks,
        spring_damping=damping,
    )


class MMRCandidate(BaseModel):
    """Candidate pattern/direction for Maximal Marginal Relevance reranking."""

    candidate_id: str
    posterior_mean: float = Field(ge=0.0, le=1.0)
    score_vector: LayoutAestheticScore
    mmr_score: float = 0.0
    metadata: Dict[str, Any] = Field(default_factory=dict)


def mmr_rerank_candidates(
    candidates: Sequence[MMRCandidate],
    *,
    lambda_param: float = 0.7,
    top_k: Optional[int] = None,
) -> List[MMRCandidate]:
    """Rerank candidates using MMR: lambda * posterior_mean - (1 - lambda) * max_cosine_sim."""
    if not 0.0 <= lambda_param <= 1.0:
        raise ValueError(f"lambda_param must be in [0.0, 1.0], got {lambda_param}")
    if not candidates:
        return []

    limit = len(candidates) if top_k is None else max(1, min(top_k, len(candidates)))
    remaining = list(candidates)
    selected: List[MMRCandidate] = []

    while remaining and len(selected) < limit:
        best_idx = 0
        best_mmr = -math.inf
        best_id = ""
        for idx, cand in enumerate(remaining):
            vec_c = score_vector_to_tuple(cand.score_vector)
            if not selected:
                max_sim = 0.0
            else:
                max_sim = max(
                    cosine_similarity_6d(vec_c, score_vector_to_tuple(sel.score_vector))
                    for sel in selected
                )
            mmr = lambda_param * cand.posterior_mean - (1.0 - lambda_param) * max_sim
            if mmr > best_mmr + 1e-12 or (abs(mmr - best_mmr) <= 1e-12 and cand.candidate_id < best_id):
                best_mmr = mmr
                best_idx = idx
                best_id = cand.candidate_id

        chosen = remaining.pop(best_idx)
        selected.append(chosen.model_copy(update={"mmr_score": round(best_mmr, 6)}))

    return selected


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
        lay_map = {pat.layout_id: pat for pat in get_layout_patterns()}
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

    def recommend_directions_post_qa(
        self,
        *,
        domain: str,
        purpose: str = "",
        density_preference: str = "balanced",
        accessibility_priority: bool = False,
        top_k: int = 5,
        learning_engine: Optional[DesignLearningEngine] = None,
        target: str = "android",
        viewport_class: str = "mobile_compact",
        mmr_lambda: float = 0.7,
        style_lock: Optional[ProjectStyleContract] = None,
        autonomous_hints: Optional[Mapping[str, Any]] = None,
    ) -> List[DesignRecommendation]:
        """Rerank design directions post-QA using Beta-Bernoulli posteriors and 6-D MMR diversity."""
        safe_hints: Dict[str, Any] = {}
        if autonomous_hints:
            safe_hints = guard_autonomous_tuning(autonomous_hints)

        effective_density = str(safe_hints.get("density_hint", density_preference))
        all_recs = self.recommend_directions(
            domain=domain,
            purpose=purpose,
            density_preference=effective_density,
            accessibility_priority=accessibility_priority,
            top_k=len(get_visual_languages()),
        )

        rec_by_id: Dict[str, DesignRecommendation] = {r.profile.value: r for r in all_recs}
        mmr_inputs: List[MMRCandidate] = []
        for rec in all_recs:
            pid = rec.profile.value
            vec = profile_to_6d_score(rec.system_profile)
            post_mean = rec.fit_score
            if learning_engine is not None:
                posterior = learning_engine.get_posterior(pid, target, viewport_class)
                if posterior.score_vector is not None:
                    vec = posterior.score_vector
                if posterior.updates > 0:
                    post_mean = posterior.posterior_mean
            mmr_inputs.append(
                MMRCandidate(
                    candidate_id=pid,
                    posterior_mean=max(0.0, min(1.0, post_mean)),
                    score_vector=vec,
                )
            )

        reranked = mmr_rerank_candidates(mmr_inputs, lambda_param=mmr_lambda, top_k=top_k)
        results: List[DesignRecommendation] = []
        for new_rank, cand in enumerate(reranked, start=1):
            base_rec = rec_by_id[cand.candidate_id]
            meta = dict(base_rec.metadata)
            meta["mmr_score"] = cand.mmr_score
            meta["posterior_mean"] = round(cand.posterior_mean, 4)
            meta["target"] = target
            meta["viewport_class"] = viewport_class
            if safe_hints:
                meta["autonomous_hints"] = safe_hints
            if style_lock is not None:
                # Read-only reference: locked style_pack_id/brand_seed/a11y_floor/numeric_precision are never mutated
                meta["locked_style_pack_id"] = style_lock.style_pack_id.value
            results.append(
                base_rec.model_copy(
                    update={
                        "rank": new_rank,
                        "metadata": meta,
                    }
                )
            )
        return results


_COMPONENT_TO_CATEGORY: Dict[str, str] = {
    "color": "01_color_and_contrast",
    "typography": "02_typography_and_numerals",
    "card": "03_shapes_radii_and_surfaces",
    "bento": "05_layout_bento_and_spacing",
    "chart": "09_data_viz_and_financial_ledgers",
    "ai": "11_ai_intent_and_adaptive_ui",
    "orb": "11_ai_intent_and_adaptive_ui",
}


def query_design_knowledge(
    territory: str = "T1_WARM_EDITORIAL",
    component_type: str = "bento",
    max_items: int = 5,
) -> Dict[str, Any]:
    """Query `categories/INDEX.json` + `instavault_248_knowledge.json` for grounded design rules."""
    base_dir = Path(__file__).resolve().parent
    index_path = base_dir / "categories" / "INDEX.json"
    if not index_path.is_file():
        return {"territory": territory, "category_id": None, "items": []}

    index_data = json.loads(index_path.read_text(encoding="utf-8"))
    target_cat = _COMPONENT_TO_CATEGORY.get(
        component_type.strip().lower(),
        "12_ui_design_territories_and_systems",
    )
    cats = {c["category_id"]: c for c in index_data.get("categories", [])}
    cat_meta = cats.get(target_cat) or cats.get("12_ui_design_territories_and_systems")
    items: List[Dict[str, Any]] = []
    if cat_meta:
        items_dir = base_dir / "categories" / cat_meta["items_dir"]
        if items_dir.is_dir():
            for item_dir in sorted(items_dir.iterdir())[:max_items]:
                kjson = item_dir / "knowledge.json"
                if kjson.is_file():
                    items.append(json.loads(kjson.read_text(encoding="utf-8")))
    return {
        "territory": territory,
        "category_id": cat_meta["category_id"] if cat_meta else target_cat,
        "title": cat_meta["title"] if cat_meta else "",
        "items": items,
    }
