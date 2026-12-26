"""
Layer C & D — Semantic Rules & Normalized Static Analysis Orchestrator (`UVM-R3`).
"""

from __future__ import annotations

import re
from typing import List

from univerify.analysis.lexical import extract_scannable_lines, scan_lexical_secrets
from univerify.analysis.models import StaticAnalysisReport, StaticFinding
from univerify.analysis.parsers import (
    detect_language,
    parse_javascript_syntax,
    parse_kotlin_psi_isolated,
    parse_python_ast,
    parse_typescript_ast_isolated,
)
from univerify.analysis.semantic_rules import (
    CURRENCY_KEYWORDS,
    TAUTOLOGY_PATTERNS,
    TEST_DECL_REGEX,
    VALID_ASSERTION_REGEX,
    _analyze_generic_non_python,
    _analyze_python_semantic,
    _annotation_uses_float,
    _is_currency_name,
)

__all__ = [
    "CURRENCY_KEYWORDS",
    "LayeredStaticAnalyzer",
    "TAUTOLOGY_PATTERNS",
    "TEST_DECL_REGEX",
    "VALID_ASSERTION_REGEX",
    "_analyze_generic_non_python",
    "_analyze_python_semantic",
    "_annotation_uses_float",
    "_is_currency_name",
]


class LayeredStaticAnalyzer:
    """Four-layer static analysis orchestrator (Lexical -> Parser -> Semantic -> Normalized)."""

    @classmethod
    def analyze(
        cls,
        code: str,
        *,
        filename: str = "code.py",
        require_parser: bool = False,
    ) -> StaticAnalysisReport:
        language = detect_language(filename)
        findings: List[StaticFinding] = []
        unsupported_reasons: List[str] = []

        # Layer A: Lexical secrets (applies across all text/code)
        findings.extend(scan_lexical_secrets(code, filename=filename, language=language))

        if language == "python":
            for line_no, raw_line in extract_scannable_lines(code):
                trimmed = raw_line.strip()
                if re.search(r"return\s+(?:true|True)\s*(?://|#)\s*(?:TODO|mock|fake|pass)\b", trimmed, re.IGNORECASE):
                    findings.append(
                        StaticFinding(
                            rule_id="LAW-000-FAKE-PASS",
                            rule_name="LAW-000-SHORTCUT: Fake Pass",
                            severity="CRITICAL",
                            file_path=filename,
                            line_start=line_no,
                            line_end=line_no,
                            language="python",
                            evidence=trimmed[:120],
                            confidence=0.95,
                            analysis_layer="LEXICAL",
                        )
                    )
            tree, syn_findings = parse_python_ast(code, filename)
            findings.extend(syn_findings)
            if tree is None:
                return StaticAnalysisReport(
                    passed=False,
                    status="INVALID",
                    language=language,
                    parser_used="python-ast",
                    parser_available=True,
                    findings=findings,
                )
            findings.extend(_analyze_python_semantic(code, tree, filename))
            has_critical = any(f.severity in ("CRITICAL", "HIGH") for f in findings)
            return StaticAnalysisReport(
                passed=not has_critical,
                status="FAIL" if has_critical else "PASS",
                language=language,
                parser_used="python-ast",
                parser_available=True,
                findings=findings,
            )

        if language == "javascript":
            avail, parser_name, syn_findings = parse_javascript_syntax(code, filename)
            findings.extend(syn_findings)
            findings.extend(_analyze_generic_non_python(code, filename=filename, language=language, layer="PARSER" if avail else "LEXICAL"))
            if not avail:
                unsupported_reasons.append("JavaScript parser (node) unavailable.")
                if require_parser:
                    return StaticAnalysisReport(
                        passed=False,
                        status="INCOMPLETE",
                        language=language,
                        parser_used=parser_name,
                        parser_available=False,
                        findings=findings,
                        unsupported_reasons=unsupported_reasons,
                    )
            has_critical = any(f.severity in ("CRITICAL", "HIGH") for f in findings)
            return StaticAnalysisReport(
                passed=not has_critical,
                status="FAIL" if has_critical else "PASS",
                language=language,
                parser_used=parser_name,
                parser_available=avail,
                findings=findings,
                unsupported_reasons=unsupported_reasons,
            )

        if language == "kotlin":
            psi_res = parse_kotlin_psi_isolated(code, filename=filename)
            findings.extend(_analyze_generic_non_python(code, filename=filename, language=language, layer="LEXICAL"))
            if psi_res.status == "INVALID_RESULT":
                unsupported_reasons.extend(psi_res.errors or ["Kotlin PSI integrity/input validation failed."])
                return StaticAnalysisReport(
                    passed=False,
                    status="INVALID",
                    language=language,
                    parser_used=f"{psi_res.parser_id}:{psi_res.parser_version or 'unknown'}",
                    parser_available=False,
                    capability="PSI",
                    parser_result=psi_res,
                    findings=findings,
                    unsupported_reasons=unsupported_reasons,
                )
            if psi_res.status in ("UNAVAILABLE", "TIMEOUT", "CRASHED", "UNSUPPORTED"):
                unsupported_reasons.extend(psi_res.errors or ["Kotlin PSI parser unavailable; lexical rules only."])
                if require_parser:
                    return StaticAnalysisReport(
                        passed=False,
                        status="INCOMPLETE",
                        language=language,
                        parser_used="kotlin-lexical-fallback",
                        parser_available=False,
                        capability="LEXICAL",
                        parser_result=psi_res,
                        findings=findings,
                        unsupported_reasons=unsupported_reasons,
                    )
                has_critical = any(f.severity in ("CRITICAL", "HIGH") for f in findings)
                return StaticAnalysisReport(
                    passed=not has_critical,
                    status="FAIL" if has_critical else "PASS",
                    language=language,
                    parser_used="kotlin-lexical-fallback",
                    parser_available=False,
                    capability="LEXICAL",
                    parser_result=psi_res,
                    findings=findings,
                    unsupported_reasons=unsupported_reasons,
                )
            for d in psi_res.diagnostics:
                findings.append(
                    StaticFinding(
                        rule_id=d.id,
                        rule_name=d.id,
                        severity=d.severity,
                        file_path=filename,
                        line_start=d.start_line,
                        line_end=d.end_line,
                        language="kotlin",
                        evidence=d.message[:200],
                        confidence=1.0,
                        analysis_layer="PARSER",
                        status="SYNTAX_ERROR",
                    )
                )
            has_critical = any(f.severity in ("CRITICAL", "HIGH") for f in findings)
            return StaticAnalysisReport(
                passed=not has_critical,
                status="FAIL" if has_critical else "PASS",
                language=language,
                parser_used=f"{psi_res.parser_id}:{psi_res.parser_version}",
                parser_available=True,
                capability="PSI",
                parser_result=psi_res,
                findings=findings,
                unsupported_reasons=unsupported_reasons,
            )

        if language == "typescript":
            ts_res = parse_typescript_ast_isolated(code, filename=filename)
            findings.extend(_analyze_generic_non_python(code, filename=filename, language=language, layer="LEXICAL"))
            if ts_res.status == "INVALID_RESULT":
                unsupported_reasons.extend(ts_res.errors or ["TypeScript AST integrity/input validation failed."])
                return StaticAnalysisReport(
                    passed=False,
                    status="INVALID",
                    language=language,
                    parser_used=f"{ts_res.parser_id}:{ts_res.parser_version or 'unknown'}",
                    parser_available=False,
                    capability="AST",
                    parser_result=ts_res,
                    findings=findings,
                    unsupported_reasons=unsupported_reasons,
                )
            if ts_res.status in ("UNAVAILABLE", "TIMEOUT", "CRASHED", "UNSUPPORTED"):
                unsupported_reasons.extend(ts_res.errors or ["TypeScript AST parser unavailable; lexical rules only."])
                if require_parser:
                    return StaticAnalysisReport(
                        passed=False,
                        status="INCOMPLETE",
                        language=language,
                        parser_used="typescript-lexical",
                        parser_available=False,
                        capability="LEXICAL",
                        parser_result=ts_res,
                        findings=findings,
                        unsupported_reasons=unsupported_reasons,
                    )
                has_critical = any(f.severity in ("CRITICAL", "HIGH") for f in findings)
                return StaticAnalysisReport(
                    passed=not has_critical,
                    status="FAIL" if has_critical else "PASS",
                    language=language,
                    parser_used="typescript-lexical",
                    parser_available=False,
                    capability="LEXICAL",
                    parser_result=ts_res,
                    findings=findings,
                    unsupported_reasons=unsupported_reasons,
                )
            for d in ts_res.diagnostics:
                findings.append(
                    StaticFinding(
                        rule_id=d.id,
                        rule_name=d.id,
                        severity=d.severity,
                        file_path=filename,
                        line_start=d.start_line,
                        line_end=d.end_line,
                        language="typescript",
                        evidence=d.message[:200],
                        confidence=1.0,
                        analysis_layer="PARSER",
                        status="SYNTAX_ERROR",
                    )
                )
            has_critical = any(f.severity in ("CRITICAL", "HIGH") for f in findings)
            return StaticAnalysisReport(
                passed=not has_critical,
                status="FAIL" if has_critical else "PASS",
                language=language,
                parser_used=f"{ts_res.parser_id}:{ts_res.parser_version}",
                parser_available=True,
                capability="AST",
                parser_result=ts_res,
                findings=findings,
                unsupported_reasons=unsupported_reasons,
            )

        if language in ("java", "text", "markdown"):
            findings.extend(_analyze_generic_non_python(code, filename=filename, language=language, layer="LEXICAL"))
            if language == "java":
                unsupported_reasons.append(f"{language} AST/compiler parser unavailable; lexical rules only.")
                if require_parser:
                    return StaticAnalysisReport(
                        passed=False,
                        status="INCOMPLETE",
                        language=language,
                        parser_used=f"{language}-lexical",
                        parser_available=False,
                        findings=findings,
                        unsupported_reasons=unsupported_reasons,
                    )
            has_critical = any(f.severity in ("CRITICAL", "HIGH") for f in findings)
            return StaticAnalysisReport(
                passed=not has_critical,
                status="FAIL" if has_critical else "PASS",
                language=language,
                parser_used="lexical",
                parser_available=(language in ("text", "markdown")),
                findings=findings,
                unsupported_reasons=unsupported_reasons,
            )

        # Unsupported language
        unsupported_reasons.append(f"Unsupported language for '{filename}'.")
        findings.append(
            StaticFinding(
                rule_id="UNSUPPORTED-LANGUAGE",
                rule_name="UNSUPPORTED-LANGUAGE",
                severity="INFO",
                file_path=filename,
                language="unsupported",
                evidence=f"No parser registered for {filename}",
                confidence=1.0,
                analysis_layer="PARSER",
                status="UNSUPPORTED",
            )
        )
        if require_parser:
            return StaticAnalysisReport(
                passed=False,
                status="INCOMPLETE",
                language="unsupported",
                parser_used="none",
                parser_available=False,
                findings=findings,
                unsupported_reasons=unsupported_reasons,
            )
        has_critical = any(f.severity in ("CRITICAL", "HIGH") for f in findings)
        return StaticAnalysisReport(
            passed=not has_critical,
            status="FAIL" if has_critical else "PASS",
            language="unsupported",
            parser_used="none",
            parser_available=False,
            findings=findings,
            unsupported_reasons=unsupported_reasons,
        )
