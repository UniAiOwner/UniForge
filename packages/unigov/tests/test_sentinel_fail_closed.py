"""Adversarial fail-closed tests for UniGov sentinel (F-03)."""

from __future__ import annotations

from pathlib import Path

from unigov.sentinel import check_file_invariants


def test_sentinel_fails_closed_on_missing_file(tmp_path: Path) -> None:
    missing = tmp_path / "missing.py"
    violations = check_file_invariants(missing, "missing.py", workspace_root=tmp_path)
    assert len(violations) == 1
    assert violations[0].rule_id == "INSPECTION_FAILED"
    assert violations[0].severity == "CRITICAL"


def test_sentinel_fails_closed_on_symlink_escape(tmp_path: Path) -> None:
    outside = tmp_path / "outside.py"
    outside.write_text("print(1)\n", encoding="utf-8")
    ws = tmp_path / "ws"
    ws.mkdir()
    link = ws / "escape.py"
    link.symlink_to(outside)

    violations = check_file_invariants(link, "escape.py", workspace_root=ws)
    assert len(violations) == 1
    assert violations[0].rule_id == "INSPECTION_FAILED"
    assert violations[0].severity == "CRITICAL"


def test_sentinel_passes_clean_confined_file(tmp_path: Path) -> None:
    clean = tmp_path / "clean.py"
    clean.write_text("def ok() -> int:\n    return 1\n", encoding="utf-8")
    violations = check_file_invariants(clean, "clean.py", workspace_root=tmp_path)
    assert violations == []
