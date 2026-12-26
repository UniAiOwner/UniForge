"""UniReview data models, dimension weights, and scoring constants."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

DIMENSION_WEIGHTS: Dict[str, float] = {
    "correctness_logic": 0.15,
    "architecture_design": 0.15,
    "security": 0.15,
    "reliability_error_handling": 0.10,
    "maintainability_readability": 0.10,
    "performance_efficiency": 0.10,
    "testability_coverage": 0.10,
    "type_safety_standards": 0.05,
    "dependency_resource_mgmt": 0.05,
    "documentation_contracts": 0.05,
}

SUPPORTED_EXTENSIONS = {".py", ".kt", ".java", ".ts", ".tsx", ".js", ".rs", ".rt", ".antt"}
IGNORE_DIRS = {
    ".git",
    ".gradle",
    "build",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".venv",
    "venv",
    ".unigov",
    "dist",
}


class UniReviewFinding(BaseModel):
    rule_id: str
    dimension: str
    severity: str  # CRITICAL | HIGH | MEDIUM | LOW
    file_path: str
    line: Optional[int] = None
    message: str
    remediation_hint: str = ""
    source: str = "unireview"  # univerify | unireview-ast | unireview-heuristic


class UniReviewFileReport(BaseModel):
    file_path: str
    language: str
    overall_score: float
    dimension_scores: Dict[str, float]
    findings: List[UniReviewFinding] = Field(default_factory=list)
    caps_triggered: List[str] = Field(default_factory=list)
    evidence_coverage: float = 1.0
    review_confidence: float = 1.0
    limitations: List[str] = Field(default_factory=list)
    improvement_plan: List[str] = Field(default_factory=list)
    stop_recommended: bool = False


class PackageUQI(BaseModel):
    package_name: str
    files_count: int
    uqi_score: float
    min_file_score: float
    max_file_score: float
    critical_findings: int = 0


class UniReviewRepoReport(BaseModel):
    repo_root: str
    repository_uqi: float
    files_reviewed: int
    has_tests: bool
    package_uqi: List[PackageUQI] = Field(default_factory=list)
    file_reports: List[UniReviewFileReport] = Field(default_factory=list)
    boundary_axioms: List[Dict[str, Any]] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    stop_recommended: bool = False


def clamp_score(score: float, low: float = 1.0, high: float = 10.0) -> float:
    """Clamp a quality score to [low, high] rounded to 2 decimal places."""
    return round(max(low, min(high, score)), 2)


__all__ = [
    "DIMENSION_WEIGHTS",
    "IGNORE_DIRS",
    "PackageUQI",
    "SUPPORTED_EXTENSIONS",
    "UniReviewFileReport",
    "UniReviewFinding",
    "UniReviewRepoReport",
    "clamp_score",
]
