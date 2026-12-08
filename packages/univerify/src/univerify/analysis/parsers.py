"""
Layer B — Language-Aware Parsers (`UVM-R3`).

- Python: stdlib `ast` + `tokenize`.
- JavaScript: `node --check` (when Node.js is available).
- TypeScript / Kotlin: checks for real parser/compiler (`tsc`/`kotlinc`); if absent,
  explicitly marks `parser_available=False` instead of pretending regex == PSI/AST.
"""

from __future__ import annotations

import ast
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import List, Optional, Tuple

from univerify.analysis.models import StaticFinding

EXT_TO_LANGUAGE = {
    ".py": "python",
    ".kt": "kotlin",
    ".kts": "kotlin",
    ".java": "java",
    ".js": "javascript",
    ".mjs": "javascript",
    ".cjs": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".txt": "text",
    ".md": "markdown",
}


def detect_language(filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    return EXT_TO_LANGUAGE.get(suffix, "unsupported")


def parse_python_ast(
    code: str, filename: str
) -> Tuple[Optional[ast.AST], List[StaticFinding]]:
    try:
        tree = ast.parse(code, filename=filename)
        return tree, []
    except SyntaxError as exc:
        line = exc.lineno or 1
        return None, [
            StaticFinding(
                rule_id="SYNTAX-ERROR-PYTHON",
                rule_name="SYNTAX-ERROR-PYTHON",
                severity="CRITICAL",
                file_path=filename,
                line_start=line,
                line_end=line,
                language="python",
                evidence=f"SyntaxError: {exc.msg}",
                confidence=1.0,
                analysis_layer="PARSER",
                status="SYNTAX_ERROR",
            )
        ]


def parse_javascript_syntax(
    code: str, filename: str
) -> Tuple[bool, str, List[StaticFinding]]:
    node_bin = shutil.which("node")
    if not node_bin:
        return False, "node-unavailable", []
    suffix = Path(filename).suffix.lower() or ".js"
    with tempfile.NamedTemporaryFile("w", suffix=suffix, encoding="utf-8", delete=True) as tf:
        tf.write(code)
        tf.flush()
        proc = subprocess.run(
            [node_bin, "--check", tf.name],
            capture_output=True,
            text=True,
            timeout=5,
        )
    if proc.returncode != 0:
        err_line = (proc.stderr or proc.stdout or "JS syntax error").strip().splitlines()[0]
        return True, f"node-{node_bin}", [
            StaticFinding(
                rule_id="SYNTAX-ERROR-JS",
                rule_name="SYNTAX-ERROR-JS",
                severity="CRITICAL",
                file_path=filename,
                line_start=1,
                line_end=1,
                language="javascript",
                evidence=err_line[:200],
                confidence=1.0,
                analysis_layer="PARSER",
                status="SYNTAX_ERROR",
            )
        ]
    return True, f"node-{node_bin}", []


def check_kotlin_parser_availability() -> Tuple[bool, str]:
    kotlinc = shutil.which("kotlinc")
    if kotlinc:
        return True, f"kotlinc:{kotlinc}"
    return False, "kotlin-lexical-fallback"
