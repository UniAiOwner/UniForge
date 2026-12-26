"""Deterministic hierarchical README coverage and relative-link auditor."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable, List, Set

from pydantic import BaseModel, Field

_IGNORED_DIR_NAMES = {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".venv", ".git"}
_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


class BrokenLink(BaseModel):
    readme_path: str
    target: str


class DocsAuditReport(BaseModel):
    repo_root: str
    checked_directories: int
    checked_readmes: int
    missing_readmes: List[str] = Field(default_factory=list)
    broken_links: List[BrokenLink] = Field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.missing_readmes and not self.broken_links


def _has_python_sources(directory: Path) -> bool:
    return any(p.is_file() and p.suffix == ".py" for p in directory.iterdir())


def _iter_source_dirs(base: Path) -> Iterable[Path]:
    if not base.is_dir():
        return
    for root in sorted(base.rglob("*")):
        if not root.is_dir():
            continue
        if any(part in _IGNORED_DIR_NAMES or part.endswith(".egg-info") for part in root.parts):
            continue
        if _has_python_sources(root):
            yield root
    if _has_python_sources(base):
        yield base


def collect_required_readme_dirs(repo_root: Path) -> List[Path]:
    """Return root, all pillar packages, and all Python source module/sub-module directories."""
    root = repo_root.resolve()
    required: Set[Path] = {root}

    packages_dir = root / "packages"
    if packages_dir.is_dir():
        for pkg in sorted(packages_dir.iterdir()):
            if pkg.is_dir() and not pkg.name.startswith("."):
                required.add(pkg)
                for src_dir in _iter_source_dirs(pkg / "src"):
                    required.add(src_dir)

    for src_dir in _iter_source_dirs(root / "src"):
        required.add(src_dir)

    return sorted(required)


def _find_broken_links(readme_path: Path, repo_root: Path) -> List[BrokenLink]:
    broken: List[BrokenLink] = []
    text = readme_path.read_text(encoding="utf-8", errors="ignore")
    for raw_target in _LINK_RE.findall(text):
        target = raw_target.strip().split(" ", 1)[0]
        if not target or target.startswith(("http://", "https://", "mailto:", "file://", "#")):
            continue
        rel_part = target.split("#", 1)[0]
        if not rel_part:
            continue
        resolved = (readme_path.parent / rel_part).resolve()
        if not resolved.exists():
            broken.append(
                BrokenLink(
                    readme_path=str(readme_path.relative_to(repo_root)),
                    target=raw_target,
                )
            )
    return broken


def audit_repository_docs(repo_root: Path) -> DocsAuditReport:
    """Audit hierarchical README coverage and relative Markdown link integrity."""
    root = repo_root.resolve()
    required_dirs = collect_required_readme_dirs(root)
    missing: List[str] = []
    existing_readmes: List[Path] = []

    for directory in required_dirs:
        readme = directory / "README.md"
        if readme.is_file():
            existing_readmes.append(readme)
        else:
            rel = "." if directory == root else str(directory.relative_to(root))
            missing.append(rel)

    broken: List[BrokenLink] = []
    for readme in existing_readmes:
        broken.extend(_find_broken_links(readme, root))

    return DocsAuditReport(
        repo_root=str(root),
        checked_directories=len(required_dirs),
        checked_readmes=len(existing_readmes),
        missing_readmes=missing,
        broken_links=broken,
    )
