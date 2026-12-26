"""
PRC-03 Kotlin Compiler (`kotlinc`) Parser Integration Tests.
"""

from __future__ import annotations

import pytest

from univerify.analysis.orchestrator import LayeredStaticAnalyzer
from univerify.analysis.parsers import check_kotlin_parser_availability


def test_prc03_kotlinc_available_and_valid_kotlin_passes() -> None:
    avail, parser_name = check_kotlin_parser_availability()
    if not avail:
        pytest.skip("kotlinc not installed on this host")
    assert parser_name.startswith("kotlinc:")
    report = LayeredStaticAnalyzer().analyze(
        "fun add(a: Int, b: Int): Int = a + b\n",
        filename="Calc.kt",
        require_parser=True,
    )
    assert report.parser_available is True
    assert report.parser_used.startswith("kotlin-psi:")
    assert report.capability == "PSI"
    assert report.status == "PASS"
    assert report.passed is True


def test_prc03_kotlinc_detects_syntax_error() -> None:
    avail, _ = check_kotlin_parser_availability()
    if not avail:
        pytest.skip("kotlinc not installed on this host")
    report = LayeredStaticAnalyzer().analyze(
        "fun broken(a: Int { return a }\n",
        filename="Broken.kt",
        require_parser=True,
    )
    assert report.parser_available is True
    assert report.capability == "PSI"
    assert report.status == "FAIL"
    assert report.passed is False
    assert any(
        f.rule_id in ("SYNTAX-ERROR-KOTLIN-PSI", "SYNTAX-ERROR-KOTLIN") and f.severity == "CRITICAL"
        for f in report.findings
    )


def test_prc03_missing_kotlinc_fails_closed_incomplete(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UNIVERIFY_KOTLINC_BIN", "")
    avail, parser_name = check_kotlin_parser_availability()
    assert avail is False
    assert parser_name == "kotlin-lexical-fallback"

    report = LayeredStaticAnalyzer().analyze(
        "fun add(a: Int, b: Int): Int = a + b\n",
        filename="Calc.kt",
        require_parser=True,
    )
    assert report.parser_available is False
    assert report.status == "INCOMPLETE"
    assert report.passed is False
