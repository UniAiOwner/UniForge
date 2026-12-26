"""Unit tests for UniForge MultiRepoSynthesizer."""

from __future__ import annotations

import json
from pathlib import Path

from uniforge.synthesizer import MultiRepoSynthesizer


def test_synthesizer_analyzes_and_deduplicates_ast_clones(tmp_path: Path) -> None:
    repo_a = tmp_path / "repo_a"
    repo_b = tmp_path / "repo_b"
    repo_a.mkdir()
    repo_b.mkdir()

    (repo_a / "calc.py").write_text(
        "def add(a: int, b: int) -> int:\n    return a + b\n",
        encoding="utf-8",
    )
    (repo_b / "calc_copy.py").write_text(
        "def add(a: int, b: int) -> int:\n    return a + b\n",
        encoding="utf-8",
    )

    synth = MultiRepoSynthesizer({"repo_a": str(repo_a), "repo_b": str(repo_b)}, str(tmp_path / "target"))
    summary = synth.scan_and_analyze()
    assert summary["total_files_analyzed"] == 2
    assert summary["redundant_duplicates_identified"] == 1

    out_json = tmp_path / "matrix.json"
    synth.export_matrix(str(out_json))
    data = json.loads(out_json.read_text(encoding="utf-8"))
    assert data["summary"]["total_files_analyzed"] == 2
