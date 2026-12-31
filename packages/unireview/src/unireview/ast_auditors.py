"""Deterministic AST, lexical, and systems-language auditors for UniReview."""

from __future__ import annotations

import ast
from collections import defaultdict
import io
from pathlib import Path
import re
import tokenize
from typing import Any, Dict, List, Optional, Set, Tuple

from univerify.invariants import strip_code_comments

from unireview.models import UniReviewFinding, clamp_score

_BOUNDARY_AXIOM_PATTERNS = (
    ("UNSAFE_BLOCK", "unsafe {"),
    ("EXTERN_FFI", "extern "),
    ("CTYPES_FFI", "ctypes."),
    ("SUBPROCESS_EXEC", "subprocess."),
    ("SHELL_EXEC", "shell=True"),
    ("DYNAMIC_EVAL", "eval("),
)


def extract_boundary_axioms(rel_path: str, code_text: str) -> List[Dict[str, Any]]:
    """Extract unverified FFI/process/unsafe boundary assumptions (Rattle .verdict.axioms style)."""
    axioms: List[Dict[str, Any]] = []
    for idx, line in enumerate(code_text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith(("#", "//", "--")):
            continue
        for kind, token in _BOUNDARY_AXIOM_PATTERNS:
            if token in stripped:
                axioms.append({"file": rel_path, "line": idx, "kind": kind, "snippet": stripped[:100]})
    return axioms


def max_nesting_depth(node: ast.AST, depth: int = 0) -> int:
    """Compute maximum control-flow nesting depth within an AST node."""
    branch_types = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With, ast.AsyncWith)
    cur = depth + 1 if isinstance(node, branch_types) else depth
    best = cur
    for child in ast.iter_child_nodes(node):
        best = max(best, max_nesting_depth(child, cur))
    return best


def _check_fn_metrics(
    fn: ast.FunctionDef | ast.AsyncFunctionDef,
    rel_path: str,
    deductions: Dict[str, float],
    findings: List[UniReviewFinding],
) -> Tuple[int, int]:
    fn_len = (getattr(fn, "end_lineno", fn.lineno) - fn.lineno) + 1
    nesting = max_nesting_depth(fn)
    if fn_len > 80:
        deductions["architecture_design"] += 2.0
        deductions["maintainability_readability"] += 1.5
        findings.append(
            UniReviewFinding(
                rule_id="UR-ARCH-001",
                dimension="architecture_design",
                severity="MEDIUM",
                file_path=rel_path,
                line=fn.lineno,
                message=f"Function '{fn.name}' is {fn_len} lines (>80).",
                remediation_hint=f"Split '{fn.name}' into smaller single-purpose helpers.",
                source="unireview-ast",
            )
        )
    if nesting > 4:
        deductions["maintainability_readability"] += 1.5
        deductions["architecture_design"] += 1.0
        findings.append(
            UniReviewFinding(
                rule_id="UR-MAINT-001",
                dimension="maintainability_readability",
                severity="MEDIUM",
                file_path=rel_path,
                line=fn.lineno,
                message=f"Function '{fn.name}' has nesting depth {nesting} (>4).",
                remediation_hint="Use early returns to flatten control flow.",
                source="unireview-ast",
            )
        )
    missing_doc = 0
    missing_type = 0
    if not fn.name.startswith("_"):
        if not ast.get_docstring(fn):
            missing_doc = 1
        non_self = [a for a in fn.args.args if a.arg not in ("self", "cls")]
        if (non_self and any(a.annotation is None for a in non_self)) or fn.returns is None:
            missing_type = 1
    return missing_doc, missing_type


def _check_error_and_stub_nodes(
    tree: ast.AST,
    rel_path: str,
    deductions: Dict[str, float],
    findings: List[UniReviewFinding],
) -> None:
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler):
            is_bare = node.type is None
            is_silent_pass = len(node.body) == 1 and isinstance(node.body[0], ast.Pass)
            if is_bare or is_silent_pass:
                deductions["reliability_error_handling"] += 5.0
                findings.append(
                    UniReviewFinding(
                        rule_id="UR-REL-001",
                        dimension="reliability_error_handling",
                        severity="HIGH",
                        file_path=rel_path,
                        line=node.lineno,
                        message="Bare except or silent 'except: pass' hides failures.",
                        remediation_hint="Catch specific exception types and handle or propagate explicitly.",
                        source="unireview-ast",
                    )
                )
        if isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call):
            if isinstance(node.exc.func, ast.Name) and node.exc.func.id == "NotImplementedError":
                deductions["correctness_logic"] += 3.0
                findings.append(
                    UniReviewFinding(
                        rule_id="UR-STUB-001",
                        dimension="correctness_logic",
                        severity="HIGH",
                        file_path=rel_path,
                        line=node.lineno,
                        message="NotImplementedError stub detected.",
                        remediation_hint="Implement authentic domain logic or remove stub.",
                        source="unireview-ast",
                    )
                )


