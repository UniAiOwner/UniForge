"""Backward-compatibility shim for `unireview.quality_review` with UniForge repo/Android hooks."""

from __future__ import annotations

from pathlib import Path
from typing import List

from unireview.quality_review import (
    QualityReviewEngine as _BaseQualityReviewEngine,
    QualityReviewReport,
    ReviewIssue,
    ReviewLoopResult,
)

__all__ = [
    "QualityReviewEngine",
    "QualityReviewReport",
    "ReviewIssue",
    "ReviewLoopResult",
]


def _uniforge_android_auditor(abs_root: Path) -> List[ReviewIssue]:
    from uniforge.android_engine import AndroidEngine

    issues: List[ReviewIssue] = []
    for v in AndroidEngine().check_compliance(abs_root).violations:
        if v.rule_id == "LAW-000":
            continue
        issues.append(
            ReviewIssue(
                rule_id=v.rule_id,
                severity=v.severity,
                penalty=1.5 if v.severity == "ERROR" else 0.5,
                file_path=v.file_path,
                message=v.message,
                auto_fixable=False,
            )
        )
    return issues


def _uniforge_repo_auditor(abs_root: Path) -> List[ReviewIssue]:
    from uniforge.repo_manager import GitHubRepoManager

    issues: List[ReviewIssue] = []
    for iss in GitHubRepoManager(abs_root).audit().issues:
        if iss.severity == "CRITICAL":
            issues.append(
                ReviewIssue(
                    rule_id=f"REPO-{iss.category}",
                    penalty=2.0,
                    file_path=iss.file_path,
                    message=iss.message,
                    auto_fixable=iss.category == "BUILD_BLOAT",
                )
            )
    return issues


def _uniforge_repo_hardener(repo_root: Path) -> bool:
    from uniforge.repo_manager import GitHubRepoManager

    GitHubRepoManager(repo_root).harden(fix_tracked=True)
    return True


class QualityReviewEngine(_BaseQualityReviewEngine):
    """UniForge-wired QualityReviewEngine preserving Android & GitHubRepoManager checks."""

    def __init__(self) -> None:
        super().__init__(
            android_auditor=_uniforge_android_auditor,
            repo_auditor=_uniforge_repo_auditor,
            repo_hardener=_uniforge_repo_hardener,
        )
