"""
UniVerify 2.0 Deterministic Decision Engine (`decision/`).
"""

from univerify.decision.evaluator import DecisionEvaluator, to_legacy_verdict
from univerify.decision.policy import DecisionStatus, VerificationPolicy

__all__ = [
    "DecisionEvaluator",
    "DecisionStatus",
    "VerificationPolicy",
    "to_legacy_verdict",
]
