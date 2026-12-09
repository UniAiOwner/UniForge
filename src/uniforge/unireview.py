"""
UniReview — UniForge Code Intelligence & Quality Review Engine (UR-01..UR-03).

Measures engineering quality (1.0-10.0) across 10 weighted dimensions using
deterministic signals from UniVerify (LayeredStaticAnalyzer + DeterministicArtifactScorer)
and AST metrics, enforcing anti-score-gaming caps and UQI scope separation.
Quality (UniReview) is strictly separate from Correctness (UniVerify).
"""

from __future__ import annotations

import ast
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from pydantic import BaseModel, Field

from univerify.analysis.orchestrator import LayeredStaticAnalyzer
from univerify.artifact_scorer import DeterministicArtifactScorer
from univerify.invariants import strip_code_comments

DIMENSION_WEIGHTS: Dict[str, float] = {
    "correctness_logic": 0.15,
    "architecture_design": 0.15,
    "security": 0.15,
    "reliability_error_handling": 0.10,
    "maintainability_readability": 0.10,
    "performance_efficiency": 0.10,
    "testability_coverage": 0.10,
    "type_safety_standards": 0.05,
    "dependency_resource_mgmt": 0.05,
    "documentation_contracts": 0.05,
}

SUPPORTED_EXTENSIONS = {".py", ".kt", ".java", ".ts", ".tsx", ".js"}
IGNORE_DIRS = {
    ".git",
    ".gradle",
    "build",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".venv",
    "venv",
    ".unigov",
    "dist",
}


class UniReviewFinding(BaseModel):
    rule_id: str
    dimension: str
    severity: str  # CRITICAL | HIGH | MEDIUM | LOW
    file_path: str
    line: Optional[int] = None
    message: str
    remediation_hint: str = ""
    source: str = "unireview"  # univerify | unireview-ast | unireview-heuristic


class UniReviewFileReport(BaseModel):
    file_path: str
    language: str
    overall_score: float
    dimension_scores: Dict[str, float]
    findings: List[UniReviewFinding] = Field(default_factory=list)
    caps_triggered: List[str] = Field(default_factory=list)
    evidence_coverage: float = 1.0
    review_confidence: float = 1.0
    limitations: List[str] = Field(default_factory=list)
    improvement_plan: List[str] = Field(default_factory=list)
    stop_recommended: bool = False


class PackageUQI(BaseModel):
    package_name: str
    files_count: int
    uqi_score: float
    min_file_score: float
    max_file_score: float
    critical_findings: int = 0


class UniReviewRepoReport(BaseModel):
    repo_root: str
    repository_uqi: float
    files_reviewed: int
    has_tests: bool
    package_uqi: List[PackageUQI] = Field(default_factory=list)
    file_reports: List[UniReviewFileReport] = Field(default_factory=list)
    limitations: List[str] = Field(default_factory=list)
    stop_recommended: bool = False


def _clamp(score: float, low: float = 1.0, high: float = 10.0) -> float:
    return round(max(low, min(high, score)), 2)


def _max_nesting_depth(node: ast.AST, depth: int = 0) -> int:
    branch_types = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With, ast.AsyncWith)
    cur = depth + 1 if isinstance(node, branch_types) else depth
    best = cur
    for child in ast.iter_child_nodes(node):
        best = max(best, _max_nesting_depth(child, cur))
    return best


def _check_fn_metrics(
    fn: ast.FunctionDef | ast.AsyncFunctionDef,
    rel_path: str,
    deductions: Dict[str, float],
    findings: List[UniReviewFinding],
) -> Tuple[int, int]:
    fn_len = (getattr(fn, "end_lineno", fn.lineno) - fn.lineno) + 1
    nesting = _max_nesting_depth(fn)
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