def inspect_python_ast(
    code_text: str, rel_path: str
) -> Tuple[Dict[str, float], List[UniReviewFinding], List[str], bool]:
    """Compute deterministic AST metrics and findings for Python files."""
    deductions: Dict[str, float] = defaultdict(float)
    findings: List[UniReviewFinding] = []
    try:
        tree = ast.parse(code_text)
    except SyntaxError as exc:
        findings.append(
            UniReviewFinding(
                rule_id="UR-SYNTAX-001",
                dimension="correctness_logic",
                severity="CRITICAL",
                file_path=rel_path,
                line=exc.lineno,
                message=f"Python syntax error: {exc.msg}",
                remediation_hint="Fix syntax error before quality scoring.",
                source="unireview-ast",
            )
        )
        return {"correctness_logic": 9.0}, findings, ["Fix syntax error first."], False

    if not ast.get_docstring(tree):
        deductions["documentation_contracts"] += 1.5
        findings.append(
            UniReviewFinding(
                rule_id="UR-DOC-001",
                dimension="documentation_contracts",
                severity="LOW",
                file_path=rel_path,
                line=1,
                message="Missing module-level docstring.",
                remediation_hint="Add a concise module docstring.",
                source="unireview-ast",
            )
        )

    funcs = [n for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    classes = [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)]
    missing_pub_docs = sum(1 for c in classes if not c.name.startswith("_") and not ast.get_docstring(c))
    missing_type_hints = 0
    for fn in funcs:
        d_cnt, t_cnt = _check_fn_metrics(fn, rel_path, deductions, findings)
        missing_pub_docs += d_cnt
        missing_type_hints += t_cnt

    if missing_pub_docs:
        deductions["documentation_contracts"] += min(4.0, missing_pub_docs * 0.8)
    if missing_type_hints:
        deductions["type_safety_standards"] += min(5.0, missing_type_hints * 1.2)
        findings.append(
            UniReviewFinding(
                rule_id="UR-TYPE-001",
                dimension="type_safety_standards",
                severity="LOW",
                file_path=rel_path,
                line=1,
                message=f"{missing_type_hints} public function(s) lack complete type annotations.",
                remediation_hint="Add explicit parameter and return type annotations.",
                source="unireview-ast",
            )
        )

    _check_error_and_stub_nodes(tree, rel_path, deductions, findings)
    hints = list(dict.fromkeys(f.remediation_hint for f in findings if f.remediation_hint))
    return dict(deductions), findings, hints, True


_KOTLIN_FLOAT_MONEY_RE = re.compile(
    r"\b(?:val|var)\s+\w*(?:paise|price|amount|total|gst|tax|balance|revenue|discount|mrp|cost|paid|due)\w*\s*:\s*(?:Double|Float)\b"
)
_KOTLIN_HARDCODED_COLOR_RE = re.compile(r"\bColor\s*\(\s*0x[0-9A-Fa-f]{6,8}\s*\)")
_KOTLIN_LAUNCHED_SESSION_RE = re.compile(r"\bLaunchedEffect\s*\(\s*activeSession\s*\)")
_KOTLIN_FAILOPEN_RE = re.compile(
    r"\b(?:val|var)\s+(?:can[A-Z]\w*|allow[A-Z]\w*|has\w*Permission\w*|is(?:Allowed|Authorized|Permitted|Admin|Owner)\w*|\w*(?:Permission|Capability)\w*)\s*(?::\s*Boolean\b)?\s*=\s*true\b"
)
_KOTLIN_PARAM_FAILOPEN_RE = re.compile(
    r"\b(?:can[A-Z]\w*|allow[A-Z]\w*|has\w*Permission\w*|is(?:Allowed|Authorized|Permitted|Admin|Owner)\w*|\w*(?:Permission|Capability)\w*)\s*:\s*Boolean\s*=\s*true\b"
)
_KOTLIN_ACTOR_FALLBACK_RE = re.compile(r'(?:\?:|=)\s*"(?:OWNER-01|ADMIN-01|SYSTEM)"')
_KOTLIN_SENSITIVE_INTENT_RE = re.compile(
    r"\b(?:OpenEdit\w*|Delete\w*|Void\w*|openEdit\w*|delete[A-Z]\w*|void[A-Z]\w*|on(?:OpenEdit|Delete|Void)\w*)\b"
)
_KOTLIN_GUARD_RE = re.compile(
    r"\b(?:requirePermission|checkPermission|hasPermission|canEdit|canDelete|canVoid|isAuthorized|authorize|guardPermission|PermissionGuard|RoleGuard|AuthGuard|verifyRole|assertCan|currentActor|rbac)\b",
    re.IGNORECASE,
)
_KOTLIN_PERM_ENUM_RE = re.compile(r"\benum\s+class\s+(\w*Permission\w*)\s*(?:\([^)]*\))?\s*\{")


