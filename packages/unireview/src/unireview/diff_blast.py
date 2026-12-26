"""
CGRizz-inspired AST Call/Import Blast-Radius & Static Unsoundness Analyzer.
Computes transitive downstream dependents of changed files/symbols and flags
dynamic dispatch patterns (getattr, importlib, eval) where static graphs are unsound.
"""

from __future__ import annotations

import ast
import subprocess
from collections import deque
from pathlib import Path
from typing import Dict, List, Optional, Set

from pydantic import BaseModel, Field


_IGNORE_DIRS = {
    ".git",
    ".gradle",
    "build",
    "dist",
    "node_modules",
    "__pycache__",
    ".pytest_cache",
    ".venv",
    "venv",
    ".unigov",
}


class UnsoundnessWarning(BaseModel):
    file_path: str
    line_number: int = 1
    pattern: str
    message: str


class BlastRadiusReport(BaseModel):
    repo_root: str
    changed_files: List[str] = Field(default_factory=list)
    modified_symbols: List[str] = Field(default_factory=list)
    affected_dependents: List[str] = Field(default_factory=list)
    affected_tests: List[str] = Field(default_factory=list)
    unsoundness_warnings: List[UnsoundnessWarning] = Field(default_factory=list)

    @property
    def scoped_files(self) -> List[str]:
        """All changed files plus direct/transitive dependents (deduplicated, sorted)."""
        return sorted(set(self.changed_files) | set(self.affected_dependents))


def get_git_changed_files(repo_root: Path) -> List[str]:
    """Returns unstaged + staged changed relative file paths from git status/diff."""
    try:
        proc = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=str(repo_root),
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
        if proc.returncode != 0:
            return []
        changed: List[str] = []
        for raw in proc.stdout.splitlines():
            if len(raw) < 4:
                continue
            path_part = raw[3:].strip()
            if " -> " in path_part:
                path_part = path_part.split(" -> ", 1)[1].strip()
            if path_part and (repo_root / path_part).is_file():
                changed.append(path_part)
        return sorted(set(changed))
    except (OSError, subprocess.SubprocessError):
        return []


def _extract_defined_symbols(py_file: Path) -> Set[str]:
    """Extracts top-level function and class names from a Python file."""
    try:
        tree = ast.parse(py_file.read_text(encoding="utf-8", errors="ignore"), filename=str(py_file))
    except SyntaxError:
        return set()
    return {
        node.name
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and not node.name.startswith("_")
    }


def _detect_unsoundness(py_file: Path, rel_path: str) -> List[UnsoundnessWarning]:
    """Detects dynamic call/import patterns that static AST graphs cannot soundly trace."""
    try:
        tree = ast.parse(py_file.read_text(encoding="utf-8", errors="ignore"), filename=str(py_file))
    except SyntaxError:
        return []

    warnings: List[UnsoundnessWarning] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func_name: Optional[str] = None
            if isinstance(node.func, ast.Name):
                func_name = node.func.id
            elif isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                func_name = f"{node.func.value.id}.{node.func.attr}"

            if func_name in {"getattr", "eval", "exec", "__import__", "importlib.import_module"}:
                warnings.append(
                    UnsoundnessWarning(
                        file_path=rel_path,
                        line_number=getattr(node, "lineno", 1),
                        pattern=func_name,
                        message=(
                            f"Dynamic dispatch '{func_name}()' may hide runtime edges from static AST blast-radius."
                        ),
                    )
                )
    return warnings


def compute_blast_radius(
    repo_root: Path,
    changed_files: Optional[List[str]] = None,
) -> BlastRadiusReport:
    """Builds a lightweight AST module/symbol dependency graph and computes transitive blast radius."""
    root = repo_root.resolve()
    seeds = sorted(set(changed_files if changed_files is not None else get_git_changed_files(root)))

    all_py: Dict[str, Path] = {}
    for py_path in root.rglob("*.py"):
        if any(part in _IGNORE_DIRS for part in py_path.parts):
            continue
        rel = str(py_path.relative_to(root))
        all_py[rel] = py_path

    # Map module stems & symbol names to defining files
    stem_to_files: Dict[str, Set[str]] = {}
    modified_symbols: Set[str] = set()
    unsoundness: List[UnsoundnessWarning] = []

    for rel, path_obj in all_py.items():
        stem = path_obj.stem
        if stem != "__init__":
            stem_to_files.setdefault(stem, set()).add(rel)
        if rel in seeds:
            modified_symbols.update(_extract_defined_symbols(path_obj))
            unsoundness.extend(_detect_unsoundness(path_obj, rel))

    # Build reverse dependency edges: target_rel -> set(dependent_rel)
    reverse_edges: Dict[str, Set[str]] = {rel: set() for rel in all_py}
    for rel, path_obj in all_py.items():
        try:
            tree = ast.parse(path_obj.read_text(encoding="utf-8", errors="ignore"), filename=rel)
        except SyntaxError:
            continue
        referenced_stems: Set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    for part in alias.name.split("."):
                        referenced_stems.add(part)
            elif isinstance(node, ast.ImportFrom) and node.module:
                for part in node.module.split("."):
                    referenced_stems.add(part)
        for ref_stem in referenced_stems:
            for target_rel in stem_to_files.get(ref_stem, set()):
                if target_rel != rel:
                    reverse_edges.setdefault(target_rel, set()).add(rel)

    # BFS from changed seeds to find transitive dependents
    visited: Set[str] = set(seeds)
    queue: deque[str] = deque(seeds)
    dependents: Set[str] = set()

    while queue:
        curr = queue.popleft()
        for dep in reverse_edges.get(curr, set()):
            if dep not in visited:
                visited.add(dep)
                dependents.add(dep)
                queue.append(dep)

    affected_tests = sorted(
        f for f in (set(seeds) | dependents) if Path(f).name.startswith("test_") or "/tests/" in f or f.startswith("tests/")
    )

    return BlastRadiusReport(
        repo_root=str(root),
        changed_files=seeds,
        modified_symbols=sorted(modified_symbols),
        affected_dependents=sorted(dependents),
        affected_tests=affected_tests,
        unsoundness_warnings=unsoundness,
    )
