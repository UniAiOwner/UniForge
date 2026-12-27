"""Fork-isolated mutation batch runner over UniExec Bubblewrap."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Sequence

from univerify.execution.uniexec_adapter import UniExecAdapter
from univerify.mutation_models import (
    MutantOutcome,
    MutantSpec,
    MutationSummary,
    wilson_ci_95,
)


def run_mutation_batch(
    workspace_root: Path,
    mutants: Sequence[MutantSpec],
    *,
    per_mutant_timeout_sec: float = 5.0,
    max_mutants_fast: int = 20,
    sample_fast: bool = False,
) -> MutationSummary:
    """Execute mutants inside one Bubblewrap container using fork-isolated `/tmp/mutant_overlay_<id>`."""
    selected = list(mutants[:max_mutants_fast]) if sample_fast else list(mutants)
    sampled = sample_fast and len(mutants) > max_mutants_fast
    if not selected:
        return MutationSummary(
            total_mutants=0,
            killed=0,
            survived=0,
            timeouts=0,
            mutation_score=0.0,
            wilson_ci95_low=0.0,
            wilson_ci95_high=0.0,
            sampled=sampled,
        )

    batch_timeout = max(per_mutant_timeout_sec * len(selected) + 10.0, 30.0)
    payload_json = json.dumps(
        {
            "per_mutant_timeout_sec": per_mutant_timeout_sec,
            "mutants": [m.model_dump() for m in selected],
        }
    )
    inline_code = (
        "import io, json, sys\n"
        f"sys.stdin = io.StringIO({payload_json!r})\n"
        "from univerify.mutation_worker import main\n"
        "raise SystemExit(main())\n"
    )
    res = UniExecAdapter.run_python_inline(
        inline_code,
        cwd=str(Path(workspace_root).resolve()),
        timeout_sec=int(batch_timeout),
    )
    if not res.passed:
        return MutationSummary(
            total_mutants=len(selected),
            killed=0,
            survived=len(selected),
            mutation_score=0.0,
            wilson_ci95_low=0.0,
            wilson_ci95_high=0.0,
            sampled=sampled,
            error=res.output_summary,
        )

    outcomes: list[MutantOutcome] = []
    for line in reversed((res.output_summary or "").splitlines()):
        line_s = line.strip()
        if line_s.startswith("{") and '"outcomes"' in line_s:
            data = json.loads(line_s)
            outcomes = [MutantOutcome(**o) for o in data.get("outcomes", [])]
            break

    killed = sum(1 for o in outcomes if o.killed)
    timeouts = sum(1 for o in outcomes if o.status == "TIMEOUT")
    total = len(outcomes) if outcomes else len(selected)
    survived = max(0, total - killed)
    score = round(killed / total, 6) if total > 0 else 0.0
    ci_low, ci_high = wilson_ci_95(killed, total)
    return MutationSummary(
        total_mutants=total,
        killed=killed,
        survived=survived,
        timeouts=timeouts,
        mutation_score=score,
        wilson_ci95_low=ci_low,
        wilson_ci95_high=ci_high,
        sampled=sampled,
        outcomes=outcomes,
    )


__all__ = ["run_mutation_batch"]