def _is_excluded_kotlin_test(rel_path: str) -> bool:
    norm = rel_path.replace("\\", "/").lower()
    return (
        "/src/test/" in f"/{norm}"
        or "/src/androidtest/" in f"/{norm}"
        or "/tests/" in f"/{norm}"
        or norm.startswith("tests/")
    )


def _preview_line_numbers(lines: List[str]) -> Set[int]:
    """Return 1-based line numbers belonging to @Preview-annotated functions."""
    preview_lines: Set[int] = set()
    pending_preview = False
    in_preview_fn = False
    brace_depth = 0
    saw_open_brace = False
    for idx, line in enumerate(lines, start=1):
        s = line.strip()
        if not in_preview_fn:
            if re.search(r"@Preview\b", s):
                pending_preview = True
                preview_lines.add(idx)
                continue
            if pending_preview:
                preview_lines.add(idx)
                if re.search(r"\bfun\b", s):
                    in_preview_fn = True
                    brace_depth = line.count("{") - line.count("}")
                    saw_open_brace = "{" in line
                    if saw_open_brace and brace_depth <= 0:
                        in_preview_fn = False
                        pending_preview = False
                elif s and not s.startswith("@"):
                    pending_preview = False
        else:
            preview_lines.add(idx)
            if "{" in line:
                saw_open_brace = True
            brace_depth += line.count("{") - line.count("}")
            if saw_open_brace and brace_depth <= 0:
                in_preview_fn = False
                pending_preview = False
    return preview_lines


def _extract_kotlin_functions(lines: List[str]) -> Dict[str, Tuple[int, str]]:
    """Extract top-level/member Kotlin function bodies keyed by function name."""
    funcs: Dict[str, Tuple[int, str]] = {}
    i = 0
    n = len(lines)
    while i < n:
        m = re.search(r"\bfun\s+([A-Za-z_]\w*)\s*\(", lines[i])
        if not m:
            i += 1
            continue
        fn_name = m.group(1)
        start_line = i + 1
        buf: List[str] = []
        depth = 0
        saw_brace = False
        j = i
        while j < n:
            buf.append(lines[j])
            if "{" in lines[j]:
                saw_brace = True
            depth += lines[j].count("{") - lines[j].count("}")
            if saw_brace and depth <= 0:
                break
            if not saw_brace and "=" in lines[j] and j > i:
                break
            j += 1
        funcs[fn_name] = (start_line, "\n".join(buf))
        i = j + 1
    return funcs


def _has_one_hop_guard(
    block_text: str,
    local_funcs: Dict[str, Tuple[int, str]],
    file_text: str,
    repo_files: Optional[Dict[str, str]],
) -> bool:
    """Check if block_text or a 1-hop helper/UseCase/ViewModel call has an authorization guard."""
    sanitized_block = _KOTLIN_PARAM_FAILOPEN_RE.sub("", _KOTLIN_FAILOPEN_RE.sub("", block_text))
    if _KOTLIN_GUARD_RE.search(sanitized_block):
        return True
    called_names = set(re.findall(r"\b([a-zA-Z_]\w*)\s*\(", block_text))
    for cname in called_names:
        if cname in local_funcs:
            sanitized_local = _KOTLIN_PARAM_FAILOPEN_RE.sub("", _KOTLIN_FAILOPEN_RE.sub("", local_funcs[cname][1]))
            if _KOTLIN_GUARD_RE.search(sanitized_local):
                return True
    if repo_files:
        # Check 1-hop referenced UseCase / Helper / ViewModel / Guard files
        type_refs = set(re.findall(r"\b([A-Z]\w*(?:UseCase|Helper|Guard|ViewModel))\b", file_text))
        method_calls = set(re.findall(r"\b([a-z_]\w*)\.([a-zA-Z_]\w*)\s*\(", block_text))
        for ref_path, ref_text in repo_files.items():
            ref_stem = Path(ref_path).stem
            if ref_stem in type_refs or any(
                call_name == ref_stem or call_name.lower() in ref_stem.lower() for call_name in called_names
            ) or any(obj.lower() in ref_stem.lower() for obj, _ in method_calls):
                sanitized_ref = _KOTLIN_PARAM_FAILOPEN_RE.sub("", _KOTLIN_FAILOPEN_RE.sub("", ref_text))
                if _KOTLIN_GUARD_RE.search(sanitized_ref):
                    return True
    return False


