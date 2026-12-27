"""
Layer B — Language-Aware Parsers (`UVM-R3`).

- Python: stdlib `ast` + `tokenize`.
- JavaScript: `node --check` (when Node.js is available).
- TypeScript / Kotlin: checks for real parser/compiler (`tsc`/`kotlinc`); if absent,
  explicitly marks `parser_available=False` instead of pretending regex == PSI/AST.
"""

from __future__ import annotations

import ast
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path
from typing import Literal
from typing import Any, Dict, List, Optional, Tuple

from univerify.analysis.models import (
    ParserCapability,
    ParserDiagnostic,
    ParserResult,
    StaticFinding,
)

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
    ".mts": "typescript",
    ".cts": "typescript",
    ".go": "go",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".cxx": "cpp",
    ".hpp": "cpp",
    ".h": "cpp",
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


def parse_go_syntax(code: str, filename: str = "main.go") -> Tuple[bool, str, List[StaticFinding]]:
    """Run real `gofmt -e` syntax check when Go toolchain is installed."""
    gofmt_bin = shutil.which("gofmt")
    if not gofmt_bin:
        return False, "UNAVAILABLE: gofmt binary not installed", []
    proc = subprocess.run(
        [gofmt_bin, "-e"],
        input=code,
        capture_output=True,
        text=True,
        timeout=5,
    )
    if proc.returncode != 0:
        err_line = (proc.stderr or proc.stdout or "Go syntax error").strip().splitlines()[0]
        return True, f"gofmt-{gofmt_bin}", [
            StaticFinding(
                rule_id="SYNTAX-ERROR-GO",
                rule_name="SYNTAX-ERROR-GO",
                severity="CRITICAL",
                file_path=filename,
                line_start=1,
                line_end=1,
                language="go",
                evidence=err_line[:200],
                confidence=1.0,
                analysis_layer="PARSER",
                status="SYNTAX_ERROR",
            )
        ]
    return True, f"gofmt-{gofmt_bin}", []


def parse_cpp_syntax(code: str, filename: str = "main.cpp") -> Tuple[bool, str, List[StaticFinding]]:
    """Run `clang++ -fsyntax-only` when available; return UNAVAILABLE when absent."""
    clang_bin = shutil.which("clang++")
    if not clang_bin:
        return False, "UNAVAILABLE: clang++ compiler not installed", []
    suffix = Path(filename).suffix.lower() or ".cpp"
    with tempfile.NamedTemporaryFile("w", suffix=suffix, encoding="utf-8", delete=True) as tf:
        tf.write(code)
        tf.flush()
        proc = subprocess.run(
            [clang_bin, "-fsyntax-only", tf.name],
            capture_output=True,
            text=True,
            timeout=10,
        )
    if proc.returncode != 0:
        err_line = (proc.stderr or "C++ syntax error").strip().splitlines()[0]
        return True, f"clang++-{clang_bin}", [
            StaticFinding(
                rule_id="SYNTAX-ERROR-CPP",
                rule_name="SYNTAX-ERROR-CPP",
                severity="CRITICAL",
                file_path=filename,
                line_start=1,
                line_end=1,
                language="cpp",
                evidence=err_line[:200],
                confidence=1.0,
                analysis_layer="PARSER",
                status="SYNTAX_ERROR",
            )
        ]
    return True, f"clang++-{clang_bin}", []


_DEFAULT_KOTLINC_CANDIDATES: Tuple[str, ...] = (
    "/opt/android-studio/plugins/Kotlin/kotlinc/bin/kotlinc",
    "/usr/local/bin/kotlinc",
    "/usr/bin/kotlinc",
)
_KOTLIN_SYNTAX_ERROR_RE = re.compile(
    r":(\d+):(?:\d+:)?\s*error:\s*(syntax error:.*|expecting .*|unexpected .*)",
    re.IGNORECASE,
)


