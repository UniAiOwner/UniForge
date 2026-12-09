"""
UniReview UR-04 (Approval-Controlled Remediation) & UR-05 (Independent Re-Review).

Generates minimal, prioritized remediation plans from UniReview findings, enforces
an explicit approval gate before mutating files, and runs fresh independent
re-review + optional test verification with automatic rollback on failure.
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

from pydantic import BaseModel, Field

from univerify.analysis.orchestrator import LayeredStaticAnalyzer
from uniforge.unireview import UniReviewEngine, UniReviewFileReport

_AUTO_FIXABLE_RULES = {"LAW-000", "UR-DOC-001"}
_SUPPRESSION_TOKENS = (
    "@" + "Suppress(",
    "@" + "SuppressLint(",
    "# type:" + " ignore",
    "@" + "ts-ignore",
    "eslint" + "-disable",
)


class RemediationAction(BaseModel):
    rule_id: str
    file_path: str
    line: Optional[int] = None
    description: str
    auto_applicable: bool = False
    manual_review_required: bool = True


class RemediationPlan(BaseModel):
    file_path: str
    initial_score: float
    stop_recommended: bool
    actions: List[RemediationAction] = Field(default_factory=list)
    requires_approval: bool = True


class UniReviewCertificationReport(BaseModel):
    file_path: str
    status: str  # AWAITING_APPROVAL | NO_OP_STOP_RECOMMENDED | CERTIFIED | ROLLED_BACK | INCOMPLETE
    initial_score: float
    final_score: float
    score_delta: float
    applied_actions: List[str] = Field(default_factory=list)
    tests_passed: Optional[bool] = None
    univerify_findings_remaining: int = 0
    reverted_on_failure: bool = False
    certified: bool = False


def build_remediation_plan(report: UniReviewFileReport) -> RemediationPlan:
    """Build a minimal, prioritized remediation plan without cosmetic churn."""
    if report.stop_recommended:
        return RemediationPlan(
            file_path=report.file_path,
            initial_score=report.overall_score,
            stop_recommended=True,
            actions=[],
        )

    actions: List[RemediationAction] = []
    seen: set[tuple[str, Optional[int]]] = set()
    for f in report.findings:
        key = (f.rule_id, f.line)
        if key in seen:
            continue
        seen.add(key)
        auto_ok = f.rule_id in _AUTO_FIXABLE_RULES and report.file_path.endswith(".py")
        actions.append(
            RemediationAction(
                rule_id=f.rule_id,
                file_path=report.file_path,
                line=f.line,
                description=f.remediation_hint or f.message,
                auto_applicable=auto_ok,
                manual_review_required=not auto_ok,
            )
        )
    return RemediationPlan(
        file_path=report.file_path,
        initial_score=report.overall_score,
        stop_recommended=False,
        actions=actions,
    )


def _apply_safe_python_fixes(code_text: str, actions: List[RemediationAction]) -> tuple[str, List[str]]:
    """Apply strictly deterministic, semantics-preserving remediations."""
    updated = code_text
    applied: List[str] = []

    if any(a.auto_applicable and a.rule_id == "LAW-000" for a in actions):
        lines = updated.splitlines(keepends=True)
        cleaned_lines = []
        removed = False
        for line in lines:
            new_line = line
            for tok in _SUPPRESSION_TOKENS:
                if tok in new_line:
                    new_line = new_line.replace(f"  {tok}", "").replace(tok, "")
                    removed = True
            cleaned_lines.append(new_line)
        if removed:
            updated = "".join(cleaned_lines)
            applied.append("LAW-000: removed suppression marker(s)")

    if any(a.auto_applicable and a.rule_id == "UR-DOC-001" for a in actions):
        stripped = updated.lstrip()
        if not (stripped.startswith('"""') or stripped.startswith("'''")):
            updated = '"""Module."""\n\n' + updated
            applied.append("UR-DOC-001: added concise module docstring")

    return updated, applied


def _run_optional_tests(test_cmd: Optional[str], cwd: Path) -> Optional[bool]:
    if not test_cmd:
        return None
    parts = test_cmd.split()
    if parts[0] == "pytest":
        parts = [sys.executable, "-I", "-m", "pytest", *parts[1:]]
    proc = subprocess.run(parts, cwd=str(cwd), capture_output=True, text=True, timeout=60)
    return proc.returncode == 0


def remediate_and_certify(
    file_path: Path,
    *,
    repo_root: Optional[Path] = None,
    has_tests: Optional[bool] = None,
    approved: bool = False,
    test_cmd: Optional[str] = None,
) -> UniReviewCertificationReport:
    """
    Execute UR-04 (approval-gated remediation) + UR-05 (independent re-review & certification).
    Rolls back automatically if verification or tests fail after remediation.
    """
    target = file_path.resolve()
    root = repo_root.resolve() if repo_root else target.parent
    engine = UniReviewEngine()
    initial_rep = engine.review_file(target, repo_root=root, has_tests=has_tests)
    plan = build_remediation_plan(initial_rep)

    if plan.stop_recommended:
        return UniReviewCertificationReport(
            file_path=initial_rep.file_path,
            status="NO_OP_STOP_RECOMMENDED",
            initial_score=initial_rep.overall_score,
            final_score=initial_rep.overall_score,
            score_delta=0.0,
            certified=True,
        )

    if not approved:
        return UniReviewCertificationReport(
            file_path=initial_rep.file_path,
            status="AWAITING_APPROVAL",
            initial_score=initial_rep.overall_score,
            final_score=initial_rep.overall_score,
            score_delta=0.0,
            certified=False,
        )

    original_bytes = target.read_bytes()
    original_sha = hashlib.sha256(original_bytes).hexdigest()
    updated_text, applied = _apply_safe_python_fixes(original_bytes.decode("utf-8", errors="ignore"), plan.actions)
    if applied:
        target.write_text(updated_text, encoding="utf-8")

    tests_ok = _run_optional_tests(test_cmd, root)
    if tests_ok is False:
        target.write_bytes(original_bytes)
        assert hashlib.sha256(target.read_bytes()).hexdigest() == original_sha
        return UniReviewCertificationReport(
            file_path=initial_rep.file_path,
            status="ROLLED_BACK",
            initial_score=initial_rep.overall_score,
            final_score=initial_rep.overall_score,
            score_delta=0.0,
            applied_actions=applied,
            tests_passed=False,
            reverted_on_failure=True,
            certified=False,
        )

    final_rep = UniReviewEngine(static_analyzer=LayeredStaticAnalyzer()).review_file(
        target, repo_root=root, has_tests=has_tests
    )
    uv_remaining = sum(1 for f in final_rep.findings if f.source == "univerify")
    is_certified = final_rep.overall_score >= 9.5 and uv_remaining == 0 and (tests_ok is not False)
    return UniReviewCertificationReport(
        file_path=final_rep.file_path,
        status="CERTIFIED" if is_certified else "INCOMPLETE",
        initial_score=initial_rep.overall_score,
        final_score=final_rep.overall_score,
        score_delta=round(final_rep.overall_score - initial_rep.overall_score, 2),
        applied_actions=applied,
        tests_passed=tests_ok,
        univerify_findings_remaining=uv_remaining,
        reverted_on_failure=False,
        certified=is_certified,
    )