def scan_wiring_and_stub_markers(raw: str, stripped: str, rel_path: str) -> List[UniReviewFinding]:
    """Detect WIRE-001, WIRE-002, and STUB-002 markers (migrated from QualityReviewEngine)."""
    findings: List[UniReviewFinding] = []
    if "/presentation/" in f"/{rel_path}" or rel_path.endswith(".kt"):
        if re.search(r"\bon[A-Z][A-Za-z0-9_]*Click\s*=\s*\{\s*\}", stripped):
            findings.append(
                UniReviewFinding(
                    rule_id="WIRE-001",
                    dimension="correctness_logic",
                    severity="MEDIUM",
                    file_path=rel_path,
                    line=1,
                    message="Empty UI click handler (= {}) detected; wire real action or remove dead button.",
                    remediation_hint="Wire real action handler or remove dead UI button.",
                    source="unireview-ast",
                )
            )
        if re.search(r"\b(?:transactions|parties|items|workspaces)\s*=\s*emptyList\(\)", stripped):
            findings.append(
                UniReviewFinding(
                    rule_id="WIRE-002",
                    dimension="correctness_logic",
                    severity="HIGH",
                    file_path=rel_path,
                    line=1,
                    message="Hardcoded emptyList() passed to UI/export call; wire real data flow.",
                    remediation_hint="Wire real data flow instead of hardcoded emptyList().",
                    source="unireview-ast",
                )
            )
    if "Bridge point for " in raw or re.search(r"\bTODO\b", raw):
        findings.append(
            UniReviewFinding(
                rule_id="STUB-002",
                dimension="maintainability_readability",
                severity="LOW",
                file_path=rel_path,
                line=1,
                message="Unfinished bridge/TODO marker detected in production code.",
                remediation_hint="Complete bridge implementation or remove stale TODO.",
                source="unireview-ast",
            )
        )
    return findings


def detect_unwired_permissions(code_files: List[Path], root: Path) -> List[UniReviewFinding]:
    """Detect declared Permission enum entries never referenced or iterated via entries/values()/enumValues."""
    kt_texts: Dict[str, str] = {}
    for f in code_files:
        if f.suffix.lower() != ".kt":
            continue
        rel = str(f.relative_to(root)).replace("\\", "/")
        if _is_excluded_kotlin_test(rel):
            continue
        kt_texts[rel] = strip_code_comments(f.read_text(encoding="utf-8", errors="ignore"), ext=".kt")

    findings: List[UniReviewFinding] = []
    for rel, text in kt_texts.items():
        lines = text.splitlines()
        for match in _KOTLIN_PERM_ENUM_RE.finditer(text):
            enum_name = match.group(1)
            start_pos = match.end()
            # Check if enum is iterated dynamically anywhere in production Kotlin files
            iter_re = re.compile(
                rf"\b(?:{re.escape(enum_name)}\.(?:entries|values\s*\(\s*\))|enumValues\s*<\s*{re.escape(enum_name)}\s*>)"
            )
            if any(iter_re.search(t) for t in kt_texts.values()):
                continue
            # Extract enum entries up to ';' or '}' or 'companion' or 'fun '
            body_slice = text[start_pos:]
            entries: List[Tuple[str, int]] = []
            base_line = text[:start_pos].count("\n") + 1
            for offset_line, raw_line in enumerate(body_slice.splitlines()):
                s = raw_line.strip()
                if s.startswith(("}", ";", "companion ", "fun ", "override ", "val ", "var ")):
                    break
                for part in s.split(","):
                    token = part.strip().split("(")[0].split(";")[0].strip()
                    if re.fullmatch(r"[A-Z][A-Z0-9_]+", token):
                        entries.append((token, base_line + offset_line))
                if ";" in raw_line or "}" in raw_line:
                    break

            for entry, entry_line in entries:
                entry_re = re.compile(rf"\b{re.escape(entry)}\b")
                used_elsewhere = False
                for other_rel, other_text in kt_texts.items():
                    if other_rel == rel:
                        # Check outside the enum declaration line itself
                        other_lines = [
                            ln for idx, ln in enumerate(other_text.splitlines(), start=1) if idx != entry_line
                        ]
                        if any(entry_re.search(ln) for ln in other_lines):
                            used_elsewhere = True
                            break
                    elif entry_re.search(other_text):
                        used_elsewhere = True
                        break
                if not used_elsewhere:
                    findings.append(
                        UniReviewFinding(
                            rule_id="UR-WIRE-PERM-001",
                            dimension="security",
                            severity="MEDIUM",
                            file_path=rel,
                            line=entry_line,
                            message=(
                                f"Permission enum entry '{entry}' in '{enum_name}' is never wired in production code."
                            ),
                            remediation_hint=f"Wire '{enum_name}.{entry}' into a permission check or remove dead permission.",
                            source="unireview-ast",
                        )
                    )
    return findings


