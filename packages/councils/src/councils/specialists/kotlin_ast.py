"""
Kotlin Android & Systems Prime Specialist.
Implements structural delimiter balance checking, Law-000 Zero @Suppress,
Law ACC-001 Integer Paise, and Material 3 48dp touch-target invariants.
"""

import os
import re
from pathlib import Path
from typing import List, Optional, Tuple

from ..contracts.models import (
    CodeAuditReport,
    CodeFinding,
    FindingSeverity,
    TriadLanguage,
)


def _check_delimiter_balance(code_text: str) -> Tuple[bool, str]:
    """Validates balanced braces/parens/brackets outside string literals and comments."""
    pairs = {"(": ")", "[": "]", "{": "}"}
    closing = {v: k for k, v in pairs.items()}
    stack: List[Tuple[str, int]] = []
    in_single = False
    in_double = False
    in_line_comment = False
    in_block_comment = False
    escape = False
    line = 1

    i = 0
    n = len(code_text)
    while i < n:
        ch = code_text[i]
        nxt = code_text[i + 1] if i + 1 < n else ""

        if ch == "\n":
            line += 1
            in_line_comment = False
            escape = False
            i += 1
            continue

        if in_line_comment:
            i += 1
            continue
        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 2
                continue
            i += 1
            continue

        if escape:
            escape = False
            i += 1
            continue

        if in_single:
            if ch == "\\":
                escape = True
            elif ch == "'":
                in_single = False
            i += 1
            continue
        if in_double:
            if ch == "\\":
                escape = True
            elif ch == '"':
                in_double = False
            i += 1
            continue

        if ch == "/" and nxt == "/":
            in_line_comment = True
            i += 2
            continue
        if ch == "/" and nxt == "*":
            in_block_comment = True
            i += 2
            continue
        if ch == "'":
            in_single = True
            i += 1
            continue
        if ch == '"':
            in_double = True
            i += 1
            continue

        if ch in pairs:
            stack.append((ch, line))
        elif ch in closing:
            if not stack or stack[-1][0] != closing[ch]:
                return False, f"Unmatched closing '{ch}' at line {line}"
            stack.pop()
        i += 1

    if stack:
        ch, ln = stack[-1]
        return False, f"Unclosed '{ch}' opened at line {ln}"
    return True, "Balanced delimiters"


def _strip_comments_and_strings(code_text: str) -> str:
    """Replaces comments and string literals with spaces to avoid regex false positives."""
    out: List[str] = []
    in_single = False
    in_double = False
    in_line_comment = False
    in_block_comment = False
    escape = False
    i = 0
    n = len(code_text)

    while i < n:
        ch = code_text[i]
        nxt = code_text[i + 1] if i + 1 < n else ""
        if ch == "\n":
            in_line_comment = False
            escape = False
            out.append("\n")
            i += 1
            continue
        if in_line_comment:
            out.append(" ")
            i += 1
            continue
        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                out.append("  ")
                i += 2
                continue
            out.append(" ")
            i += 1
            continue
        if escape:
            escape = False
            out.append(" ")
            i += 1
            continue
        if in_single:
            if ch == "\\":
                escape = True
            elif ch == "'":
                in_single = False
            out.append(" ")
            i += 1
            continue
        if in_double:
            if ch == "\\":
                escape = True
            elif ch == '"':
                in_double = False
            out.append(" ")
            i += 1
            continue
        if ch == "/" and nxt == "/":
            in_line_comment = True
            out.append("  ")
            i += 2
            continue
        if ch == "/" and nxt == "*":
            in_block_comment = True
            out.append("  ")
            i += 2
            continue
        if ch == "'":
            in_single = True
            out.append(" ")
            i += 1
            continue
        if ch == '"':
            in_double = True
            out.append(" ")
            i += 1
            continue
        out.append(ch)
        i += 1

    return "".join(out)


