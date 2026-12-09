"""
UniVerify Level 1: Constitutional Invariant & Security Code Guard
=================================================================
Enforces Constitutional Law-000 (Zero Shortcuts, Zero @Suppress, Zero Stubs),
Constitutional Law ACC-001 (Zero Floating-Point Currency),
Zero-Secret Leakage defense, and Safe Execution boundaries.
"""

import re
from typing import Dict, Any, List, Optional
from univerify.models import InvariantCheckResult, InvariantViolation

SECRET_REGEXES = {
    "Google API Key": re.compile(r"AI" + r"za[0-9A-Za-z\-_]{35}"),
    "GitHub Token": re.compile(r"(?:gh" + r"p_[0-9A-Za-z]{36}|github_pat_[0-9A-Za-z_]{40,})"),
    "OpenAI Secret Key": re.compile(r"sk" + r"-[a-zA-Z0-9_-]{32,}"),
    "AWS Access Key": re.compile(r"AK" + r"IA[0-9A-Z]{16}"),
    "Private Key Block": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
}

UNSAFE_PATTERNS = {
    "Unsafe Dynamic Python Eval": re.compile(r"\b(?:eval|exec)\s*\("),
    "Destructive Shell Command": re.compile(r"\brm\s+-rf\s+[/~]"),
    "Unwhitelisted Shell Subprocess": re.compile(r"shell\s*=\s*True"),
}

FAKE_PASS_PATTERNS = {
    "Fake Mock Pass Return": re.compile(r"return\s+(?:true|True)\s*//\s*(?:TODO|mock|fake|pass)", re.IGNORECASE),
    "Unimplemented TODO Throw": re.compile(r'TODO\s*\(\s*["\'](?:not implemented|implement later|stub)["\']\s*\)', re.IGNORECASE),
}

CURRENCY_KEYWORDS = {"price", "amount", "balance", "tax", "discount", "paise", "total", "fee", "subtotal"}

TAUTOLOGY_PATTERNS = {
    "Python Tautology": re.compile(r"\bassert\s+True\b"),
    "JUnit Tautology": re.compile(r"\bassertTrue\s*\(\s*true\s*\)"),
    "JS Tautology": re.compile(r"\bexpect\s*\(\s*true\s*\)\s*\.toBe\s*\(\s*true\s*\)"),
}

VALID_ASSERTION_REGEX = re.compile(
    r"(?:\bassert\s+(?!True\b)|\bassert(?:Equals|NotEquals|True|False|Null|NotNull|Throws|FailsWith|That|Contains|Same)\s*\("
    r"|\bpytest\.raises\s*\(|\bexpect\s*\(|\b(?:co)?[Vv]erify(?:Order)?\s*\(|\bconfirmVerified\s*\()"
)

TEST_DECL_REGEX = re.compile(
    r"(?:^\s*(?:async\s+)?def\s+test_|\s*@Test\b|^\s*(?:it|test)\s*\()"
    , re.MULTILINE
)


def strip_code_comments(text: str, ext: str = "") -> str:
    """Strip comments while preserving line count and string literals (UVM-R3)."""
    from univerify.analysis.lexical import strip_code_comments_safe

    return strip_code_comments_safe(text, ext=ext)


class InvariantGuard:

    @classmethod
    def check_test_quality(cls, code: str, filename: str = "test_file.py") -> InvariantCheckResult:
        """LAW-TEST-001: Reject assertion-free or tautological unit test files."""
        violations: List[InvariantViolation] = []
        ext = filename.rsplit(".", 1)[-1] if "." in filename else ""
        stripped = strip_code_comments(code, ext=ext)

        for idx, line in enumerate(stripped.splitlines(), start=1):
            for name, regex in TAUTOLOGY_PATTERNS.items():
                if regex.search(line):
                    violations.append(
                        InvariantViolation(
                            rule_name="LAW-TEST-001-TAUTOLOGY",
                            severity="CRITICAL",
                            line_number=idx,
                            snippet=line.strip()[:120],
                            explanation=f"{name} detected. Tests must assert real domain behavior.",
                        )
                    )

        has_tests = bool(TEST_DECL_REGEX.search(stripped))
        has_real_assertions = bool(VALID_ASSERTION_REGEX.search(stripped))
        if has_tests and not has_real_assertions:
            violations.append(
                InvariantViolation(
                    rule_name="LAW-TEST-001-EMPTY-ASSERTIONS",
                    severity="CRITICAL",
                    line_number=1,
                    snippet=filename,
                    explanation="Test file declares test cases but contains zero real assertions.",
                )
            )

        return InvariantCheckResult(
            passed=not any(v.severity == "CRITICAL" for v in violations),
            violations=violations,
        )

    @classmethod
    def check_code(cls, code_or_patch: str, filename: str = "code") -> InvariantCheckResult:
        """Runs layered static analysis (Lexical -> Parser -> Semantic) via UVM-R3."""
        import textwrap
        from univerify.analysis.orchestrator import LayeredStaticAnalyzer

        source = code_or_patch
        if filename.endswith(".py") and source.lstrip("\r\n").startswith((" ", "\t")):
            dedented = textwrap.dedent(source)
            if dedented != source:
                source = dedented

        report = LayeredStaticAnalyzer.analyze(source, filename=filename)
        violations: List[InvariantViolation] = []
        for f in report.findings:
            if f.status == "UNSUPPORTED" and f.severity == "INFO":
                continue
            violations.append(
                InvariantViolation(
                    rule_id=f.rule_id,
                    rule_name=f.rule_name,
                    severity=f.severity,
                    line_number=f.line_start,
                    snippet=f.evidence[:120],
                    explanation=f.evidence or f.rule_name,
                )
            )
        return InvariantCheckResult(
            passed=report.passed,
            violations=violations,
        )
