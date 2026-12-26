"""
Layer A — Comment/String-Aware Lexical Scanner & Comment Stripper (`UVM-R3`).
"""

from __future__ import annotations

import io
import re
import tokenize
from typing import List, Tuple

from univerify.analysis.models import StaticFinding

SECRET_REGEXES = {
    "SECRET-GOOGLE-API-KEY": re.compile(r"AI" + r"za[0-9A-Za-z\-_]{35}"),
    "SECRET-GITHUB-TOKEN": re.compile(r"(?:gh" + r"p_[0-9A-Za-z]{36}|github_pat_[0-9A-Za-z_]{40,})"),
    "SECRET-OPENAI-KEY": re.compile(r"sk" + r"-[a-zA-Z0-9_-]{32,}"),
    "SECRET-AWS-ACCESS-KEY": re.compile(r"AK" + r"IA[0-9A-Z]{16}"),
    "SECRET-PRIVATE-KEY-BLOCK": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
}


def _strip_c_family_comments(text: str) -> str:
    """State-machine comment stripper for C/Kotlin/Java/JS/TS that preserves string literals."""
    out: List[str] = []
    i = 0
    n = len(text)
    in_line_comment = False
    in_block_comment = False
    quote_char: str | None = None

    while i < n:
        ch = text[i]
        nxt = text[i + 1] if i + 1 < n else ""

        if in_line_comment:
            if ch == "\n":
                in_line_comment = False
                out.append("\n")
            i += 1
            continue

        if in_block_comment:
            if ch == "*" and nxt == "/":
                in_block_comment = False
                i += 2
            else:
                if ch == "\n":
                    out.append("\n")
                i += 1
            continue

        if quote_char is not None:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(nxt)
                i += 2
                continue
            if ch == quote_char:
                quote_char = None
            i += 1
            continue

        # Not in string or comment
        if ch == "/" and nxt == "/":
            in_line_comment = True
            i += 2
            continue
        if ch == "/" and nxt == "*":
            in_block_comment = True
            i += 2
            continue
        if ch in ('"', "'", "`"):
            quote_char = ch
            out.append(ch)
            i += 1
            continue

        out.append(ch)
        i += 1

    return "".join(out)


def _strip_python_comments(text: str) -> str:
    """Token-aware Python comment stripper that preserves `#` inside string literals."""
    lines = text.splitlines(keepends=True)
    if not lines:
        return text
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, IndentationError):
        return text

    # Blank out COMMENT token spans while preserving line numbers
    mutable_lines = [list(line) for line in lines]
    for tok in tokens:
        if tok.type == tokenize.COMMENT:
            srow, scol = tok.start
            erow, ecol = tok.end
            if srow == erow and 1 <= srow <= len(mutable_lines):
                row = mutable_lines[srow - 1]
                for c in range(scol, min(ecol, len(row))):
                    if row[c] not in ("\r", "\n"):
                        row[c] = " "
    return "".join("".join(r).rstrip(" ") if "".join(r).strip() == "" and "\n" in "".join(r) else "".join(r) for r in mutable_lines)


def strip_code_comments_safe(text: str, ext: str = "") -> str:
    """
    Strip comments while preserving line count and string literals.
    Fixes UVM-07 where `'url = "https://example.com/#section"'` was corrupted.
    """
    ext_norm = ext.lower().lstrip(".")
    if ext_norm == "py":
        return _strip_python_comments(text)
    if ext_norm in ("kt", "kts", "java", "ts", "tsx", "js", "jsx", "mjs", "cjs", "rs", "go", "c", "cpp"):
        return _strip_c_family_comments(text)
    # Generic fallback: preserve strings while stripping // and /* */
    return _strip_c_family_comments(text)


def extract_scannable_lines(text: str) -> List[Tuple[int, str]]:
    """
    If `text` is a unified diff, return only added (`+`) lines with target line numbers.
    Otherwise return all `(1-based line_number, line)` pairs.
    """
    raw_lines = text.splitlines()
    is_diff = any(ln.startswith("+++ ") or ln.startswith("@@ ") for ln in raw_lines[:20])
    if not is_diff:
        return [(idx, line) for idx, line in enumerate(raw_lines, start=1)]

    result: List[Tuple[int, str]] = []
    cur_line = 1
    hunk_re = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
    for line in raw_lines:
        m = hunk_re.match(line)
        if m:
            cur_line = int(m.group(1))
            continue
        if line.startswith(("+++ ", "--- ", "diff --git ", "index ")):
            continue
        if line.startswith("+"):
            result.append((cur_line, line[1:]))
            cur_line += 1
        elif line.startswith("-"):
            continue
        else:
            cur_line += 1
    return result


def scan_lexical_secrets(
    text: str,
    *,
    filename: str,
    language: str,
) -> List[StaticFinding]:
    """Layer A lexical scan for hardcoded credentials/secrets."""
    findings: List[StaticFinding] = []
    for line_no, line in extract_scannable_lines(text):
        for rule_id, regex in SECRET_REGEXES.items():
            if regex.search(line):
                findings.append(
                    StaticFinding(
                        rule_id=rule_id,
                        rule_name="SECRET-LEAK-DETECTED",
                        severity="CRITICAL",
                        file_path=filename,
                        line_start=line_no,
                        line_end=line_no,
                        language=language,
                        evidence="[REDACTED SECRET MATCH]",
                        confidence=0.95,
                        analysis_layer="LEXICAL",
                        status="FINDING",
                    )
                )
    return findings
