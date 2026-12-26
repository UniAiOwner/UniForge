"""
UniVerify Data Models
=====================
Strict Pydantic models for all 4 verification levels.
"""

from typing import Dict, Any, List, Literal, Optional
from pydantic import BaseModel, Field, model_validator

ProofStatus = Literal["PROVEN", "REFUTED", "INCOMPLETE", "INVALID"]
SolverOutcome = Literal["SAT", "UNSAT", "UNKNOWN", "NOT_RUN"]


class InvariantViolation(BaseModel):
    rule_id: str
    rule_name: str = ""
    severity: str  # CRITICAL, HIGH, WARNING
    line_number: Optional[int] = None
    snippet: str = ""
    explanation: str = ""

    @model_validator(mode="before")
    @classmethod
    def _normalize_rule_fields(cls, data: Any) -> Any:
        if isinstance(data, dict):
            rid = data.get("rule_id")
            rname = data.get("rule_name")
            if rid and not rname:
                data["rule_name"] = rid
            elif rname and not rid:
                data["rule_id"] = rname
        return data


class InvariantCheckResult(BaseModel):
    passed: bool
    violations: List[InvariantViolation] = Field(default_factory=list)


class Z3ProofResult(BaseModel):
    invariant_name: str
    is_satisfied: bool
    proof_status: ProofStatus  # PROVEN, REFUTED, INCOMPLETE, INVALID
    solver_outcome: SolverOutcome = "NOT_RUN"  # SAT, UNSAT, UNKNOWN, NOT_RUN
    counter_example: Optional[Dict[str, Any]] = None
    mathematical_rationale: str = ""
    smt2_assertions: Optional[str] = None
    clean_room: bool = False
    obligation_id: Optional[str] = None
    obligation_digest: Optional[str] = None
    assumptions: List[str] = Field(default_factory=list)
    solver_version: Optional[str] = None
    timeout_ms: Optional[int] = None


class ArtifactScoreResult(BaseModel):
    total_score: float = 0.0  # 0.0 to 1.0
    is_sound: bool = False   # True if score >= 0.75 and zero critical flaws
    syntax_score: float = 0.0
    invariant_score: float = 0.0
    evidence_score: float = 0.0
    literature_score: float = 0.0
    failure_reasons: List[str] = Field(default_factory=list)


class TestRunResult(BaseModel):
    __test__ = False
    command: str = ""
    exit_code: int = 0
    passed: bool = True
    status: Literal["PASS", "FAIL", "INCOMPLETE", "INVALID"] = "PASS"
    total_tests: int = 0
    passed_tests: int = 0
    failed_tests: int = 0
    error_tests: int = 0
    skipped_tests: int = 0
    duration_sec: float = 0.0
    output_summary: str = ""
    failures: List[str] = Field(default_factory=list)
    execution_backend: str = "uniexec-bubblewrap"
    sandbox_profile: Optional[str] = None
    pre_workspace_digest: Optional[str] = None
    post_workspace_digest: Optional[str] = None


class GateResult(BaseModel):
    is_passed: bool
    level1_invariants: Optional[InvariantCheckResult] = None
    level2_z3_proofs: List[Z3ProofResult] = Field(default_factory=list)
    level3_artifact_score: Optional[ArtifactScoreResult] = None
    level4_test_run: Optional[TestRunResult] = None
    overall_verdict: str  # RATIFIED, REJECTED, CONDITIONAL
    decision_status: Optional[Literal["PASS", "FAIL", "INCOMPLETE", "INVALID"]] = None
    verification_id: Optional[str] = None
    manifest_digest: Optional[str] = None
    latency_ms: float = 0.0
    blockers: List[str] = Field(default_factory=list)

    def to_readable_summary(self) -> str:
        status_sym = "✔ RATIFIED (100% SOUND)" if self.is_passed else "❌ REJECTED (FAIL-CLOSED GATE)"
        lines = [
            f"=== UNIVERIFY GATE RESULT: {status_sym} (Latency: {self.latency_ms:.2f}ms) ===",
            f"Overall Verdict: {self.overall_verdict}"
        ]

        if not self.is_passed and self.blockers:
            lines.append("\n🚫 [GATE BLOCKERS]")
            for b in self.blockers:
                lines.append(f"  • {b}")

        if self.level1_invariants is None:
            lines.append("\nLevel 1: Invariant Guard: NOT_RUN")
        else:
            lines.append(f"\nLevel 1: Invariant Guard: {'PASSED' if self.level1_invariants.passed else 'FAILED'}")
            for v in self.level1_invariants.violations:
                loc = f":{v.line_number}" if v.line_number else ""
                lines.append(f"  • [{v.severity}] {v.rule_id}{loc}: {v.explanation}")

        if self.level2_z3_proofs:
            lines.append("\nLevel 2: Formal Z3 SMT Proofs:")
            for p in self.level2_z3_proofs:
                p_sym = p.proof_status
                lines.append(f"  • [{p_sym}] {p.invariant_name}: {p.mathematical_rationale}")
                if p.counter_example:
                    lines.append(f"    Counter-Example: {p.counter_example}")

        if self.level3_artifact_score is None:
            lines.append("\nLevel 3: Artifact Score: NOT_RUN")
        else:
            lines.append(f"\nLevel 3: Artifact Score: {self.level3_artifact_score.total_score:.2f} (Sound: {self.level3_artifact_score.is_sound})")
            if self.level3_artifact_score.failure_reasons:
                for fr in self.level3_artifact_score.failure_reasons:
                    lines.append(f"  • {fr}")

        if self.level4_test_run:
            t_status = "PASSED" if self.level4_test_run.passed else "FAILED"
            lines.append(f"\nLevel 4: Test Harness: {t_status} (Command: {self.level4_test_run.command})")
            lines.append(f"  • Total: {self.level4_test_run.total_tests}, Passed: {self.level4_test_run.passed_tests}, Failed: {self.level4_test_run.failed_tests} in {self.level4_test_run.duration_sec:.2f}s")
            for f in self.level4_test_run.failures[:5]:
                lines.append(f"    - {f}")

        return "\n".join(lines)
