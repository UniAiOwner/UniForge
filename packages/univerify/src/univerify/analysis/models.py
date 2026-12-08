"""
Normalized Models for UniVerify 2.0 Layered Static Analysis Engine (`UVM-R3`).
"""

from __future__ import annotations

from typing import List, Literal, Optional
from pydantic import BaseModel, Field

SCANNER_VERSION = "2.0.0"
DEFAULT_POLICY_VERSION = "2026.1"


class StaticFinding(BaseModel):
    rule_id: str
    rule_name: str
    severity: Literal["CRITICAL", "HIGH", "WARNING", "INFO"]
    file_path: str
    line_start: int = 1
    line_end: int = 1
    language: str = "unknown"
    evidence: str = ""
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    scanner_version: str = SCANNER_VERSION
    policy_version: str = DEFAULT_POLICY_VERSION
    analysis_layer: Literal["LEXICAL", "PARSER", "SEMANTIC"] = "SEMANTIC"
    status: Literal["FINDING", "UNSUPPORTED", "PARSER_UNAVAILABLE", "SYNTAX_ERROR"] = "FINDING"


class StaticAnalysisReport(BaseModel):
    passed: bool
    status: Literal["PASS", "FAIL", "INCOMPLETE", "INVALID"]
    language: str
    parser_used: str
    parser_available: bool = True
    findings: List[StaticFinding] = Field(default_factory=list)
    unsupported_reasons: List[str] = Field(default_factory=list)
    scanner_version: str = SCANNER_VERSION
    policy_version: str = DEFAULT_POLICY_VERSION
