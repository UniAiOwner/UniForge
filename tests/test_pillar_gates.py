"""Automated enforcement of UniForge Pillar Qualification Gates (11 + N)."""

from __future__ import annotations

import ast
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PACKAGES_DIR = REPO_ROOT / "packages"
CI_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "monorepo-ci.yml"

# All pillars follow standard src/<pkg>/ + README.md layout
_LEGACY_FLAT_PACKAGES: set[str] = set()


def _iter_pillar_dirs() -> list[Path]:
    return sorted(
        p for p in PACKAGES_DIR.iterdir()
        if p.is_dir() and not p.name.startswith((".", "_"))
    )


def test_all_pillars_have_required_package_structure() -> None:
    pillars = _iter_pillar_dirs()
    assert len(pillars) >= 10, f"Expected >= 10 pillars, found {[p.name for p in pillars]}"

    for pkg_dir in pillars:
        assert (pkg_dir / "pyproject.toml").is_file(), f"{pkg_dir.name}: missing pyproject.toml"
        tests_dir = pkg_dir / "tests"
        assert tests_dir.is_dir(), f"{pkg_dir.name}: missing tests/ directory"
        assert list(tests_dir.rglob("test_*.py")), f"{pkg_dir.name}: no test_*.py files in tests/"

        if pkg_dir.name not in _LEGACY_FLAT_PACKAGES:
            assert (pkg_dir / "README.md").is_file(), f"{pkg_dir.name}: missing README.md"
            src_pkg = pkg_dir / "src" / pkg_dir.name
            assert src_pkg.is_dir(), f"{pkg_dir.name}: missing src/{pkg_dir.name}/"


def test_gate3_zero_uniforge_imports_in_pillar_sources() -> None:
    violations: list[str] = []
    for pkg_dir in _iter_pillar_dirs():
        src_root = pkg_dir / "src" if (pkg_dir / "src").is_dir() else pkg_dir
        for py_file in sorted(src_root.rglob("*.py")):
            rel = py_file.relative_to(REPO_ROOT)
            if "tests" in rel.parts or py_file.name.startswith("test_"):
                continue
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(rel))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name == "uniforge" or alias.name.startswith("uniforge."):
                            violations.append(f"{rel}:{node.lineno}: import {alias.name}")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    if node.module == "uniforge" or node.module.startswith("uniforge."):
                        violations.append(f"{rel}:{node.lineno}: from {node.module} import ...")
    assert not violations, "Gate 3 violation (uniforge import in pillar):\n" + "\n".join(violations)


def test_gate7_ci_workflow_discovers_all_pillars() -> None:
    text = CI_WORKFLOW.read_text(encoding="utf-8")
    uses_dynamic_install = "for pkg in packages/*" in text or "packages/*/" in text
    if uses_dynamic_install:
        assert "packages/*" in text
        return
    for pkg_dir in _iter_pillar_dirs():
        assert f"packages/{pkg_dir.name}" in text, f"{pkg_dir.name} missing from monorepo-ci.yml"


def _pillar_top_level_import_names(pkg_dir: Path) -> set[str]:
    names = {pkg_dir.name}
    src_dir = pkg_dir / "src"
    if src_dir.is_dir():
        for child in src_dir.iterdir():
            if child.is_dir() and not child.name.startswith((".", "_")):
                names.add(child.name)
    for child in pkg_dir.iterdir():
        if child.is_dir() and child.name not in {"src", "tests", "__pycache__"} and not child.name.startswith("."):
            names.add(child.name)
    return names


def test_minimum_pillar_size_and_public_symbols() -> None:
    for pkg_dir in _iter_pillar_dirs():
        src_root = pkg_dir / "src" if (pkg_dir / "src").is_dir() else pkg_dir
        loc = 0
        public_symbols: set[str] = set()
        for py_file in sorted(src_root.rglob("*.py")):
            rel = py_file.relative_to(REPO_ROOT)
            if "tests" in rel.parts or py_file.name.startswith("test_"):
                continue
            text = py_file.read_text(encoding="utf-8")
            loc += sum(1 for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#"))
            tree = ast.parse(text, filename=str(rel))
            for node in tree.body:
                if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
                    public_symbols.add(node.name)
        assert loc >= 150, f"{pkg_dir.name}: non-test LOC={loc} < 150 minimum"
        assert len(public_symbols) >= 2, f"{pkg_dir.name}: public symbols={len(public_symbols)} < 2 minimum"


# All 10 pillars strictly satisfy the <= 4 cross-pillar coupling cap.
_LEGACY_COUPLING_ALLOWLIST: dict[str, int] = {}


def test_maximum_cross_pillar_coupling() -> None:
    pillars = _iter_pillar_dirs()
    module_to_pillar: dict[str, str] = {}
    for p in pillars:
        for mod in _pillar_top_level_import_names(p):
            module_to_pillar[mod] = p.name

    for pkg_dir in pillars:
        src_root = pkg_dir / "src" if (pkg_dir / "src").is_dir() else pkg_dir
        imported_pillars: set[str] = set()
        for py_file in sorted(src_root.rglob("*.py")):
            rel = py_file.relative_to(REPO_ROOT)
            if "tests" in rel.parts or py_file.name.startswith("test_"):
                continue
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(rel))
            for node in ast.walk(tree):
                top_mod: str | None = None
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top_mod = alias.name.split(".", 1)[0]
                        target = module_to_pillar.get(top_mod)
                        if target and target != pkg_dir.name:
                            imported_pillars.add(target)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    top_mod = node.module.split(".", 1)[0]
                    target = module_to_pillar.get(top_mod)
                    if target and target != pkg_dir.name:
                        imported_pillars.add(target)
        max_allowed = _LEGACY_COUPLING_ALLOWLIST.get(pkg_dir.name, 4)
        assert len(imported_pillars) <= max_allowed, (
            f"{pkg_dir.name}: imports {len(imported_pillars)} other pillars {sorted(imported_pillars)} (> {max_allowed} max)"
        )
