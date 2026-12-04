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
    """Strip comments/docstrings while preserving line count for accurate line-number reporting."""
    ext_norm = ext.lower().lstrip(".")

    def _preserve_newlines(match: re.Match) -> str:
        return "\n" * match.group(0).count("\n")

    result = text
    if ext_norm in ("kt", "kts", "java", "ts", "tsx", "js", "jsx", "rs", "go", "c", "cpp", ""):
        result = re.sub(r"/\*.*?\*/", _preserve_newlines, result, flags=re.DOTALL)
        result = re.sub(r"//[^\r\n]*", "", result)
    if ext_norm in ("py", ""):
        result = re.sub(r'"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\'', _preserve_newlines, result)
        result = re.sub(r"#[^\r\n]*", "", result)
    return result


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
        """Runs Level 1 checks across the input code or patch string."""
        violations: List[InvariantViolation] = []
        lines = code_or_patch.splitlines()
        ext = filename.rsplit(".", 1)[-1] if "." in filename else ""
        stripped_lines = strip_code_comments(code_or_patch, ext=ext).splitlines()

        for idx, line in enumerate(lines):
            line_no = idx + 1
            trimmed = line.strip()
            stripped_trimmed = stripped_lines[idx].strip() if idx < len(stripped_lines) else ""
            if not trimmed:
                continue

            # 1. Zero @Suppress / Python Shortcut Rule (Constitutional Law-000)
            if re.search(r"^\s*@(?:Suppress|suppress)\b", trimmed) or re.search(r"#\s*(?:type:\s*ignore|noqa)\b", trimmed):
                violations.append(InvariantViolation(
                    rule_name="LAW-000-ZERO-SUPPRESS",
                    severity="CRITICAL",
                    line_number=line_no,
                    snippet=trimmed[:120],
                    explanation="Forbidden @Suppress / ignore / noqa shortcut detected. Fix the underlying type or lint issue instead."
                ))

            # 2. Fake Pass / Shortcut Detector (Constitutional Law-000)
            for fake_name, regex in FAKE_PASS_PATTERNS.items():
                if regex.search(trimmed):
                    violations.append(InvariantViolation(
                        rule_name=f"LAW-000-SHORTCUT: {fake_name}",
                        severity="CRITICAL",
                        line_number=line_no,
                        snippet=trimmed[:120],
                        explanation="Fake pass or mock shortcut detected. Real domain implementation required."
                    ))

            # 3. Secret Signatures Scrubber
            for secret_name, regex in SECRET_REGEXES.items():
                if regex.search(trimmed):
                    violations.append(InvariantViolation(
                        rule_name="SECRET-LEAK-DETECTED",
                        severity="CRITICAL",
                        line_number=line_no,
                        snippet="[REDACTED SECRET SIGNATURE]",
                        explanation=f"Potential hardcoded {secret_name} detected in diff/source."
                    ))

            # 4. Unsafe Code Execution (skip comments/docstrings)
            if stripped_trimmed:
                for unsafe_name, regex in UNSAFE_PATTERNS.items():
                    if regex.search(stripped_trimmed):
                        violations.append(InvariantViolation(
                            rule_name="UNSAFE-DYNAMIC-EXEC",
                            severity="CRITICAL",
                            line_number=line_no,
                            snippet=stripped_trimmed[:120],
                            explanation=f"Dangerous dynamic execution or destructive call: {unsafe_name}."
                        ))

            # 5. Law ACC-001 Integer Paise (Floating-Point Currency Detection, comment-aware)
            stripped_lower = stripped_trimmed.lower()
            if stripped_lower and any(k in stripped_lower for k in CURRENCY_KEYWORDS):
                if re.search(r":\s*(?:Double|Float|float)\b", stripped_trimmed) or re.search(r"\b(?:double|float)\s+[a-zA-Z0-9_]*[Pp]rice", stripped_trimmed):
                    violations.append(InvariantViolation(
                        rule_name="LAW-ACC-001-INTEGER-PAISE",
                        severity="CRITICAL",
                        line_number=line_no,
                        snippet=stripped_trimmed[:120],
                        explanation="Floating-point Double/Float/float currency type detected. Law ACC-001 strictly mandates Integer Paise (Long/Int) to prevent rounding drift."
                    ))

        has_critical = any(v.severity == "CRITICAL" for v in violations)
        return InvariantCheckResult(
            passed=(not has_critical),
            violations=violations
        )