def inspect_kotlin_source(
    code_text: str, rel_path: str, *, repo_files: Optional[Dict[str, str]] = None
) -> Tuple[Dict[str, float], List[UniReviewFinding], List[str]]:
    """Deterministic static audit for Kotlin / Jetpack Compose / Android files."""
    deductions: Dict[str, float] = defaultdict(float)
    findings: List[UniReviewFinding] = []
    stripped = strip_code_comments(code_text, ext=".kt")
    lines = stripped.splitlines()
    rel_lower = rel_path.lower()
    is_excluded_test = _is_excluded_kotlin_test(rel_path)
    preview_lines = _preview_line_numbers(lines)
    is_theme_or_invoice = any(tok in rel_lower for tok in ("theme", "color", "invoice", "receipt", "test"))

    bang_bang_lines: List[int] = []
    for idx, line in enumerate(lines, start=1):
        if not is_excluded_test and idx not in preview_lines:
            if _KOTLIN_FAILOPEN_RE.search(line) or _KOTLIN_PARAM_FAILOPEN_RE.search(line):
                deductions["security"] += 3.0
                findings.append(
                    UniReviewFinding(
                        rule_id="UR-SEC-FAILOPEN-001",
                        dimension="security",
                        severity="HIGH",
                        file_path=rel_path,
                        line=idx,
                        message="Permission/capability boolean defaults to 'true' (fail-open security posture).",
                        remediation_hint="Default permission/capability flags to false and grant explicitly.",
                        source="unireview-ast",
                    )
                )
            if _KOTLIN_ACTOR_FALLBACK_RE.search(line):
                deductions["security"] += 3.0
                findings.append(
                    UniReviewFinding(
                        rule_id="UR-SEC-ACTOR-001",
                        dimension="security",
                        severity="HIGH",
                        file_path=rel_path,
                        line=idx,
                        message="Hardcoded fallback actor ('OWNER-01'/'ADMIN-01'/'SYSTEM') bypasses authentication.",
                        remediation_hint="Require authenticated actor identity and fail closed when absent.",
                        source="unireview-ast",
                    )
                )
        if _KOTLIN_FLOAT_MONEY_RE.search(line):
            deductions["correctness_logic"] += 3.0
            deductions["type_safety_standards"] += 2.5
            findings.append(
                UniReviewFinding(
                    rule_id="LAW-ACC-001",
                    dimension="correctness_logic",
                    severity="HIGH",
                    file_path=rel_path,
                    line=idx,
                    message="Floating-point type (Float/Double) used for monetary/financial field.",
                    remediation_hint="Use integer paise (Long) or Money value class per Law ACC-001.",
                    source="unireview-ast",
                )
            )
        if not is_theme_or_invoice and _KOTLIN_HARDCODED_COLOR_RE.search(line):
            deductions["maintainability_readability"] += 0.6
            findings.append(
                UniReviewFinding(
                    rule_id="UR-COMPOSE-001",
                    dimension="maintainability_readability",
                    severity="MEDIUM",
                    file_path=rel_path,
                    line=idx,
                    message="Hardcoded Color(0x...) literal outside theme/invoice modules.",
                    remediation_hint="Consume MaterialTheme.colorScheme or project semantic theme tokens.",
                    source="unireview-ast",
                )
            )
        if _KOTLIN_LAUNCHED_SESSION_RE.search(line) and "activeStoreId" in stripped and "startLive" in stripped:
            deductions["correctness_logic"] += 1.5
            findings.append(
                UniReviewFinding(
                    rule_id="UR-SYNC-001",
                    dimension="correctness_logic",
                    severity="MEDIUM",
                    file_path=rel_path,
                    line=idx,
                    message="LaunchedEffect(activeSession) starts live listeners without keying on activeStoreId.",
                    remediation_hint="Key LaunchedEffect on both (activeSession, activeStoreId) so shop switches restart listeners.",
                    source="unireview-ast",
                )
            )
        if "!!" in line and not line.strip().startswith("//"):
            bang_bang_lines.append(idx)

    if len(bang_bang_lines) > 3:
        deductions["reliability_error_handling"] += min(2.0, (len(bang_bang_lines) - 3) * 0.5)
        findings.append(
            UniReviewFinding(
                rule_id="UR-KT-001",
                dimension="reliability_error_handling",
                severity="LOW",
                file_path=rel_path,
                line=bang_bang_lines[0],
                message=f"{len(bang_bang_lines)} non-null assertion(s) (!!) detected in Kotlin source.",
                remediation_hint="Prefer safe-call (?.), ?: fallback, or requireNotNull(...) with context.",
                source="unireview-ast",
            )
        )

    is_compose_ui = "@Composable" in stripped and "test" not in rel_lower
    is_screen_or_modal = any(rel_lower.endswith(sfx) for sfx in ("screen.kt", "modal.kt", "sheet.kt"))
    if is_compose_ui and is_screen_or_modal:
        has_insets = any(
            tok in stripped
            for tok in (
                "WindowInsets",
                "statusBarsPadding",
                "navigationBarsPadding",
                "imePadding",
                "safeDrawingPadding",
                "systemBarsPadding",
                "Scaffold(",
            )
        )
        if not has_insets:
            deductions["architecture_design"] += 0.6
            findings.append(
                UniReviewFinding(
                    rule_id="UR-KT-002",
                    dimension="architecture_design",
                    severity="MEDIUM",
                    file_path=rel_path,
                    line=1,
                    message="Compose Screen/Modal/Sheet lacks WindowInsets or Scaffold inset padding.",
                    remediation_hint="Apply statusBarsPadding()/navigationBarsPadding()/imePadding() or WindowInsets.",
                    source="unireview-ast",
                )
            )
    if is_compose_ui and rel_lower.endswith("screen.kt"):
        has_adaptive = any(
            tok in stripped
            for tok in ("WindowSizeClass", "BoxWithConstraints", "LocalConfiguration", "Adaptive", "adaptive")
        )
        if not has_adaptive:
            deductions["architecture_design"] += 0.3
            findings.append(
                UniReviewFinding(
                    rule_id="UR-KT-004",
                    dimension="architecture_design",
                    severity="LOW",
                    file_path=rel_path,
                    line=1,
                    message="Compose Screen lacks WindowSizeClass/BoxWithConstraints/adaptive layout handling.",
                    remediation_hint="Use WindowSizeClass, BoxWithConstraints, or ui/adaptive helpers for multi-screen widths.",
                    source="unireview-ast",
                )
            )
    if is_compose_ui and re.search(r"\bRow\s*[({]", stripped) and re.search(r"\bText\s*\(", stripped):
        has_row_safety = any(tok in stripped for tok in (".weight(", "maxLines", "TextOverflow.Ellipsis"))
        if not has_row_safety:
            deductions["maintainability_readability"] += 0.3
            findings.append(
                UniReviewFinding(
                    rule_id="UR-KT-003",
                    dimension="maintainability_readability",
                    severity="LOW",
                    file_path=rel_path,
                    line=1,
                    message="Compose Row with Text lacks Modifier.weight(1f), maxLines, or TextOverflow.Ellipsis.",
                    remediation_hint="Use Modifier.weight(1f), maxLines, and TextOverflow.Ellipsis to prevent 360dp wrapping/clipping.",
                    source="unireview-ast",
                )
            )

    if not is_excluded_test and any(rel_lower.endswith(sfx) for sfx in ("screen.kt", "viewmodel.kt", "usecase.kt")):
        local_funcs = _extract_kotlin_functions(lines)
        non_preview_text = "\n".join(ln for idx, ln in enumerate(lines, start=1) if idx not in preview_lines)
        for idx, line in enumerate(lines, start=1):
            if idx in preview_lines:
                continue
            m_intent = _KOTLIN_SENSITIVE_INTENT_RE.search(line)
            if not m_intent:
                continue
            # Determine enclosing function body if available, else check non-preview file text
            enclosing_body = non_preview_text
            for _fn_name, (fn_start, fn_body) in local_funcs.items():
                fn_end = fn_start + fn_body.count("\n")
                if fn_start <= idx <= fn_end:
                    enclosing_body = fn_body
                    break
            if not _has_one_hop_guard(enclosing_body, local_funcs, non_preview_text, repo_files):
                deductions["security"] += 2.5
                findings.append(
                    UniReviewFinding(
                        rule_id="UR-SEC-INTENT-001",
                        dimension="security",
                        severity="HIGH",
                        file_path=rel_path,
                        line=idx,
                        message=f"Sensitive action/intent '{m_intent.group(0)}' lacks an authorization guard in scope or 1-hop helper.",
                        remediation_hint="Enforce a permission guard before dispatching or executing OpenEdit/Delete/Void.",
                        source="unireview-ast",
                    )
                )
                break

    hints = list(dict.fromkeys(f.remediation_hint for f in findings if f.remediation_hint))
    return dict(deductions), findings, hints


