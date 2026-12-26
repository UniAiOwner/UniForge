"""
Normalized Models for UniVerify 2.0 Layered Static Analysis Engine (`UVM-R3`).
"""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field

SCANNER_VERSION = "2.0.0"
DEFAULT_POLICY_VERSION = "2026.1"

ParserCapability = Literal["LEXICAL", "SYNTAX", "AST", "PSI", "SEMANTIC"]
ParserStatus = Literal[
    "SUCCESS",
    "SYNTAX_ERROR",
    "UNAVAILABLE",
    "UNSUPPORTED",
    "TIMEOUT",
    "CRASHED",
    "INVALID_RESULT",
]


class ParserDiagnostic(BaseModel):
    id: str
    severity: Literal["CRITICAL", "HIGH", "WARNING", "INFO"] = "CRITICAL"
    category: str = "SYNTAX_ERROR"
    start_line: int = 1
    start_col: int = 1
    end_line: int = 1
    end_col: int = 1
    message: str
    file_path: str = ""
    parser_id: str = ""
    source_digest: str = ""


class ParserRequest(BaseModel):
    request_id: str
    language: str
    source_path: str
    source_digest: str
    requested_capability: ParserCapability
    policy: Literal["strict", "advisory"] = "strict"
    timeout_sec: float = 15.0


class ParserResult(BaseModel):
    request_id: str
    language: str
    parser_id: str
    parser_version: str = ""
    runtime_id: str = ""
    runtime_version: str = ""
    capability: ParserCapability = "LEXICAL"
    status: ParserStatus
    source_digest: str = ""
    diagnostics: List[ParserDiagnostic] = Field(default_factory=list)
    structural_summary: Dict[str, Any] = Field(default_factory=dict)
    errors: List[str] = Field(default_factory=list)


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
    capability: Optional[ParserCapability] = None
    parser_result: Optional[ParserResult] = None
    findings: List[StaticFinding] = Field(default_factory=list)
    unsupported_reasons: List[str] = Field(default_factory=list)
    scanner_version: str = SCANNER_VERSION
    policy_version: str = DEFAULT_POLICY_VERSION
