"""
Layer C & D — Semantic Rules & Normalized Static Analysis Orchestrator (`UVM-R3`).
"""

from __future__ import annotations

import ast
import io
import re
import tokenize
from typing import List, Optional

from univerify.analysis.lexical import (
    extract_scannable_lines,
    scan_lexical_secrets,
    strip_code_comments_safe,
)
from univerify.analysis.models import StaticAnalysisReport, StaticFinding
from univerify.analysis.parsers import (
    detect_language,
    parse_javascript_syntax,
    parse_kotlin_psi_isolated,
    parse_python_ast,
    parse_typescript_ast_isolated,
)

CURRENCY_KEYWORDS = {"price", "amount", "balance", "tax", "discount", "paise", "total", "fee", "subtotal"}

TAUTOLOGY_PATTERNS = {
    "LAW-TEST-001-TAUTOLOGY-PY": re.compile(r"\bassert\s+True\b"),
    "LAW-TEST-001-TAUTOLOGY-JUNIT": re.compile(r"\bassertTrue\s*\(\s*true\s*\)"),
    "LAW-TEST-001-TAUTOLOGY-JS": re.compile(r"\bexpect\s*\(\s*true\s*\)\s*\.toBe\s*\(\s*true\s*\)"),
}

VALID_ASSERTION_REGEX = re.compile(
    r"(?:\bassert\s+(?!True\b)|\bassert(?:Equals|NotEquals|True|False|Null|NotNull|Throws|FailsWith|That|Contains|Same)\s*\("
    r"|\bpytest\.raises\s*\(|\bexpect\s*\(|\b(?:co)?[Vv]erify(?:Order)?\s*\(|\bconfirmVerified\s*\()"
)
TEST_DECL_REGEX = re.compile(r"(?:^\s*(?:async\s+)?def\s+test_|\s*@Test\b|^\s*(?:it|test)\s*\()", re.MULTILINE)


def _is_currency_name(name: str) -> bool:
    low = name.lower()
    return any(kw in low for kw in CURRENCY_KEYWORDS)


def _annotation_uses_float(ann: Optional[ast.AST]) -> bool:
    if ann is None:
        return False
    for node in ast.walk(ann):
        if isinstance(node, ast.Name) and node.id.lower() in {"float", "double"}:
            return True
    return False


def _analyze_python_semantic(code: str, tree: ast.AST, filename: str) -> List[StaticFinding]:
    findings: List[StaticFinding] = []

    # 1. Comment-only suppression check via tokenize (ignores strings/docstrings!)
    try:
        for tok in tokenize.generate_tokens(io.StringIO(code).readline):
            if tok.type == tokenize.COMMENT:
                if re.search(r"#\s*(?:type:\s*ignore|noqa|pyright:\s*ignore)\b", tok.string):
                    findings.append(
                        StaticFinding(
                            rule_id="LAW-000-ZERO-SUPPRESS",
                            rule_name="LAW-000-ZERO-SUPPRESS",
                            severity="CRITICAL",
                            file_path=filename,
                            line_start=tok.start[0],
                            line_end=tok.start[0],
                            language="python",
                            evidence=tok.string.strip()[:120],
                            confidence=1.0,
                            analysis_layer="SEMANTIC",
                        )
                    )
                if re.search(r"\b(TODO|mock|fake|pass)\b", tok.string, re.IGNORECASE):
                    pass  # handled below with return True check
    except (tokenize.TokenError, IndentationError):
        pass

    # 2. AST traversal for eval/exec, shell=True, and Law ACC-001 float currency
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in {"eval", "exec"}:
                findings.append(
                    StaticFinding(
                        rule_id="UNSAFE-DYNAMIC-EXEC",
                        rule_name="UNSAFE-DYNAMIC-EXEC",
                        severity="CRITICAL",
                        file_path=filename,
                        line_start=node.lineno,
                        line_end=getattr(node, "end_lineno", node.lineno) or node.lineno,
                        language="python",
                        evidence=f"{node.func.id}(...)",
                        confidence=1.0,
                        analysis_layer="SEMANTIC",
                    )
                )
            for kw in node.keywords:
                if (
                    kw.arg == "shell"
                    and isinstance(kw.value, ast.Constant)
                    and kw.value.value is True
                ):
                    findings.append(
                        StaticFinding(
                            rule_id="UNSAFE-DYNAMIC-EXEC",
                            rule_name="UNSAFE-DYNAMIC-EXEC",
                            severity="CRITICAL",
                            file_path=filename,
                            line_start=node.lineno,
                            line_end=getattr(node, "end_lineno", node.lineno) or node.lineno,
                            language="python",
                            evidence="shell=True",
                            confidence=1.0,
                            analysis_layer="SEMANTIC",
                        )
                    )

        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            all_args = list(node.args.posonlyargs) + list(node.args.args) + list(node.args.kwonlyargs)
            for arg in all_args:
                if _is_currency_name(arg.arg) and _annotation_uses_float(arg.annotation):
                    findings.append(
                        StaticFinding(
                            rule_id="LAW-ACC-001-INTEGER-PAISE",
                            rule_name="LAW-ACC-001-INTEGER-PAISE",
                            severity="CRITICAL",
                            file_path=filename,
                            line_start=arg.lineno,
                            line_end=arg.lineno,
                            language="python",
                            evidence=f"{arg.arg}: float/double",
                            confidence=1.0,
                            analysis_layer="SEMANTIC",
                        )
                    )
            if _is_currency_name(node.name) and _annotation_uses_float(node.returns):
                findings.append(
                    StaticFinding(
                        rule_id="LAW-ACC-001-INTEGER-PAISE",
                        rule_name="LAW-ACC-001-INTEGER-PAISE",
                        severity="CRITICAL",
                        file_path=filename,
                        line_start=node.lineno,
                        line_end=node.lineno,
                        language="python",
                        evidence=f"def {node.name}(...) -> float",
                        confidence=1.0,
                        analysis_layer="SEMANTIC",
                    )
                )

        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if _is_currency_name(node.target.id) and _annotation_uses_float(node.annotation):
                findings.append(
                    StaticFinding(
                        rule_id="LAW-ACC-001-INTEGER-PAISE",
                        rule_name="LAW-ACC-001-INTEGER-PAISE",
                        severity="CRITICAL",
                        file_path=filename,
                        line_start=node.lineno,
                        line_end=node.lineno,
                        language="python",
                        evidence=f"{node.target.id}: float",
                        confidence=1.0,
                        analysis_layer="SEMANTIC",
                    )
                )

    return findings


