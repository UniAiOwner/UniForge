"""Unit tests for hierarchical README coverage and relative-link auditing."""

from __future__ import annotations

from pathlib import Path

from uniforge.docs_audit import audit_repository_docs, collect_required_readme_dirs


def test_docs_audit_detects_missing_and_broken_links(tmp_path: Path) -> None:
    (tmp_path / "src" / "demo" / "sub").mkdir(parents=True)
    (tmp_path / "src" / "demo" / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "src" / "demo" / "sub" / "mod.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "packages" / "p1" / "src" / "p1").mkdir(parents=True)
    (tmp_path / "packages" / "p1" / "src" / "p1" / "__init__.py").write_text("", encoding="utf-8")

    (tmp_path / "README.md").write_text("# Root\nSee [Missing](does_not_exist.md)\n", encoding="utf-8")

    report = audit_repository_docs(tmp_path)
    assert not report.ok
    assert "src/demo" in report.missing_readmes
    assert "src/demo/sub" in report.missing_readmes
    assert "packages/p1" in report.missing_readmes
    assert "packages/p1/src/p1" in report.missing_readmes
    assert len(report.broken_links) == 1
    assert report.broken_links[0].target == "does_not_exist.md"


def test_docs_audit_passes_when_complete_and_links_valid(tmp_path: Path) -> None:
    (tmp_path / "src" / "demo").mkdir(parents=True)
    (tmp_path / "src" / "demo" / "app.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "src" / "demo" / "README.md").write_text("# Demo\n", encoding="utf-8")
    (tmp_path / "README.md").write_text("# Root\n[Demo](src/demo/README.md)\n", encoding="utf-8")

    required = collect_required_readme_dirs(tmp_path)
    assert tmp_path.resolve() in required
    assert (tmp_path / "src" / "demo").resolve() in required

    report = audit_repository_docs(tmp_path)
    assert report.ok
    assert report.checked_directories == 2
    assert report.checked_readmes == 2
    assert report.missing_readmes == []
    assert report.broken_links == []


def test_workspace_pre_commit_hook_wires_docs_gate(tmp_path: Path) -> None:
    from uniforge.workspace import install_git_hooks

    (tmp_path / ".git").mkdir()
    assert install_git_hooks(tmp_path) is True
    pre_hook = tmp_path / ".git" / "hooks" / "pre-commit"
    content = pre_hook.read_text(encoding="utf-8")
    assert "uniforge evolve docs --strict" in content
