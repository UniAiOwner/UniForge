"""
UniReview — UniForge Code Intelligence & Quality Review Engine (UR-01..UR-03).

Measures engineering quality (1.0-10.0) across 10 weighted dimensions using
deterministic signals from UniVerify (LayeredStaticAnalyzer + DeterministicArtifactScorer)
and AST metrics, enforcing anti-score-gaming caps and UQI scope separation.
Quality (UniReview) is strictly separate from Correctness (UniVerify).
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from univerify.analysis.orchestrator import LayeredStaticAnalyzer
from univerify.artifact_scorer import DeterministicArtifactScorer

from unireview.ast_auditors import (
    collect_shortcut_findings,
    detect_unwired_permissions,
    extract_boundary_axioms,
    inspect_kotlin_source,
    inspect_python_ast,
    inspect_systems_or_proof_source,
)
from unireview.models import (
    DIMENSION_WEIGHTS,
    IGNORE_DIRS,
    SUPPORTED_EXTENSIONS,
    PackageUQI,
    UniReviewFileReport,
    UniReviewFinding,
    UniReviewRepoReport,
    clamp_score,
)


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
    overall = clamp_score(overall)
    stop_ok = overall >= 9.5 and not any(f.severity in ("CRITICAL", "HIGH") for f in findings)
    return overall, stop_ok


def _map_univerify_findings(
    uv_report: Any, rel_path: str, dims: Dict[str, float], findings: List[UniReviewFinding]
) -> Tuple[bool, bool]:
    has_critical_security = False
    has_law_000 = False
    for uf in uv_report.findings:
        sev = uf.severity.upper()
        dim = "security" if "SEC" in uf.rule_id or "LAW" in uf.rule_id else "correctness_logic"
        has_critical_security = has_critical_security or (sev == "CRITICAL" and dim == "security")
        has_law_000 = has_law_000 or ("LAW" in uf.rule_id)
        dims[dim] = clamp_score(dims[dim] - (4.0 if sev == "CRITICAL" else 2.0))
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
        repo_files: Optional[Dict[str, str]] = None,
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

        return self._score_nonempty_file(
            target, rel_path, ext, code_text, has_tests=has_tests, repo_files=repo_files
        )

    def _score_nonempty_file(
        self,
        target: Path,
        rel_path: str,
        ext: str,
        code_text: str,
        *,
        has_tests: Optional[bool],
        repo_files: Optional[Dict[str, str]] = None,
    ) -> UniReviewFileReport:
        uv_report = self._analyzer.analyze(code_text, filename=str(target))
        artifact_score = DeterministicArtifactScorer.score_code_artifact(code_text, filename=target.name)
        dims: Dict[str, float] = {k: 10.0 for k in DIMENSION_WEIGHTS}
        findings: List[UniReviewFinding] = []
        caps: List[str] = []
        limitations: List[str] = []
        plan: List[str] = []

        has_law_000 = collect_shortcut_findings(code_text, ext, rel_path, dims, findings)
        has_crit_sec, uv_law = _map_univerify_findings(uv_report, rel_path, dims, findings)
        has_law_000 = has_law_000 or uv_law

        parse_ok = True
        evidence_cov = 1.0
        if ext == ".py":
            deductions, ast_findings, ast_hints, parse_ok = inspect_python_ast(code_text, rel_path)
            for d_key, pen in deductions.items():
                dims[d_key] = clamp_score(dims[d_key] - pen)
            findings.extend(ast_findings)
            plan.extend(ast_hints)
        elif ext in {".kt", ".kts"}:
            kt_deductions, kt_findings, kt_hints = inspect_kotlin_source(
                code_text, rel_path, repo_files=repo_files
            )
            for d_key, pen in kt_deductions.items():
                dims[d_key] = clamp_score(dims[d_key] - pen)
            findings.extend(kt_findings)
            plan.extend(kt_hints)
        elif ext in {".rs", ".rt", ".antt"}:
            sys_deductions, sys_findings, sys_hints = inspect_systems_or_proof_source(code_text, ext, rel_path)
            for d_key, pen in sys_deductions.items():
                dims[d_key] = clamp_score(dims[d_key] - pen)
            findings.extend(sys_findings)
            plan.extend(sys_hints)
            evidence_cov = 0.85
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
        lang_map = {".rs": "rust", ".rt": "rattle", ".antt": "antt"}
        resolved_lang = lang_map.get(ext, uv_report.language or ext.lstrip("."))
        return UniReviewFileReport(
            file_path=rel_path,
            language=resolved_lang,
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
        """Audit all supported source files in a repository and aggregate UQI scores."""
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

        kt_repo_files: Dict[str, str] = {
            str(f.relative_to(root)).replace("\\", "/"): f.read_text(encoding="utf-8", errors="ignore")
            for f in code_files
            if f.suffix.lower() in {".kt", ".kts"}
        }
        file_reports = [
            self.review_file(f, repo_root=root, has_tests=has_tests, repo_files=kt_repo_files)
            for f in code_files
        ]
        unwired_perm_findings = detect_unwired_permissions(code_files, root)
        if unwired_perm_findings:
            rep_by_path = {rep.file_path: rep for rep in file_reports}
            for uf in unwired_perm_findings:
                target_rep = rep_by_path.get(uf.file_path)
                if target_rep is not None:
                    target_rep.findings.append(uf)
                    if "security" in target_rep.dimension_scores:
                        target_rep.dimension_scores["security"] = clamp_score(
                            target_rep.dimension_scores["security"] - 1.5
                        )
                    if uf.remediation_hint and uf.remediation_hint not in target_rep.improvement_plan:
                        target_rep.improvement_plan.append(uf.remediation_hint)
        boundary_axioms: List[Dict[str, Any]] = []
        for f in code_files:
            rel_p = str(f.relative_to(root)).replace("\\", "/")
            boundary_axioms.extend(extract_boundary_axioms(rel_p, f.read_text(encoding="utf-8", errors="ignore")))
        if not file_reports:
            return UniReviewRepoReport(
                repo_root=str(root),
                repository_uqi=1.0,
                files_reviewed=0,
                has_tests=has_tests,
                boundary_axioms=boundary_axioms,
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
            boundary_axioms=boundary_axioms,
            limitations=["Repository UQI aggregates file-level deterministic quality scores."],
            stop_recommended=(repo_uqi >= 9.5 and not any_crit),
        )


__all__ = [
    "DIMENSION_WEIGHTS",
    "IGNORE_DIRS",
    "PackageUQI",
    "SUPPORTED_EXTENSIONS",
    "UniReviewEngine",
    "UniReviewFileReport",
    "UniReviewFinding",
    "UniReviewRepoReport",
]