_SUPPRESSION_MARKERS = (
    ("@" + "Suppress(", False),
    ("@" + "SuppressLint(", False),
    ("# type:" + " ignore", True),
    ("@" + "ts-ignore", True),
    ("eslint" + "-disable", True),
)


def _scan_python_tokens(code_text: str) -> Optional[Tuple[List[Tuple[str, int]], List[Tuple[str, int]]]]:
    """Tokenize Python source into (comments, non-string code tokens) with line numbers."""
    comments: List[Tuple[str, int]] = []
    code_tokens: List[Tuple[str, int]] = []
    skip_types = {
        tokenize.STRING,
        tokenize.COMMENT,
        tokenize.NL,
        tokenize.NEWLINE,
        tokenize.INDENT,
        tokenize.DEDENT,
        tokenize.ENCODING,
        tokenize.ENDMARKER,
    }
    try:
        for tok in tokenize.generate_tokens(io.StringIO(code_text).readline):
            if tok.type == tokenize.COMMENT:
                comments.append((tok.string, tok.start[0]))
            elif tok.type not in skip_types and tok.string:
                code_tokens.append((tok.string, tok.start[0]))
    except (tokenize.TokenError, IndentationError):
        return None
    return comments, code_tokens


def _find_python_shortcut_line(
    marker: str, check_raw: bool, comments: List[Tuple[str, int]], code_tokens: List[Tuple[str, int]]
) -> Optional[int]:
    """Return the first line where a suppression marker appears outside Python string literals."""
    for text, line_no in comments:
        if marker in text:
            return line_no
    if not check_raw:
        for text, line_no in code_tokens:
            if marker in text:
                return line_no
    return None


