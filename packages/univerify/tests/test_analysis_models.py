"""Unit tests for `univerify.analysis.models` contracts."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from univerify.analysis.models import (
    DEFAULT_POLICY_VERSION,
    SCANNER_VERSION,
    ParserDiagnostic,
    ParserRequest,
    ParserResult,
    StaticAnalysisReport,
    StaticFinding,
)


def test_analysis_models_defaults_and_confidence_bounds() -> None:
    req = ParserRequest(
        request_id="req-1",
        language="python",
        source_path="src/app.py",
        source_digest="abc123",
        requested_capability="AST",
    )
    assert req.policy == "strict"
    assert req.timeout_sec == 15.0

    diag = ParserDiagnostic(id="D1", message="syntax issue")
    res = ParserResult(request_id="req-1", language="python", parser_id="py-ast", status="SUCCESS", diagnostics=[diag])
    finding = StaticFinding(
        rule_id="LAW-000",
        rule_name="Zero Shortcuts",
        severity="CRITICAL",
        file_path="src/app.py",
        confidence=0.95,
    )
    report = StaticAnalysisReport(
        passed=False,
        status="FAIL",
        language="python",
        parser_used="py-ast",
        parser_result=res,
        findings=[finding],
    )
    assert report.scanner_version == SCANNER_VERSION
    assert report.policy_version == DEFAULT_POLICY_VERSION
    assert len(report.findings) == 1

    with pytest.raises(ValidationError):
        StaticFinding(
            rule_id="R1",
            rule_name="Bad",
            severity="HIGH",
            file_path="a.py",
            confidence=1.5,
        )
