"""
Layer C — Semantic & Lexical Rule Evaluators (`UVM-R3`).
"""

from __future__ import annotations

import ast
import io
import logging
import re
import tokenize
from typing import List, Optional

from univerify.analysis.lexical import extract_scannable_lines, strip_code_comments_safe
from univerify.analysis.models import StaticFinding

logger = logging.getLogger(__name__)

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


_NON_CURRENCY_SUFFIXES = (
    "_score",
    "_count",
    "_qty",
    "_quantity",
    "_ratio",
    "_pct",
    "_percent",
    "_index",
    "_bytes",
    "_ms",
    "_sec",
)


def _is_currency_name(name: str) -> bool:
    low = name.lower()
    if low.endswith(_NON_CURRENCY_SUFFIXES):
        return False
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
    except (tokenize.TokenError, IndentationError) as exc:
        logger.debug("Tokenization halted early during static analysis: %s", exc)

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
            re.search(r"(?<!\.)\b(?:eval|exec)\s*\(", s_line)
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

        # 5. Mobile UI Guard: warn when ungated GOLDEN_MINOR or raw 0.382f is used without responsive width guard
        if language == "kotlin" and s_line and ("GOLDEN_MINOR" in s_line or "0.382f" in s_line):
            if "tablet" not in s_line.lower() and "wide" not in s_line.lower() and "desktop" not in s_line.lower():
                findings.append(
                    StaticFinding(
                        rule_id="UX-MOBILE-WIDTH-BUDGET",
                        rule_name="UX-MOBILE-WIDTH-BUDGET: Verify >= 150dp minor column on compact phones",
                        severity="WARNING",
                        file_path=filename,
                        line_start=line_no,
                        line_end=line_no,
                        language=language,
                        evidence=s_line[:120],
                        confidence=0.75,
                        analysis_layer=layer,
                    )
                )

        # 6. Anti-AI-Slop Guard: warn when raw Unicode emojis appear in Kotlin UI text literals
        if language == "kotlin" and s_line and not s_line.startswith("//") and 'text = "' in s_line:
            if any(ord(ch) >= 0x1F300 or ch in "⚡💵📱💳🏦📒🔄🔊📋✅❌⚠" for ch in s_line):
                findings.append(
                    StaticFinding(
                        rule_id="UX-NO-RAW-EMOJI",
                        rule_name="UX-NO-RAW-EMOJI: Replace raw emoji in UI text with Material vector Icon",
                        severity="WARNING",
                        file_path=filename,
                        line_start=line_no,
                        line_end=line_no,
                        language=language,
                        evidence=s_line[:120],
                        confidence=0.85,
                        analysis_layer=layer,
                    )
                )

    return findings