def _resolve_kotlinc_bin() -> Optional[str]:
    override = os.environ.get("UNIVERIFY_KOTLINC_BIN")
    if override is not None:
        candidate = override.strip()
        if not candidate:
            return None
        path = Path(candidate)
        return str(path) if path.is_file() and os.access(path, os.X_OK) else None
    found = shutil.which("kotlinc")
    if found:
        return found
    for candidate in _DEFAULT_KOTLINC_CANDIDATES:
        path = Path(candidate)
        if path.is_file() and os.access(path, os.X_OK):
            return str(path)
    return None


def check_kotlin_parser_availability() -> Tuple[bool, str]:
    kotlinc = _resolve_kotlinc_bin()
    if kotlinc:
        return True, f"kotlinc:{kotlinc}"
    return False, "kotlin-lexical-fallback"


def parse_kotlin_syntax(
    code: str, filename: str
) -> Tuple[bool, str, List[StaticFinding]]:
    """Run real `kotlinc` compiler syntax check on Kotlin source when available."""
    kotlinc_bin = _resolve_kotlinc_bin()
    if not kotlinc_bin:
        return False, "kotlin-lexical-fallback", []
    suffix = Path(filename).suffix.lower()
    if suffix not in (".kt", ".kts"):
        suffix = ".kt"
    with tempfile.TemporaryDirectory(prefix="univerify_kt_") as tmpdir:
        tmp_root = Path(tmpdir)
        src_path = tmp_root / f"Check{suffix}"
        out_dir = tmp_root / "out"
        out_dir.mkdir(exist_ok=True)
        src_path.write_text(code, encoding="utf-8")
        try:
            proc = subprocess.run(
                [kotlinc_bin, str(src_path), "-d", str(out_dir)],
                capture_output=True,
                text=True,
                timeout=20,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return True, f"kotlinc:{kotlinc_bin}", [
                StaticFinding(
                    rule_id="PARSER-TIMEOUT-KOTLIN",
                    rule_name="PARSER-TIMEOUT-KOTLIN",
                    severity="HIGH",
                    file_path=filename,
                    line_start=1,
                    line_end=1,
                    language="kotlin",
                    evidence=str(exc)[:200],
                    confidence=0.9,
                    analysis_layer="PARSER",
                    status="PARSER_ERROR",
                )
            ]
    if proc.returncode != 0:
        combined = f"{proc.stderr}\n{proc.stdout}"
        findings: List[StaticFinding] = []
        for match in _KOTLIN_SYNTAX_ERROR_RE.finditer(combined):
            line_no = int(match.group(1))
            msg = match.group(2).strip()
            findings.append(
                StaticFinding(
                    rule_id="SYNTAX-ERROR-KOTLIN",
                    rule_name="SYNTAX-ERROR-KOTLIN",
                    severity="CRITICAL",
                    file_path=filename,
                    line_start=line_no,
                    line_end=line_no,
                    language="kotlin",
                    evidence=msg[:200],
                    confidence=1.0,
                    analysis_layer="PARSER",
                    status="SYNTAX_ERROR",
                )
            )
        if findings:
            return True, f"kotlinc:{kotlinc_bin}", findings
    return True, f"kotlinc:{kotlinc_bin}", []


def _payload_to_parser_result(
    *,
    payload: Dict[str, Any],
    request_id: str,
    language: str,
    filename: str,
    default_parser_id: str,
    default_runtime_id: str,
    capability: ParserCapability,
    expected_digest: str,
) -> ParserResult:
    raw_status = str(payload.get("status", "CRASHED"))
    valid_statuses = {
        "SUCCESS",
        "SYNTAX_ERROR",
        "UNAVAILABLE",
        "UNSUPPORTED",
        "TIMEOUT",
        "CRASHED",
        "INVALID_RESULT",
    }
    status = raw_status if raw_status in valid_statuses else "INVALID_RESULT"
    if status in ("SUCCESS", "SYNTAX_ERROR") and payload.get("source_digest") != expected_digest:
        return ParserResult(
            request_id=request_id,
            language=language,
            parser_id=str(payload.get("parser_id") or default_parser_id),
            parser_version=str(payload.get("parser_version") or ""),
            runtime_id=str(payload.get("runtime_id") or default_runtime_id),
            capability=capability,
            status="INVALID_RESULT",
            source_digest=str(payload.get("source_digest") or ""),
            errors=["Source digest mismatch in parser result."],
        )

    diags: List[ParserDiagnostic] = []
    for d in payload.get("diagnostics") or []:
        if not isinstance(d, dict):
            continue
        diags.append(
            ParserDiagnostic(
                id=str(d.get("id") or f"SYNTAX-ERROR-{language.upper()}"),
                severity="CRITICAL",
                category=str(d.get("category") or "SYNTAX_ERROR"),
                start_line=max(1, int(d.get("start_line") or 1)),
                start_col=max(1, int(d.get("start_col") or 1)),
                end_line=max(1, int(d.get("end_line") or 1)),
                end_col=max(1, int(d.get("end_col") or 1)),
                message=str(d.get("message") or "Syntax error")[:300],
                file_path=filename,
                parser_id=str(payload.get("parser_id") or default_parser_id),
                source_digest=expected_digest,
            )
        )

    typed_status: Literal[
        "SUCCESS", "SYNTAX_ERROR", "UNAVAILABLE", "UNSUPPORTED", "TIMEOUT", "CRASHED", "INVALID_RESULT"
    ]
    if status == "SUCCESS":
        typed_status = "SUCCESS"
    elif status == "SYNTAX_ERROR":
        typed_status = "SYNTAX_ERROR"
    elif status == "UNAVAILABLE":
        typed_status = "UNAVAILABLE"
    elif status == "UNSUPPORTED":
        typed_status = "UNSUPPORTED"
    elif status == "TIMEOUT":
        typed_status = "TIMEOUT"
    elif status == "CRASHED":
        typed_status = "CRASHED"
    else:
        typed_status = "INVALID_RESULT"

    return ParserResult(
        request_id=request_id,
        language=language,
        parser_id=str(payload.get("parser_id") or default_parser_id),
        parser_version=str(payload.get("parser_version") or ""),
        runtime_id=str(payload.get("runtime_id") or default_runtime_id),
        runtime_version=str(payload.get("runtime_sha256") or ""),
        capability=capability,
        status=typed_status,
        source_digest=expected_digest,
        diagnostics=diags,
        structural_summary=dict(payload.get("structural_summary") or {}),
        errors=[str(e) for e in (payload.get("errors") or [])],
    )


def parse_kotlin_psi_isolated(
    code: str,
    filename: str = "Input.kt",
    *,
    request_id: Optional[str] = None,
    timeout_sec: float = 15.0,
) -> ParserResult:
    """Execute Kotlin PSI parsing inside Bubblewrap via UniExec (zero host fallback)."""
    req_id = request_id or f"kt-{uuid.uuid4().hex[:12]}"
    try:
        raw_bytes = code.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        return ParserResult(
            request_id=req_id,
            language="kotlin",
            parser_id="kotlin-psi",
            runtime_id="uniexec-kotlin-psi",
            capability="PSI",
            status="INVALID_RESULT",
            errors=[f"Malformed UTF-8 source: {exc}"],
        )

    digest = hashlib.sha256(raw_bytes).hexdigest()
    if os.environ.get("UNIVERIFY_KOTLINC_BIN") == "":
        return ParserResult(
            request_id=req_id,
            language="kotlin",
            parser_id="kotlin-psi",
            runtime_id="uniexec-kotlin-psi",
            capability="PSI",
            status="UNAVAILABLE",
            source_digest=digest,
            errors=["Kotlin parser disabled via UNIVERIFY_KOTLINC_BIN=''."],
        )

    try:
        from uniexec.parser_sandbox import run_isolated_parser
        from uniexec.trusted_runtime import DEFAULT_KOTLIN_PSI_RUNTIME_DIR
    except ImportError as exc:
        return ParserResult(
            request_id=req_id,
            language="kotlin",
            parser_id="kotlin-psi",
            runtime_id="uniexec-kotlin-psi",
            capability="PSI",
            status="UNAVAILABLE",
            source_digest=digest,
            errors=[f"UNIEXEC_UNAVAILABLE: {exc}"],
        )

    rt_dir = os.environ.get("UNIEXEC_KOTLIN_PSI_RUNTIME_DIR") or str(DEFAULT_KOTLIN_PSI_RUNTIME_DIR)
    java_bin = shutil.which("java") or "/usr/bin/java"
    cmd_args = [
        str(Path(java_bin).resolve()),
        "-Xmx512m",
        "-cp",
        f"{rt_dir}/adapter/kotlin_psi_adapter.jar:{rt_dir}/lib/*",
        "org.uniforge.univerify.psi.KotlinPsiAdapter",
        req_id,
        filename,
        digest,
    ]
    payload = run_isolated_parser(
        runtime_id="uniexec-kotlin-psi",
        runtime_dir=rt_dir,
        command_args=cmd_args,
        source_bytes=raw_bytes,
        expected_request_id=req_id,
        expected_digest=digest,
        timeout_sec=timeout_sec,
    )
    return _payload_to_parser_result(
        payload=payload,
        request_id=req_id,
        language="kotlin",
        filename=filename,
        default_parser_id="kotlin-psi",
        default_runtime_id="uniexec-kotlin-psi",
        capability="PSI",
        expected_digest=digest,
    )


def parse_typescript_ast_isolated(
    code: str,
    filename: str = "input.ts",
    *,
    request_id: Optional[str] = None,
    timeout_sec: float = 10.0,
) -> ParserResult:
    """Execute TypeScript Compiler API (`PARSE_ONLY`) inside Bubblewrap via UniExec."""
    req_id = request_id or f"ts-{uuid.uuid4().hex[:12]}"
    try:
        raw_bytes = code.encode("utf-8", errors="strict")
    except UnicodeEncodeError as exc:
        return ParserResult(
            request_id=req_id,
            language="typescript",
            parser_id="typescript-compiler-api",
            runtime_id="uniexec-typescript-ast",
            capability="AST",
            status="INVALID_RESULT",
            errors=[f"Malformed UTF-8 source: {exc}"],
        )

    digest = hashlib.sha256(raw_bytes).hexdigest()
    try:
        from uniexec.parser_sandbox import run_isolated_parser
        from uniexec.trusted_runtime import DEFAULT_TYPESCRIPT_AST_RUNTIME_DIR
    except ImportError as exc:
        return ParserResult(
            request_id=req_id,
            language="typescript",
            parser_id="typescript-compiler-api",
            runtime_id="uniexec-typescript-ast",
            capability="AST",
            status="UNAVAILABLE",
            source_digest=digest,
            errors=[f"UNIEXEC_UNAVAILABLE: {exc}"],
        )

    node_bin = shutil.which("node") or str(Path.home() / ".local" / "bin" / "node")
    if not Path(node_bin).exists():
        return ParserResult(
            request_id=req_id,
            language="typescript",
            parser_id="typescript-compiler-api",
            runtime_id="uniexec-typescript-ast",
            capability="AST",
            status="UNAVAILABLE",
            source_digest=digest,
            errors=["Node.js runtime unavailable for TypeScript AST parser."],
        )

    node_resolved = Path(node_bin).resolve()
    node_prefix = node_resolved.parent.parent
    rt_dir = os.environ.get("UNIEXEC_TYPESCRIPT_AST_RUNTIME_DIR") or str(DEFAULT_TYPESCRIPT_AST_RUNTIME_DIR)
    cmd_args = [
        str(node_resolved),
        "--max-old-space-size=256",
        f"{rt_dir}/ts_ast_adapter.mjs",
        req_id,
        filename,
        digest,
    ]
    payload = run_isolated_parser(
        runtime_id="uniexec-typescript-ast",
        runtime_dir=rt_dir,
        command_args=cmd_args,
        source_bytes=raw_bytes,
        expected_request_id=req_id,
        expected_digest=digest,
        timeout_sec=timeout_sec,
        extra_ro_binds=(node_prefix,),
    )
    return _payload_to_parser_result(
        payload=payload,
        request_id=req_id,
        language="typescript",
        filename=filename,
        default_parser_id="typescript-compiler-api",
        default_runtime_id="uniexec-typescript-ast",
        capability="AST",
        expected_digest=digest,
    )
