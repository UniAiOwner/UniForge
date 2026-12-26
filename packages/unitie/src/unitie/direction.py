"""Evidence-based Engineering Direction Optimizer (`UF-TIE-07`)."""

from __future__ import annotations

from typing import Dict, List, Tuple

from unitie.contracts import CurrentSystemModel, EngineeringRecommendation, Forecast, ScenarioResult


def recommend_direction(
    *,
    project_scope: str,
    current_model: CurrentSystemModel,
    forecasts: List[Forecast],
    scenarios: Dict[str, ScenarioResult],
) -> EngineeringRecommendation:
    """Rank candidate engineering directions; always requires human/UniGov approval."""
    ranked: List[Tuple[float, str, float]] = []
    for name, res in scenarios.items():
        maintainability = round(max(0.0, 1.0 - res.risk_score), 4)
        ranked.append((maintainability, name, res.risk_score))

    if not ranked:
        ranked.append((0.8, "incremental_monitoring_only", 0.2))

    ranked.sort(key=lambda item: (-item[0], item[1]))
    best_score, best_name, best_risk = ranked[0]

    drift_count = len(current_model.drift_findings)
    fc_ids = [fc.forecast_id for fc in forecasts]
    evidence = list(current_model.evidence_ids) + fc_ids
    if not evidence:
        evidence = [f"model:{current_model.model_id}"]

    return EngineeringRecommendation(
        recommendation_id=f"rec-{project_scope}-{best_name}",
        project_scope=project_scope,
        title=f"Adopt `{best_name}` (maintainability={best_score:.2f}, drift_findings={drift_count})",
        alternatives_considered=[name for _, name, _ in ranked],
        objective_scores={
            "maintainability": best_score,
            "safety": round(1.0 - best_risk, 4),
        },
        trade_offs=[
            f"drift_items_detected={drift_count}",
            f"selected_scenario_risk={best_risk:.4f}",
        ],
        requires_human_approval=True,
        evidence_ids=evidence,
    )