def collect_shortcut_findings(
    code_text: str, ext: str, rel_path: str, dims: Dict[str, float], findings: List[UniReviewFinding]
) -> bool:
    """Detect forbidden suppression shortcuts (LAW-000) across supported languages."""
    py_tokens = _scan_python_tokens(code_text) if ext == ".py" else None
    stripped = strip_code_comments(code_text, ext=ext) if py_tokens is None else ""
    found = False
    for marker, check_raw in _SUPPRESSION_MARKERS:
        match_line: Optional[int] = None
        if py_tokens is not None:
            comments, code_tokens = py_tokens
            match_line = _find_python_shortcut_line(marker, check_raw, comments, code_tokens)
        else:
            haystack = code_text if check_raw else stripped
            if marker in haystack:
                match_line = 1
        if match_line is not None:
            found = True
            dims["type_safety_standards"] = clamp_score(dims["type_safety_standards"] - 4.0)
            dims["security"] = clamp_score(dims["security"] - 2.0)
            findings.append(
                UniReviewFinding(
                    rule_id="LAW-000",
                    dimension="type_safety_standards",
                    severity="CRITICAL",
                    file_path=rel_path,
                    line=match_line,
                    message=f"Forbidden suppression shortcut '{marker}' detected.",
                    remediation_hint=f"Remove '{marker}' and fix underlying issue.",
                    source="univerify",
                )
            )
    return found


def inspect_systems_or_proof_source(
    code_text: str, ext: str, rel_path: str
) -> Tuple[Dict[str, float], List[UniReviewFinding], List[str]]:
    """Structural & safety checks for Rust (.rs), Rattle (.rt), and AnTT (.antt) files."""
    deductions: Dict[str, float] = {}
    findings: List[UniReviewFinding] = []
    hints: List[str] = []
    lines = code_text.splitlines()
    for idx, line in enumerate(lines, start=1):
        s = line.strip()
        if not s or s.startswith(("//", "--")):
            continue
        if ext in {".rs", ".rt"} and ".unwrap()" in s:
            deductions["reliability_error_handling"] = deductions.get("reliability_error_handling", 0.0) + 0.5
            findings.append(
                UniReviewFinding(
                    rule_id="SYS-UNWRAP-001",
                    dimension="reliability_error_handling",
                    severity="MEDIUM",
                    file_path=rel_path,
                    line=idx,
                    message="Unchecked .unwrap() can panic at runtime; propagate Result or prove invariant.",
                )
            )
            hints.append("Replace .unwrap() with ? propagation or proven preconditions.")
        if ext in {".rt", ".antt"} and ("unproved" in s or "proved = False" in s):
            deductions["correctness_logic"] = deductions.get("correctness_logic", 0.0) + 2.0
            findings.append(
                UniReviewFinding(
                    rule_id="PROOF-HOLE-001",
                    dimension="correctness_logic",
                    severity="HIGH",
                    file_path=rel_path,
                    line=idx,
                    message="Unproved/hole marker weakens formal verification verdict.",
                )
            )
    if ext in {".rs", ".rt"} and code_text.count("{") != code_text.count("}"):
        deductions["correctness_logic"] = deductions.get("correctness_logic", 0.0) + 2.5
        findings.append(
            UniReviewFinding(
                rule_id="SYS-BRACE-001",
                dimension="correctness_logic",
                severity="HIGH",
                file_path=rel_path,
                message="Unbalanced curly braces in systems source.",
            )
        )
    return deductions, findings, hints


