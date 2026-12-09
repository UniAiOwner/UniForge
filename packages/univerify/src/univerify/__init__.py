"""
UniVerify - Sovereign Invariant & Formal Verification Engine
=============================================================
Pillar 4 of UniCortex Brain 2.0 Mesh.
Provides Level 1 Invariant Rules, Level 2 Z3 SMT Formal Proofs,
Level 3 Deterministic Physical Artifact Scoring (arXiv:2611.21407),
and Level 4 Empirical Test Harness Execution.
"""

from univerify.models import (
    InvariantViolation,
    InvariantCheckResult,
    Z3ProofResult,
    ArtifactScoreResult,
    TestRunResult,
    GateResult,
)
from univerify.invariants import InvariantGuard, strip_code_comments
from univerify.z3_prover import FormalZ3Prover
from univerify.artifact_scorer import DeterministicArtifactScorer
from univerify.test_runner import TestRunner
from univerify.gatekeeper import Gatekeeper
from univerify.formal import (
    ProofObligation,
    SolverConfiguration,
    Z3SolverAdapter,
    RankingTerminationProver,
)

__all__ = [
    "InvariantViolation",
    "InvariantCheckResult",
    "Z3ProofResult",
    "ArtifactScoreResult",
    "TestRunResult",
    "GateResult",
    "InvariantGuard",
    "strip_code_comments",
    "FormalZ3Prover",
    "DeterministicArtifactScorer",
    "TestRunner",
    "Gatekeeper",
    "ProofObligation",
    "SolverConfiguration",
    "Z3SolverAdapter",
    "RankingTerminationProver",
]

__version__ = "2026.1.0"
