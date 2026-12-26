"""Tests for UniForge Rattle-grade self-awareness & `uniforge evolve` CLI."""

from __future__ import annotations

import json
from pathlib import Path
from typer.testing import CliRunner

from uniforge.cli import app
from uniforge.self_awareness import (
    generate_upgrade_suggestions,
    inspect_self_architecture,
    tarjan_scc_cycles,
)


def test_tarjan_scc_cycles_distinguishes_dag_from_cycle() -> None:
    dag = {"a": ["b"], "b": ["c"], "c": []}
    assert tarjan_scc_cycles(dag) == []

    cyclic = {"a": ["b"], "b": ["c"], "c": ["a"], "d": []}
    assert tarjan_scc_cycles(cyclic) == [["a", "b", "c"]]


def test_inspect_self_architecture_blast_radius_delta_and_exclusions(tmp_path: Path) -> None:
    (tmp_path / "src" / "demo").mkdir(parents=True)
    (tmp_path / "tests").mkdir(parents=True)
    (tmp_path / "_uncommitted_wip").mkdir(parents=True)

    (tmp_path / "src" / "demo" / "models.py").write_text("class Item:\n    pass\n", encoding="utf-8")
    (tmp_path / "src" / "demo" / "store.py").write_text("import demo.models\n", encoding="utf-8")
    (tmp_path / "src" / "demo" / "service.py").write_text("import demo.store\n", encoding="utf-8")
    (tmp_path / "src" / "demo" / "api.py").write_text("import demo.service\n", encoding="utf-8")
    (tmp_path / "src" / "demo" / "doctor.py").write_text("def check() -> bool:\n    return True\n", encoding="utf-8")
    (tmp_path / "tests" / "test_store.py").write_text("import demo.store\n", encoding="utf-8")
    # Must be excluded from self-awareness
    (tmp_path / "_uncommitted_wip" / "stale.py").write_text("x = 1\n", encoding="utf-8")

    snap1 = inspect_self_architecture(tmp_path, persist=True)
    by_name = {m.module_name: m for m in snap1.modules}
    assert "stale" not in by_name
    assert by_name["demo.models"].transitive_blast_radius == 3
    assert by_name["demo.models"].has_tests is False
    assert by_name["demo.store"].has_tests is True
    assert by_name["demo.doctor"].is_immutable_kernel is True
    assert snap1.untested_high_blast_count == 1
    assert set(snap1.delta.added) == set(by_name.keys())

    # Modify one module and add one module -> verify monotonic delta tracking
    (tmp_path / "src" / "demo" / "models.py").write_text("class Item:\n    id: int = 1\n", encoding="utf-8")
    (tmp_path / "src" / "demo" / "extra.py").write_text("def helper() -> int:\n    return 2\n", encoding="utf-8")

    snap2 = inspect_self_architecture(tmp_path, persist=True)
    assert snap2.delta.added == ["demo.extra"]
    assert snap2.delta.modified == ["demo.models"]
    assert snap2.delta.removed == []


def test_upgrade_suggestions_rank_cycles_blast_and_compactness(tmp_path: Path) -> None:
    (tmp_path / "src" / "pkg").mkdir(parents=True)
    (tmp_path / "src" / "pkg" / "alpha.py").write_text("import pkg.beta\n", encoding="utf-8")
    (tmp_path / "src" / "pkg" / "beta.py").write_text("import pkg.alpha\n", encoding="utf-8")
    (tmp_path / "src" / "pkg" / "big.py").write_text(
        "\n".join(f"x_{i} = {i}" for i in range(560)) + "\n",
        encoding="utf-8",
    )

    suggestions = generate_upgrade_suggestions(tmp_path)
    categories = {s.category for s in suggestions}
    assert "CYCLIC_DEPENDENCY" in categories
    assert "CODE_COMPACTNESS" in categories
    assert suggestions[0].priority == "CRITICAL"


def test_cli_evolve_awareness_suggest_and_list(tmp_path: Path) -> None:
    (tmp_path / "src" / "appmod").mkdir(parents=True)
    (tmp_path / "src" / "appmod" / "core.py").write_text("def ping() -> str:\n    return 'ok'\n", encoding="utf-8")

    runner = CliRunner()
    res_aw = runner.invoke(app, ["evolve", "awareness", "--repo", str(tmp_path), "--json"])
    assert res_aw.exit_code == 0, res_aw.output
    aw_data = json.loads(res_aw.stdout)
    assert aw_data["total_modules"] == 1
    assert (tmp_path / ".unigov" / "self_awareness.json").is_file()

    res_sug = runner.invoke(app, ["evolve", "suggest", "--repo", str(tmp_path), "--json"])
    assert res_sug.exit_code == 0, res_sug.output
    sug_data = json.loads(res_sug.stdout)
    assert sug_data["total_suggestions"] >= 1

    res_list = runner.invoke(app, ["evolve", "list", "--repo", str(tmp_path), "--json"])
    assert res_list.exit_code == 0, res_list.output
    assert json.loads(res_list.stdout) == []