def _parse_typescript_tree_sitter(
    code_text: str, rel_path: str
) -> Tuple[bool, str, List[Any]]:
    """Parse .ts/.tsx using tree-sitter-typescript when installed."""
    try:
        import importlib

        ts = importlib.import_module("tree_sitter")
        tst = importlib.import_module("tree_sitter_typescript")
        from univerify.analysis.models import StaticFinding
    except ImportError:
        return False, "UNAVAILABLE: tsc/tree-sitter-ts not installed", []

    lang_fn = tst.language_tsx if rel_path.lower().endswith(".tsx") else tst.language_typescript
    parser = ts.Parser(ts.Language(lang_fn()))
    tree = parser.parse(code_text.encode("utf-8", errors="replace"))
    findings: List[Any] = []
    stack = [tree.root_node]
    while stack:
        node = stack.pop()
        if node.type == "ERROR" or node.is_missing:
            line = int(node.start_point[0]) + 1
            findings.append(
                StaticFinding(
                    rule_id="SYNTAX-ERROR-TS",
                    rule_name="SYNTAX-ERROR-TS",
                    severity="CRITICAL",
                    file_path=rel_path,
                    line_start=line,
                    line_end=int(node.end_point[0]) + 1,
                    language="typescript",
                    evidence=f"TypeScript syntax error near '{node.type}' at line {line}",
                    confidence=1.0,
                    analysis_layer="PARSER",
                    status="SYNTAX_ERROR",
                )
            )
            if len(findings) >= 10:
                break
        stack.extend(reversed(node.children))
    return True, "tree-sitter-typescript", findings


def inspect_polyglot_ast(
    code_text: str, ext: str, rel_path: str
) -> Tuple[Dict[str, float], List[UniReviewFinding], List[str], Dict[str, Any]]:
    """Inspect .js/.ts/.go/.cpp/.kt using host-matched real parsers; honest UNAVAILABLE when absent."""
    from univerify.analysis.parsers import (
        parse_cpp_syntax,
        parse_go_syntax,
        parse_javascript_syntax,
        parse_kotlin_syntax,
    )
    from uniwatch.parsers import validate_delimiter_balance

    deductions: Dict[str, float] = {}
    findings: List[UniReviewFinding] = []
    hints: List[str] = []
    cap: Dict[str, Any] = {"parser_available": False, "status": "UNAVAILABLE", "engine": "lexical"}

    ext_l = ext.lower()
    if ext_l in {".js", ".mjs", ".cjs"}:
        avail, eng, pfindings = parse_javascript_syntax(code_text, rel_path)
        cap = {"parser_available": avail, "status": "OK" if avail else "UNAVAILABLE", "engine": eng}
    elif ext_l in {".ts", ".tsx", ".mts", ".cts"}:
        avail, eng, pfindings = _parse_typescript_tree_sitter(code_text, rel_path)
        cap = {"parser_available": avail, "status": "OK" if avail else "UNAVAILABLE", "engine": eng}
    elif ext_l == ".go":
        avail, eng, pfindings = parse_go_syntax(code_text, rel_path)
        cap = {"parser_available": avail, "status": "OK" if avail else "UNAVAILABLE", "engine": eng}
    elif ext_l in {".kt", ".kts"}:
        avail, eng, pfindings = parse_kotlin_syntax(code_text, rel_path)
        cap = {"parser_available": avail, "status": "OK" if avail else "UNAVAILABLE", "engine": eng}
    elif ext_l in {".cpp", ".cc", ".cxx", ".hpp", ".h"}:
        avail, eng, pfindings = parse_cpp_syntax(code_text, rel_path)
        cap = {"parser_available": avail, "status": "OK" if avail else "UNAVAILABLE", "engine": eng}
    else:
        avail, eng, pfindings = False, "UNAVAILABLE: unsupported language extension", []
        cap = {"parser_available": False, "status": "UNAVAILABLE", "engine": eng}

    for pf in pfindings:
        deductions["correctness_logic"] = deductions.get("correctness_logic", 0.0) + 3.0
        findings.append(
            UniReviewFinding(
                rule_id=pf.rule_id,
                dimension="correctness_logic",
                severity="CRITICAL",
                file_path=rel_path,
                line=pf.line_start,
                message=pf.evidence,
                source="unireview-polyglot",
            )
        )

    ok_delim, delim_err = validate_delimiter_balance(code_text, filename=rel_path)
    if not ok_delim and delim_err:
        deductions["correctness_logic"] = deductions.get("correctness_logic", 0.0) + 2.0
        findings.append(
            UniReviewFinding(
                rule_id="POLY-DELIM-001",
                dimension="correctness_logic",
                severity="HIGH",
                file_path=rel_path,
                message=delim_err,
                source="unireview-polyglot",
            )
        )
    return deductions, findings, hints, cap


__all__ = [
    "collect_shortcut_findings",
    "detect_unwired_permissions",
    "extract_boundary_axioms",
    "inspect_kotlin_source",
    "inspect_polyglot_ast",
    "inspect_python_ast",
    "inspect_systems_or_proof_source",
    "max_nesting_depth",
    "scan_wiring_and_stub_markers",
]
