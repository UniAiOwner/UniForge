"""Tests for UniForge SpecArchitect (Principal Doc Designer Persona)."""

import json
from pathlib import Path
from typer.testing import CliRunner
from uniforge.cli import app
from uniforge.spec_architect import FileGraphBlueprint, FileNode, SpecArchitect
from uniforge.spec_architect_blueprints import build_python_cli_graph
from uniforge.spec_architect_models import SpecDirectoryReport
from uniforge.spec_architect_templates import render_python_cli_file


def test_spec_architect_rejects_shallow_and_accepts_deep_spec(tmp_path: Path):
    architect = SpecArchitect()

    shallow = tmp_path / "shallow.md"
    shallow.write_text("# Vision\n- Fast app\n- TODO: finish later\n", encoding="utf-8")
    res_shallow = architect.audit_spec_file(shallow, min_bytes=2048)
    assert res_shallow.passed is False
    assert res_shallow.has_placeholders is True
    assert len(res_shallow.gaps) >= 3

    deep = tmp_path / "deep_spec.md"
    body = (
        "# 15. Technical Architecture\n\n"
        "## Context & User Psychology\nDetailed context explaining offline reliability.\n\n"
        "## Exact Contracts\n```kotlin\ndata class Tx(val amountPaisa: Long)\n```\n\n"
        "| Edge Case | Recovery |\n|---|---|\n| Offline | Retry via WorkManager |\n\n"
        "## Acceptance Criteria\n- Unit test asserts 1999L paise.\n\n"
    ) + ("Detailed architectural contract notes and invariant verification. " * 60)
    deep.write_text(body, encoding="utf-8")
    res_deep = architect.audit_spec_file(deep, min_bytes=2048)
    assert res_deep.passed is True
    assert len(res_deep.gaps) == 0


def test_spec_cli_audit_json(tmp_path: Path):
    plan_dir = tmp_path / "Project Plan"
    plan_dir.mkdir()
    (plan_dir / "01_vision.md").write_text("# Tiny\nToo short.\n", encoding="utf-8")

    res = CliRunner().invoke(app, ["spec", "audit", str(plan_dir), "--min-kb", "2", "--json"])
    assert res.exit_code == 1
    data = json.loads(res.stdout)
    assert data["passed"] is False
    assert data["failed_docs"] == 1


def test_file_graph_dag_blocks_cycles_and_layer_violations(tmp_path: Path):
    from uniforge.spec_architect import FileGraphBlueprint, FileNode

    architect = SpecArchitect()
    clean_graph = architect.build_android_clean_graph("UniLedger")
    clean_audit = architect.audit_file_graph(clean_graph)
    assert clean_audit.passed is True
    assert clean_audit.total_files >= 30
    assert len(clean_audit.orphan_files) == 0
    assert len(clean_audit.build_waves) >= 5

    bad_graph = FileGraphBlueprint(
        project_name="BrokenApp",
        stack="android_compose_room",
        nodes=[
            FileNode(file_id="ui_home", path="ui/Home.kt", layer="presentation", responsibility="UI", depends_on=["dao_tx"]),
            FileNode(file_id="dao_tx", path="data/Dao.kt", layer="data", responsibility="DAO", depends_on=["ui_home"]),
            FileNode(file_id="orphan_helper", path="domain/Unused.kt", layer="domain", responsibility="Unused", depends_on=[]),
        ],
    )
    bad_audit = architect.audit_file_graph(bad_graph)
    assert bad_audit.passed is False
    assert len(bad_audit.layer_violations) >= 1
    assert len(bad_audit.cycles) >= 1
    assert len(bad_audit.orphan_files) == 1


def test_scaffold_graph_and_verify_wiring(tmp_path: Path):
    architect = SpecArchitect()
    py_graph = architect.build_python_cli_graph("SampleTool")
    assert architect.audit_file_graph(py_graph).passed is True

    created = architect.scaffold_graph_stubs(py_graph, tmp_path)
    assert len(created) == len(py_graph.nodes)

    ok_report = architect.verify_wiring(py_graph, tmp_path)
    assert ok_report.passed is True
    assert ok_report.existing_count == len(py_graph.nodes)

    # Inject forbidden domain -> data import
    model_file = tmp_path / "src" / "sampletool" / "models.py"
    model_file.write_text("from sampletool.data.db import x\n", encoding="utf-8")
    bad_report = architect.verify_wiring(py_graph, tmp_path)
    assert bad_report.passed is False
    assert len(bad_report.layer_import_violations) == 1


def test_strict_ast_detects_unwired_entrypoint_and_missing_exports(tmp_path: Path):
    architect = SpecArchitect()
    graph = FileGraphBlueprint(
        project_name="LedgerApp",
        stack="kotlin_android",
        nodes=[
            FileNode(
                file_id="nav_host",
                path="app/NavHost.kt",
                layer="presentation",
                responsibility="Nav graph",
                depends_on=[],
                wired_to=["main_activity"],
                exports=["UniLedgerNavHost"],
            ),
            FileNode(
                file_id="main_activity",
                path="app/MainActivity.kt",
                layer="app",
                responsibility="Entrypoint",
                depends_on=["nav_host"],
                wired_to=[],
                exports=["MainActivity"],
            ),
        ],
    )
    (tmp_path / "app").mkdir(parents=True)
    # NavHost missing export UniLedgerNavHost, MainActivity is a placeholder
    (tmp_path / "app" / "NavHost.kt").write_text("package com.app\nfun Other() {}\n", encoding="utf-8")
    (tmp_path / "app" / "MainActivity.kt").write_text("package com.app\nclass MainActivity {}\n", encoding="utf-8")

    strict_report = architect.verify_wiring(graph, tmp_path, strict_ast=True)
    assert strict_report.passed is False
    assert any("UniLedgerNavHost" in x for x in strict_report.missing_exports)
    assert any("MainActivity.kt" in x for x in strict_report.unwired_entrypoints)

    # Fix both
    (tmp_path / "app" / "NavHost.kt").write_text("package com.app\nfun UniLedgerNavHost() {}\n", encoding="utf-8")
    (tmp_path / "app" / "MainActivity.kt").write_text(
        "package com.app\nimport com.app.UniLedgerNavHost\nclass MainActivity { fun onCreate() { UniLedgerNavHost() } }\n",
        encoding="utf-8",
    )
    ok_report = architect.verify_wiring(graph, tmp_path, strict_ast=True)
    assert ok_report.passed is True


def test_audit_spec_file_strict_sections(tmp_path: Path):
    architect = SpecArchitect()
    spec = tmp_path / "PLAN.md"
    spec.write_text(
        "# Plan\n\n## Edge Cases\nOffline rollback.\n\n## Acceptance\nVerify test assert.\n\n```kotlin\nval x = 1L\n```\n"
        + ("detail " * 800),
        encoding="utf-8",
    )
    res = architect.audit_spec_file(spec, strict_sections=True)
    assert res.passed is False
    assert "Architecture" in res.missing_sections
    assert "Invariants" in res.missing_sections
    assert "Verification" in res.missing_sections


def test_spec_architect_submodules_direct_contract() -> None:
    graph = build_python_cli_graph("DirectSubmod")
    assert graph.stack == "python_cli"
    rendered = render_python_cli_file(graph.nodes[0], slug="directsubmod", project_name="DirectSubmod")
    assert "LedgerEntry" in rendered
    report = SpecDirectoryReport(plan_dir="/tmp", total_docs=0, passed_docs=0, failed_docs=0, passed=True)
    assert report.passed is True


