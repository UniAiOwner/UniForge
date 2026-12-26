"""Non-mutating Scenario Simulator (`UF-TIE-06`)."""

from __future__ import annotations

from typing import Dict, List, Optional, Set

from unitie.contracts import (
    CurrentSystemModel,
    SandboxExecPort,
    ScenarioResult,
    ScenarioSpec,
    TemporalEdge,
)


def simulate_scenario(
    spec: ScenarioSpec,
    *,
    current_model: CurrentSystemModel,
    edges: List[TemporalEdge],
    sandbox: Optional[SandboxExecPort] = None,
    readonly_command: Optional[List[str]] = None,
    cwd: Optional[str] = None,
) -> ScenarioResult:
    """Propagate dependency impact without mutating production state (`mutated_production_state=False`)."""
    known_paths = {a.artifact_id: a.path for a in current_model.artifacts}
    adj: Dict[str, Set[str]] = {}
    for edge in edges:
        adj.setdefault(edge.source_id, set()).add(edge.target_id)
        adj.setdefault(edge.target_id, set()).add(edge.source_id)

    impacted: Set[str] = set()
    frontier = list(spec.target_artifacts)
    while frontier:
        cur = frontier.pop()
        if cur in impacted:
            continue
        impacted.add(cur)
        for nxt in adj.get(cur, ()):
            if nxt not in impacted:
                frontier.append(nxt)

    effects = [
        f"impacted_artifact:{known_paths.get(aid, aid)}"
        for aid in sorted(impacted)
    ]

    if sandbox is not None and readonly_command and cwd:
        rc, out = sandbox.run_readonly_check(readonly_command, cwd=cwd)
        effects.append(f"sandbox_check:rc={rc}:{(out or '')[:80].strip()}")
        if rc != 0:
            risk_penalty = 0.25
        else:
            risk_penalty = 0.0
    else:
        risk_penalty = 0.0

    total = max(len(current_model.artifacts), 1)
    blast_ratio = len(impacted) / total
    risk_score = round(min(1.0, max(0.05, blast_ratio + risk_penalty)), 4)

    return ScenarioResult(
        scenario_id=spec.scenario_id,
        predicted_effects=effects,
        risk_score=risk_score,
        mutated_production_state=False,
        evidence_ids=list(current_model.evidence_ids),
    )
