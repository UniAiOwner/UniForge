"""
Unified Domain Models for the Sovereign Councils Pillar (`councils`).
Consolidates Coding Specialists, Structural AST/Taint Adapters,
5 Living Councils, MCTS Trajectory Planning, and Sandbox PoC Verification.
"""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class TriadLanguage(str, Enum):
    PYTHON = "python"
    KOTLIN = "kotlin"
    SECURITY = "security"
    RUST = "rust"
    UNKNOWN = "unknown"


class FindingSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    WARNING = "WARNING"
    INFO = "INFO"


class AdapterState(str, Enum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
    DEGRADED = "DEGRADED"


class ToolProbeResult(BaseModel):
    tool_name: str = Field(description="External analyzer name (e.g. ast-grep, semgrep, gitleaks, joern)")
    state: AdapterState = Field(description="Honest runtime availability state")
    executable_path: Optional[str] = Field(default=None, description="Resolved binary path if available")
    reason: str = Field(default="", description="Explanation when unavailable or degraded")


class CodeFinding(BaseModel):
    rule_id: str = Field(description="Unique rule or invariant code (e.g. LAW-000, ACC-001, ASYNC-001)")
    severity: FindingSeverity = Field(description="Severity of finding")
    file_path: str = Field(description="Target file relative path")
    line_number: int = Field(default=1, description="Line number where issue was detected")
    message: str = Field(description="Human readable explanation")
    snippet: Optional[str] = Field(default=None, description="Problematic code snippet")
    source_engine: str = Field(default="builtin", description="Engine that emitted this finding")


class CodeAuditReport(BaseModel):
    language: TriadLanguage = Field(description="Target language analyzed")
    target_path: str = Field(description="Analyzed path")
    passed: bool = Field(description="Whether the code meets all strict invariants")
    findings: List[CodeFinding] = Field(default_factory=list, description="List of detected findings")
    summary: str = Field(description="Executive summary of audit")
    tool_probes: List[ToolProbeResult] = Field(default_factory=list, description="External adapter probes")

    @property
    def critical_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == FindingSeverity.CRITICAL)

    @property
    def warning_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == FindingSeverity.WARNING)


class SecretFinding(BaseModel):
    secret_type: str = Field(description="Identified secret pattern or high-entropy token")
    file_path: str = Field(description="File containing the secret")
    line_number: int = Field(description="Line number")
    masked_preview: str = Field(description="Redacted preview of the string")
    shannon_entropy: float = Field(description="Calculated Shannon entropy score")


class SecretScanResult(BaseModel):
    scanned_files_count: int = Field(default=0)
    safe: bool = Field(description="True if zero secrets or leaks detected")
    secrets_found: List[SecretFinding] = Field(default_factory=list)


class Z3SecurityBoundResult(BaseModel):
    invariant_name: str = Field(description="Name of the security invariant")
    satisfiable: bool = Field(description="Whether SMT solver found satisfying solution")
    invariant_proved: bool = Field(description="Whether the safety invariant holds unconditionally")
    counterexample: Optional[str] = Field(default=None, description="Counterexample if invariant fails")
    solve_duration_ms: float = Field(default=0.0)


class TaintTrace(BaseModel):
    rule_id: str = Field(description="Taint rule identifier")
    source_file: str = Field(description="Tainted input origin file")
    source_line: int = Field(default=1)
    sink_file: str = Field(description="Dangerous sink file")
    sink_line: int = Field(default=1)
    message: str = Field(description="Dataflow path summary")
    engine: str = Field(default="semgrep", description="semgrep | joern | builtin")


class PocVerificationResult(BaseModel):
    finding_rule_id: str = Field(description="Rule ID of finding being verified")
    reproducible: bool = Field(description="True only if PoC executed and proved the issue in sandbox")
    sandbox_used: bool = Field(default=False, description="Whether UniExec Bubblewrap sandbox ran the PoC")
    exit_code: int = Field(default=1)
    evidence: str = Field(default="", description="Captured PoC stdout/stderr or fail-closed reason")
    duration_ms: float = Field(default=0.0)


class TriadExecutionResult(BaseModel):
    command: str = Field(description="Command executed")
    exit_code: int = Field(description="Process return code")
    stdout: str = Field(default="", description="Captured stdout")
    stderr: str = Field(default="", description="Captured stderr")
    sandbox_used: bool = Field(default=False, description="Whether executed inside Bubblewrap jail")
    duration_ms: float = Field(default=0.0, description="Runtime in milliseconds")
    truncated: bool = Field(default=False, description="Whether output was truncated for token efficiency")


class TriadVerificationCertificate(BaseModel):
    target_path: str = Field(description="Path or task target verified")
    overall_passed: bool = Field(description="Overall verification verdict")
    syntax_valid: bool = Field(default=True, description="AST and delimiter syntax validation")
    security_valid: bool = Field(default=True, description="Zero secret leaks and passed security bounds")
    invariants_valid: bool = Field(default=True, description="Constitutional Law-000 zero-shortcut & zero-suppress")
    artifact_soundness_score: float = Field(default=1.0, description="Score based on arXiv:2611.21407")
    details: Dict[str, Any] = Field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return self.overall_passed