class KotlinSpecialist:
    """Specialist engine for Kotlin & Android systems architecture & verification."""

    SUPPRESS_PATTERN = re.compile(r"@(?:file:)?Suppress\s*\([^\)]*\)", re.MULTILINE)
    FLOAT_MONEY_PATTERN = re.compile(
        r"(?:val|var)\s+(?:amount|price|balance|total|subtotal|discount|tax|fee|rate)\s*:\s*(?:Float|Double)\b",
        re.IGNORECASE,
    )
    TOUCH_TARGET_SUB_48DP = re.compile(r"\.size\s*\(\s*([1-3]?[0-9]|4[0-7])\.dp\s*\)", re.IGNORECASE)
    THREAD_SLEEP_PATTERN = re.compile(r"\bThread\.sleep\s*\(", re.MULTILINE)

    def __init__(self, repo_root: Optional[str] = None):
        self.repo_root = Path(repo_root or os.getcwd()).resolve()

    def audit_code(self, code_text: str, file_path: str = "Component.kt") -> CodeAuditReport:
        """Audits Kotlin source code for delimiter balance, @Suppress, Paise money, and touch targets."""
        findings: List[CodeFinding] = []

        delim_valid, delim_msg = _check_delimiter_balance(code_text)
        if not delim_valid:
            findings.append(CodeFinding(
                rule_id="KT-DELIMITER-CORRUPT",
                severity=FindingSeverity.CRITICAL,
                file_path=file_path,
                line_number=1,
                message=f"Delimiter / Brace Syntax Corruption: {delim_msg}",
                snippet="Brace/parenthesis mismatch",
                source_engine="kotlin_structural",
            ))

        sanitized = _strip_comments_and_strings(code_text)

        for match in self.SUPPRESS_PATTERN.finditer(sanitized):
            line_no = sanitized[:match.start()].count("\n") + 1
            findings.append(CodeFinding(
                rule_id="LAW-000-ZERO-SUPPRESS",
                severity=FindingSeverity.CRITICAL,
                file_path=file_path,
                line_number=line_no,
                message="Strict Invariant Violation: '@Suppress' is 100% strictly forbidden by Constitutional Law-000.",
                snippet=match.group(0),
                source_engine="kotlin_structural",
            ))

        is_financial = any(
            kw in file_path.lower()
            for kw in ["invoice", "ledger", "bill", "payment", "account", "order", "sale", "pos"]
        )
        for match in self.FLOAT_MONEY_PATTERN.finditer(sanitized):
            line_no = sanitized[:match.start()].count("\n") + 1
            severity = FindingSeverity.CRITICAL if is_financial else FindingSeverity.WARNING
            findings.append(CodeFinding(
                rule_id="LAW-ACC-001-FLOAT-MONEY",
                severity=severity,
                file_path=file_path,
                line_number=line_no,
                message="Float/Double money detected. Law ACC-001 mandates unboxed integer Long/Int paise to prevent IEEE-754 precision loss.",
                snippet=match.group(0),
                source_engine="kotlin_structural",
            ))

        for match in self.TOUCH_TARGET_SUB_48DP.finditer(sanitized):
            line_no = sanitized[:match.start()].count("\n") + 1
            findings.append(CodeFinding(
                rule_id="M3-TOUCH-BOUNDS-48DP",
                severity=FindingSeverity.WARNING,
                file_path=file_path,
                line_number=line_no,
                message=f"Touch target {match.group(0)} is below the WCAG / Material 3 48x48dp minimum clickable bounding box.",
                snippet=match.group(0),
                source_engine="kotlin_structural",
            ))

        for match in self.THREAD_SLEEP_PATTERN.finditer(sanitized):
            line_no = sanitized[:match.start()].count("\n") + 1
            findings.append(CodeFinding(
                rule_id="KT-THREAD-SLEEP-BLOCKING",
                severity=FindingSeverity.CRITICAL,
                file_path=file_path,
                line_number=line_no,
                message="Blocking 'Thread.sleep()' detected. Use 'delay()' from kotlinx.coroutines to avoid stalling the dispatcher.",
                snippet=match.group(0),
                source_engine="kotlin_structural",
            ))

        crit_count = sum(1 for f in findings if f.severity == FindingSeverity.CRITICAL)
        return CodeAuditReport(
            language=TriadLanguage.KOTLIN,
            target_path=file_path,
            passed=(crit_count == 0),
            findings=findings,
            summary=f"Kotlin audit: {len(findings)} findings ({crit_count} critical)",
        )

    def audit_file(self, full_path: Path) -> CodeAuditReport:
        """Audits a Kotlin source file on disk."""
        try:
            rel_path = str(full_path.relative_to(self.repo_root))
        except ValueError:
            rel_path = str(full_path)

        try:
            with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                code_text = f.read()
            return self.audit_code(code_text=code_text, file_path=rel_path)
        except OSError as e:
            return CodeAuditReport(
                language=TriadLanguage.KOTLIN,
                target_path=rel_path,
                passed=False,
                findings=[CodeFinding(
                    rule_id="IO-ERROR",
                    severity=FindingSeverity.CRITICAL,
                    file_path=rel_path,
                    line_number=1,
                    message=f"Failed to read file: {e}",
                    source_engine="kotlin_structural",
                )],
                summary=f"I/O error during audit: {e}",
            )