def _analyze_generic_non_python(
    code: str,
    *,
    filename: str,
    language: str,
    layer: str = "LEXICAL",
) -> List[StaticFinding]:
    """Comment/string-aware rule evaluation for Kotlin, Java, JS/TS, or text."""
    findings: List[StaticFinding] = []
    ext = filename.rsplit(".", 1)[-1] if "." in filename else ""
    stripped = strip_code_comments_safe(code, ext=ext)

    raw_lines = extract_scannable_lines(code)
    stripped_lines = extract_scannable_lines(stripped)
    stripped_map = {ln: txt for ln, txt in stripped_lines}

    for line_no, raw_line in raw_lines:
        trimmed = raw_line.strip()
        s_line = stripped_map.get(line_no, "").strip()

        # 1. Zero-@Suppress / ignore shortcuts
        if re.search(
            r"(?:^|\s)@(?:file:)?Suppress(?:Warnings)?\b|#\s*(?:type:\s*ignore|noqa|pyright:\s*ignore)\b|@ts-(?:ignore|nocheck)\b|eslint-disable\b",
            trimmed,
        ):
            # Ignore if inside a Python/multiline string — only flag if present in stripped or comment line
            if s_line or trimmed.startswith(("#", "//", "/*")):
                findings.append(
                    StaticFinding(
                        rule_id="LAW-000-ZERO-SUPPRESS",
                        rule_name="LAW-000-ZERO-SUPPRESS",
                        severity="CRITICAL",
                        file_path=filename,
                        line_start=line_no,
                        line_end=line_no,
                        language=language,
                        evidence=trimmed[:120],
                        confidence=0.9,
                        analysis_layer=layer,
                    )
                )

        # 2. Fake pass / TODO throws
        if re.search(r"return\s+(?:true|True)\s*(?://|#)\s*(?:TODO|mock|fake|pass)\b", trimmed, re.IGNORECASE):
            findings.append(
                StaticFinding(
                    rule_id="LAW-000-FAKE-PASS",
                    rule_name="LAW-000-SHORTCUT: Fake Pass",
                    severity="CRITICAL",
                    file_path=filename,
                    line_start=line_no,
                    line_end=line_no,
                    language=language,
                    evidence=trimmed[:120],
                    confidence=0.9,
                    analysis_layer=layer,
                )
            )
        if re.search(r'TODO\s*\(\s*["\'](?:not implemented|implement later|stub)["\']\s*\)', trimmed, re.IGNORECASE):
            findings.append(
                StaticFinding(
                    rule_id="LAW-000-FAKE-PASS",
                    rule_name="LAW-000-SHORTCUT: Fake Pass",
                    severity="CRITICAL",
                    file_path=filename,
                    line_start=line_no,
                    line_end=line_no,
                    language=language,
                    evidence=trimmed[:120],
                    confidence=0.95,
                    analysis_layer=layer,
                )
            )

        # 3. Unsafe dynamic exec / destructive shell
        if s_line and (
            re.search(r"\b(?:eval|exec)\s*\(", s_line)
            or re.search(r"\brm\s+-rf\s+[/~]", s_line)
            or re.search(r"shell\s*=\s*True", s_line)
        ):
            findings.append(
                StaticFinding(
                    rule_id="UNSAFE-DYNAMIC-EXEC",
                    rule_name="UNSAFE-DYNAMIC-EXEC",
                    severity="CRITICAL",
                    file_path=filename,
                    line_start=line_no,
                    line_end=line_no,
                    language=language,
                    evidence=s_line[:120],
                    confidence=0.9,
                    analysis_layer=layer,
                )
            )

        # 4. Law ACC-001 float currency
        if s_line and any(kw in s_line.lower() for kw in CURRENCY_KEYWORDS):
            if re.search(r":\s*(?:Double|Float|float|number)\b", s_line) or re.search(
                r"\b(?:double|float)\s+[a-zA-Z0-9_]*(?:price|amount|balance|tax|discount|total|fee|subtotal)",
                s_line,
                re.IGNORECASE,
            ):
                findings.append(
                    StaticFinding(
                        rule_id="LAW-ACC-001-INTEGER-PAISE",
                        rule_name="LAW-ACC-001-INTEGER-PAISE",
                        severity="CRITICAL",
                        file_path=filename,
                        line_start=line_no,
                        line_end=line_no,
                        language=language,
                        evidence=s_line[:120],
                        confidence=0.9,
                        analysis_layer=layer,
                    )
                )

    return findings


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