class CouncilRole(str, Enum):
    ARCHITECTURE_AND_DOMAIN = "ARCHITECTURE_AND_DOMAIN"
    SURFACES_AND_INTERACTION = "SURFACES_AND_INTERACTION"
    DATA_AND_HARDWARE = "DATA_AND_HARDWARE"
    SECURITY_AND_APPSEC = "SECURITY_AND_APPSEC"
    DEVILS_ADVOCATE_AND_RISK = "DEVILS_ADVOCATE_AND_RISK"


class MCTSAction(BaseModel):
    action_id: str = Field(description="Unique action identifier")
    description: str = Field(description="Action description or strategy")
    code_patch: Optional[str] = Field(default=None, description="Proposed code snippet or patch")
    expected_outcome: str = Field(description="Anticipated technical outcome")


class TrajectoryStep(BaseModel):
    step_index: int = Field(description="Step index in trajectory")
    action: MCTSAction = Field(description="Action executed at this step")
    score: float = Field(default=0.0, description="Step quality score (0.0 to 1.0)")
    sandbox_verified: bool = Field(default=False, description="Whether executed inside UniExec sandbox")
    execution_time_ms: float = Field(default=0.0)


class TrajectoryPlan(BaseModel):
    plan_id: str = Field(description="Unique plan identifier")
    goal: str = Field(description="Goal or problem being solved")
    steps: List[TrajectoryStep] = Field(default_factory=list)
    overall_value: float = Field(default=0.0, description="Cumulative trajectory evaluation score")
    is_sound: bool = Field(default=False, description="Whether trajectory satisfies all invariants")


class CouncilVote(BaseModel):
    council_role: CouncilRole = Field(description="Council casting the vote")
    consensus_score: float = Field(description="Consensus score (0.0 to 1.0)")
    is_ratified: bool = Field(description="Whether council ratifies the proposal")
    critiques: List[str] = Field(default_factory=list, description="Constructive critiques or concerns")
    actionable_directives: List[str] = Field(default_factory=list, description="Mandatory directives")
    hard_constraints_enforced: List[str] = Field(default_factory=list, description="Constitutional constraints enforced")
    latency_ms: float = Field(default=0.0)


class PlenaryDecision(BaseModel):
    proposal_topic: str = Field(description="Topic or proposal deliberated")
    overall_consensus_score: float = Field(description="Average consensus across all 5 councils")
    is_ratified: bool = Field(description="Whether proposal passed plenary consensus (>= 4/5 votes)")
    council_votes: Dict[str, CouncilVote] = Field(default_factory=dict)
    final_directives: List[str] = Field(default_factory=list)
    artifact_soundness_score: float = Field(default=1.0, description="Soundness score from UniVerify")
    z3_formally_verified: bool = Field(default=True, description="Whether Z3 proved mathematical invariants")
    deliberation_duration_ms: float = Field(default=0.0)


class UnifiedAuditReport(BaseModel):
    target_path: str = Field(description="Target path audited")
    certificate: TriadVerificationCertificate
    taint_traces: List[TaintTrace] = Field(default_factory=list)
    poc_verifications: List[PocVerificationResult] = Field(default_factory=list)
    tool_probes: List[ToolProbeResult] = Field(default_factory=list)
    plenary_decision: Optional[PlenaryDecision] = Field(default=None)


class HarshLensRole(str, Enum):
    SECURITY_AND_DATA = "SECURITY_AND_DATA"
    UX_AND_PSYCHOLOGY = "UX_AND_PSYCHOLOGY"
    DOMAIN_OPERATOR = "DOMAIN_OPERATOR"


class HarshLensScore(BaseModel):
    lens: HarshLensRole = Field(description="Harsh audit lens role")
    score_10: float = Field(..., ge=0.0, le=10.0, description="Strict 0-10 score for this lens")
    passed: bool = Field(description="Whether this lens passed threshold")
    deductions: List[str] = Field(default_factory=list, description="Specific score deductions")
    required_fixes: List[str] = Field(default_factory=list, description="Concrete fixes required")


class PlanGateResult(BaseModel):
    topic: str = Field(description="Proposal or plan topic")
    threshold_10: float = Field(default=9.5, description="Minimum 0-10 score required to pass")
    final_score_10: float = Field(..., ge=0.0, le=10.0, description="Final aggregated 0-10 score")
    passed: bool = Field(description="Whether final_score_10 >= threshold_10 and all lenses passed")
    rounds_used: int = Field(default=1, ge=1, description="Number of audit/fix rounds executed")
    lens_scores: List[HarshLensScore] = Field(default_factory=list, description="Scores from the 3 harsh lenses")
    blockers: List[str] = Field(default_factory=list, description="Blocking issues if not passed")
    required_fixes: List[str] = Field(default_factory=list, description="Deduplicated required fixes")
