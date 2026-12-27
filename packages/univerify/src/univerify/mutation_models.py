"""Mutation testing DTOs and Wilson score binomial 95% CI owned by UniVerify."""

from __future__ import annotations

import math
from typing import List, Optional, Tuple

from pydantic import BaseModel, Field


def wilson_ci_95(killed: int, total: int) -> Tuple[float, float]:
    """Return 95% Wilson score binomial confidence interval for mutation score."""
    if total <= 0:
        return (0.0, 0.0)
    z = 1.959963984540054
    p = killed / total
    denom = 1.0 + (z * z) / total
    center = (p + (z * z) / (2.0 * total)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + (z * z) / (4.0 * total)) / total)) / denom
    return (round(max(0.0, center - half), 6), round(min(1.0, center + half), 6))


class MutantSpec(BaseModel):
    mutant_id: str
    import_package: str
    rel_module_path: str
    mutated_source: str
    test_module: str


class MutantOutcome(BaseModel):
    mutant_id: str
    killed: bool
    status: str  # "KILLED" | "SURVIVED" | "TIMEOUT" | "ERROR"
    exit_code: int
    duration_sec: float = 0.0


class MutationSummary(BaseModel):
    total_mutants: int
    killed: int
    survived: int
    timeouts: int = 0
    mutation_score: float = Field(ge=0.0, le=1.0)
    wilson_ci95_low: float = Field(ge=0.0, le=1.0)
    wilson_ci95_high: float = Field(ge=0.0, le=1.0)
    sampled: bool = False
    outcomes: List[MutantOutcome] = Field(default_factory=list)
    error: Optional[str] = None


__all__ = ["MutantOutcome", "MutantSpec", "MutationSummary", "wilson_ci_95"]
