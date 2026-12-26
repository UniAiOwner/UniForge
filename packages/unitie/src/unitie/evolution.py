"""Evolution trajectory signals & falsifiable causal hypotheses (`UF-TIE-04`)."""

from __future__ import annotations

from datetime import datetime, timezone
import sqlite3
from typing import Dict, List

from unitie.contracts import CausalHypothesis, EvolutionSignal
from unitie.ledger import TemporalEvidenceLedger


def analyze_evolution_signals(
    ledger: TemporalEvidenceLedger,
    *,
    project_scope: str,
) -> List[EvolutionSignal]:
    """Compute commit churn and hotspot signals strictly from historical deltas."""
    with sqlite3.connect(ledger.db_path) as conn:
        conn.row_factory = sqlite3.Row
        commits = conn.execute(
            "SELECT seq, commit_sha, event_time FROM commits WHERE project_scope = ? ORDER BY seq ASC",
            (project_scope,),
        ).fetchall()
        deltas = conn.execute(
            "SELECT seq, path, status FROM commit_deltas WHERE project_scope = ? ORDER BY seq ASC",
            (project_scope,),
        ).fetchall()

    if not commits:
        return []

    win_start = datetime.fromisoformat(str(commits[0]["event_time"]))
    win_end = datetime.fromisoformat(str(commits[-1]["event_time"]))
    counts_by_seq: Dict[int, int] = {}
    path_touches: Dict[str, int] = {}

    for row in deltas:
        seq = int(row["seq"])
        path = str(row["path"])
        counts_by_seq[seq] = counts_by_seq.get(seq, 0) + 1
        path_touches[path] = path_touches.get(path, 0) + 1

    series = [float(counts_by_seq.get(int(c["seq"]), 0)) for c in commits]
    mid = max(len(series) // 2, 1)
    first_avg = sum(series[:mid]) / mid
    second_avg = sum(series[mid:]) / max(len(series) - mid, 1) if len(series) > mid else first_avg

    if second_avg > first_avg * 1.25:
        direction = "degrading"
    elif second_avg < first_avg * 0.8:
        direction = "improving"
    else:
        direction = "stable"

    churn_signal = EvolutionSignal(
        signal_id=f"sig-{project_scope}-churn",
        project_scope=project_scope,
        metric_name="commit_delta_churn",
        direction=direction,
        magnitude=round(second_avg, 4),
        window_start=win_start,
        window_end=win_end,
        method="two_half_mean_delta_comparison",
        evidence_ids=[f"git:{commits[-1]['commit_sha']}"],
    )

    top_path, top_count = max(path_touches.items(), key=lambda kv: kv[1], default=("", 0))
    hotspot_signal = EvolutionSignal(
        signal_id=f"sig-{project_scope}-hotspot",
        project_scope=project_scope,
        metric_name=f"hotspot:{top_path}" if top_path else "hotspot:none",
        direction="volatile" if top_count >= 3 else "stable",
        magnitude=float(top_count),
        window_start=win_start,
        window_end=win_end,
        method="commit_touch_frequency",
        evidence_ids=[f"git:{commits[-1]['commit_sha']}"],
    )
    return [churn_signal, hotspot_signal]


def propose_causal_hypotheses(
    signals: List[EvolutionSignal],
    *,
    project_scope: str,
) -> List[CausalHypothesis]:
    """Generate falsifiable causal hypotheses explicitly distinguishing correlation from cause."""
    hypotheses: List[CausalHypothesis] = []
    now_id = int(datetime.now(timezone.utc).timestamp())
    for idx, sig in enumerate(signals, start=1):
        if sig.metric_name == "commit_delta_churn" and sig.direction == "degrading":
            hypotheses.append(
                CausalHypothesis(
                    hypothesis_id=f"hyp-{project_scope}-{now_id}-{idx}",
                    cause_ref=f"signal:{sig.signal_id}",
                    effect_ref=f"scope:{project_scope}:maintenance_load",
                    confounders=[
                        "bulk_formatting_or_docs_sweep",
                        "planned_feature_milestone_batch",
                    ],
                    falsification_criteria=[
                        "Exclude docs/refactor commits and check if non-doc defect churn still rises",
                    ],
                    confidence=0.6,
                    evidence_ids=sig.evidence_ids or [f"signal:{sig.signal_id}"],
                )
            )
    return hypotheses
