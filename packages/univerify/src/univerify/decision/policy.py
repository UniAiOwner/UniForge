"""
Verification Policy & Decision Models (`UVM-R5`).
"""

from __future__ import annotations

from typing import List, Literal
from pydantic import BaseModel, Field

DecisionStatus = Literal["PASS", "FAIL", "INCOMPLETE", "INVALID"]


class VerificationPolicy(BaseModel):
    policy_id: str = "default-fail-closed"
    policy_version: str = "2026.1"
    require_static_analysis: bool = True
    require_formal_proofs: bool = True
    require_artifact_score: bool = True
    require_tests: bool = False
    require_parser: bool = False
    require_signature: bool = False
    min_artifact_score: float = 0.75
    max_solver_timeout_ms: int = 2000
    max_test_timeout_sec: int = 60
    allowed_signers: List[str] = Field(default_factory=lambda: ["univerify-authority"])