def _inspect_python_ast(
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


_SUPPRESSION_MARKERS = (
    ("@" + "Suppress(", False),
    ("@" + "SuppressLint(", False),
    ("# type:" + " ignore", True),
    ("@" + "ts-ignore", True),
    ("eslint" + "-disable", True),
)


def _collect_shortcut_findings(
    code_text: str, ext: str, rel_path: str, dims: Dict[str, float], findings: List[UniReviewFinding]
) -> bool:
    stripped = strip_code_comments(code_text, ext=ext)
    found = False
    for marker, check_raw in _SUPPRESSION_MARKERS:
        haystack = code_text if check_raw else stripped
        if marker in haystack:
            found = True
            dims["type_safety_standards"] = _clamp(dims["type_safety_standards"] - 4.0)
            dims["security"] = _clamp(dims["security"] - 2.0)
            findings.append(
                UniReviewFinding(
                    rule_id="LAW-000",
                    dimension="type_safety_standards",
                    severity="CRITICAL",
                    file_path=rel_path,
                    line=1,
                    message=f"Forbidden suppression shortcut '{marker}' detected.",
                    remediation_hint=f"Remove '{marker}' and fix underlying issue.",
                    source="univerify",
                )
            )
    return found


def _finalize_score(
    dims: Dict[str, float],
    findings: List[UniReviewFinding],
    caps: List[str],
    *,
    parse_ok: bool,
    has_critical_security: bool,
    has_law_000: bool,
    effective_has_tests: bool,
) -> Tuple[float, bool]:
    overall = sum(dims[k] * w for k, w in DIMENSION_WEIGHTS.items())
    if not parse_ok:
        dims["correctness_logic"] = min(dims["correctness_logic"], 2.0)
        overall = min(overall, 4.5)
        caps.append("SYNTAX_FAILURE_CAP_4.5")
    if has_critical_security or has_law_000:
        overall = min(overall, 4.0)
        caps.append("CRITICAL_SECURITY_OR_LAW000_CAP_4.0")
    elif any(f.severity == "HIGH" for f in findings):
        overall = min(overall, 7.5)
        caps.append("HIGH_SEVERITY_CAP_7.5")
    if not effective_has_tests:
        overall = min(overall, 8.0)
    overall = _clamp(overall)
    stop_ok = overall >= 9.5 and not any(f.severity in ("CRITICAL", "HIGH") for f in findings)
    return overall, stop_ok


def _map_univerify_findings(
    uv_report, rel_path: str, dims: Dict[str, float], findings: List[UniReviewFinding]
) -> Tuple[bool, bool]:
    has_critical_security = False
    has_law_000 = False
    for uf in uv_report.findings:
        sev = uf.severity.upper()
        dim = "security" if "SEC" in uf.rule_id or "LAW" in uf.rule_id else "correctness_logic"
        has_critical_security = has_critical_security or (sev == "CRITICAL" and dim == "security")
        has_law_000 = has_law_000 or ("LAW" in uf.rule_id)
        dims[dim] = _clamp(dims[dim] - (4.0 if sev == "CRITICAL" else 2.0))
        findings.append(
            UniReviewFinding(
                rule_id=uf.rule_id,
                dimension=dim,
                severity=sev,
                file_path=rel_path,
                line=uf.line_start,
                message=f"{uf.rule_name}: {uf.evidence}".strip(": "),
                remediation_hint="Resolve UniVerify static finding at its architectural root.",
                source="univerify",
            )
        )
    return has_critical_security, has_law_000


class UniReviewEngine:
    """
    UniForge Code Intelligence & Quality Review Engine (UR-01..UR-03).
    Consumes UniVerify LayeredStaticAnalyzer & DeterministicArtifactScorer.
    """

    def __init__(self, *, static_analyzer: Optional[LayeredStaticAnalyzer] = None) -> None:
        self._analyzer = static_analyzer or LayeredStaticAnalyzer()

    def review_file(
        self,
        file_path: Path,
        *,
        repo_root: Optional[Path] = None,
        has_tests: Optional[bool] = None,
    ) -> UniReviewFileReport:
        """Audit a single source file across 10 weighted dimensions."""
        target = file_path.resolve()
        root = repo_root.resolve() if repo_root else target.parent
        try:
            rel_path = str(target.relative_to(root)).replace("\\", "/")
        except ValueError:
            rel_path = target.name

        ext = target.suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            return UniReviewFileReport(
                file_path=rel_path,
                language="unsupported",
                overall_score=5.0,
                dimension_scores={k: 5.0 for k in DIMENSION_WEIGHTS},
                caps_triggered=["UNSUPPORTED_LANGUAGE"],
                evidence_coverage=0.0,
                review_confidence=0.2,
                limitations=[f"Extension '{ext}' is outside UniReview supported languages."],
                improvement_plan=["Review manually or add language adapter before scoring."],
            )

        code_text = target.read_text(encoding="utf-8", errors="ignore")
        if not code_text.strip():
            return UniReviewFileReport(
                file_path=rel_path,
                language=ext.lstrip("."),
                overall_score=1.0,
                dimension_scores={k: 1.0 for k in DIMENSION_WEIGHTS},
                caps_triggered=["EMPTY_FILE"],
                improvement_plan=["Remove dead empty file or implement module."],
            )

        return self._score_nonempty_file(target, rel_path, ext, code_text, has_tests=has_tests)

    def _score_nonempty_file(
        self, target: Path, rel_path: str, ext: str, code_text: str, *, has_tests: Optional[bool]
    ) -> UniReviewFileReport:
        uv_report = self._analyzer.analyze(code_text, filename=str(target))
        artifact_score = DeterministicArtifactScorer.score_code_artifact(code_text, filename=target.name)
        dims: Dict[str, float] = {k: 10.0 for k in DIMENSION_WEIGHTS}
        findings: List[UniReviewFinding] = []
        caps: List[str] = []
        limitations: List[str] = []
        plan: List[str] = []

        has_law_000 = _collect_shortcut_findings(code_text, ext, rel_path, dims, findings)
        has_crit_sec, uv_law = _map_univerify_findings(uv_report, rel_path, dims, findings)
        has_law_000 = has_law_000 or uv_law

        parse_ok = True
        evidence_cov = 1.0
        if ext == ".py":
            deductions, ast_findings, ast_hints, parse_ok = _inspect_python_ast(code_text, rel_path)
            for d_key, pen in deductions.items():
                dims[d_key] = _clamp(dims[d_key] - pen)
            findings.extend(ast_findings)
            plan.extend(ast_hints)
        elif getattr(uv_report, "degraded", False):
            evidence_cov = 0.5
            limitations.append(f"Parser '{uv_report.parser_used}' ran in degraded/lexical mode.")

        if not artifact_score.is_sound:
            dims["correctness_logic"] = min(dims["correctness_logic"], round(artifact_score.total_score * 10.0, 2))
            plan.extend(r for r in artifact_score.failure_reasons if r not in plan)

        limitations.append("Performance dimension reflects static anti-patterns only (no runtime profiler attached).")
        dims["performance_efficiency"] = min(dims["performance_efficiency"], 9.0)
        effective_has_tests = (
            has_tests if has_tests is not None else ("/test" in f"/{rel_path.lower()}" or rel_path.lower().startswith("test"))
        )
        if not effective_has_tests:
            dims["testability_coverage"] = min(dims["testability_coverage"], 3.0)
            caps.append("NO_TESTS_CAP_8.0")
            plan.append("Add automated unit tests covering this module.")

        overall, stop_ok = _finalize_score(
            dims, findings, caps,
            parse_ok=parse_ok,
            has_critical_security=has_crit_sec,
            has_law_000=has_law_000,
            effective_has_tests=effective_has_tests,
        )
        confidence = round(max(0.2, min(1.0, evidence_cov * (0.95 if ext == ".py" else 0.85))), 2)
        return UniReviewFileReport(
            file_path=rel_path,
            language=uv_report.language or ext.lstrip("."),
            overall_score=overall,
            dimension_scores={k: round(v, 2) for k, v in dims.items()},
            findings=findings,
            caps_triggered=caps,
            evidence_coverage=evidence_cov,
            review_confidence=confidence,
            limitations=limitations,
            improvement_plan=plan[:8],
            stop_recommended=stop_ok,
        )

    def review_repo(self, repo_root: Path) -> UniReviewRepoReport:
        root = repo_root.resolve()
        code_files: List[Path] = []
        for p in sorted(root.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in SUPPORTED_EXTENSIONS:
                continue
            if set(p.relative_to(root).parts) & IGNORE_DIRS:
                continue
            code_files.append(p)

        has_tests = any(
            "/test" in f"/{str(f.relative_to(root)).replace(chr(92), '/').lower()}"
            or str(f.relative_to(root)).lower().startswith("test")
            for f in code_files
        )

        file_reports = [self.review_file(f, repo_root=root, has_tests=has_tests) for f in code_files]
        if not file_reports:
            return UniReviewRepoReport(
                repo_root=str(root),
                repository_uqi=1.0,
                files_reviewed=0,
                has_tests=has_tests,
                limitations=["No supported source files found."],
            )

        by_pkg: Dict[str, List[UniReviewFileReport]] = defaultdict(list)
        for rep in file_reports:
            parts = Path(rep.file_path).parts
            if len(parts) >= 3:
                pkg = "/".join(parts[:2])
            elif len(parts) == 2:
                pkg = parts[0]
            else:
                pkg = "(root)"
            by_pkg[pkg].append(rep)

        pkg_uqi: List[PackageUQI] = []
        for pkg_name, reps in sorted(by_pkg.items()):
            scores = [r.overall_score for r in reps]
            crit_cnt = sum(1 for r in reps for f in r.findings if f.severity == "CRITICAL")
            pkg_uqi.append(
                PackageUQI(
                    package_name=pkg_name,
                    files_count=len(reps),
                    uqi_score=round(sum(scores) / len(scores), 2),
                    min_file_score=min(scores),
                    max_file_score=max(scores),
                    critical_findings=crit_cnt,
                )
            )

        repo_uqi = round(sum(r.overall_score for r in file_reports) / len(file_reports), 2)
        if not has_tests:
            repo_uqi = min(repo_uqi, 8.0)

        any_crit = any(f.severity in ("CRITICAL", "HIGH") for r in file_reports for f in r.findings)
        return UniReviewRepoReport(
            repo_root=str(root),
            repository_uqi=repo_uqi,
            files_reviewed=len(file_reports),
            has_tests=has_tests,
            package_uqi=pkg_uqi,
            file_reports=file_reports,
            limitations=["Repository UQI aggregates file-level deterministic quality scores."],
            stop_recommended=(repo_uqi >= 9.5 and not any_crit),
        )
