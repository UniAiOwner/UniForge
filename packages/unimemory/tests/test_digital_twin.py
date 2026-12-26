"""Tests for UniMemory Project Digital Twin models and deterministic scanner."""

from __future__ import annotations

import ast
from pathlib import Path

from unimemory.digital_twin import (
    DigitalTwinScanner,
    EntityType,
    FreshnessState,
    ProjectDigitalTwin,
    RelationType,
    TwinEntity,
    is_freshness_verified,
    mark_files_stale,
)
from unimemory.objectgraph.compiler import compile_markdown_file


def test_enum_completeness() -> None:
    expected_entities = {
        "Project",
        "Repository",
        "Revision",
        "Module",
        "Package",
        "File",
        "Symbol",
        "Interface",
        "Dependency",
        "BuildTarget",
        "Test",
        "Requirement",
        "Decision",
        "Task",
        "Execution",
        "Evidence",
        "Finding",
        "Risk",
        "Skill",
        "Environment",
    }
    assert {e.value for e in EntityType} == expected_entities
    assert {r.value for r in RelationType} == {
        "DEPENDS_ON",
        "IMPLEMENTS",
        "VERIFIES",
        "MODIFIES",
        "SUPPORTS",
        "JUSTIFIES",
    }
    assert {f.value for f in FreshnessState} == {
        "CURRENT_RECONCILED",
        "CURRENT_PARTIAL",
        "STALE",
        "INCOMPLETE",
        "UNKNOWN",
    }


def test_unknown_is_never_treated_as_verified() -> None:
    assert FreshnessState.UNKNOWN.is_verified is False
    assert is_freshness_verified(FreshnessState.UNKNOWN) is False
    assert is_freshness_verified(FreshnessState.STALE) is False
    assert is_freshness_verified(FreshnessState.INCOMPLETE) is False
    assert is_freshness_verified(FreshnessState.CURRENT_PARTIAL) is False
    assert is_freshness_verified(FreshnessState.CURRENT_RECONCILED) is True

    twin = ProjectDigitalTwin(project_id="demo", root_path="/tmp/demo")
    assert twin.freshness == FreshnessState.UNKNOWN
    assert twin.is_verified() is False

    twin.entities["file:a.py"] = TwinEntity(
        entity_id="file:a.py",
        entity_type=EntityType.File,
        name="a.py",
        path="a.py",
        freshness=FreshnessState.UNKNOWN,
    )
    assert twin.is_entity_verified("file:a.py") is False
    assert twin.is_entity_verified("file:missing.py") is False


def test_deterministic_scan_and_incremental_reconciliation(tmp_path: Path) -> None:
    (tmp_path / "src").mkdir()
    (tmp_path / "tests").mkdir()
    (tmp_path / "src" / "app.py").write_text("def hello():\n    return 'world'\n", encoding="utf-8")
    (tmp_path / "tests" / "test_app.py").write_text("def test_hello():\n    assert True\n", encoding="utf-8")

    scanner1 = DigitalTwinScanner(tmp_path, project_id="sample")
    scanner2 = DigitalTwinScanner(tmp_path, project_id="sample")

    twin1 = scanner1.scan()
    twin2 = scanner2.scan()

    assert twin1.is_verified() is True
    assert twin1.snapshot_digest() == twin2.snapshot_digest()
    assert twin1.scan_count == 1
    assert twin1.last_delta is not None
    assert twin1.last_delta.added_files == ["src/app.py", "tests/test_app.py"]
    assert twin1.last_delta.deleted_files == []

    # Incremental unchanged scan
    twin_unchanged = scanner1.scan(previous_twin=twin1)
    assert twin_unchanged.scan_count == 2
    assert twin_unchanged.last_delta is not None
    assert twin_unchanged.last_delta.added_files == []
    assert twin_unchanged.last_delta.modified_files == []
    assert twin_unchanged.last_delta.deleted_files == []
    assert twin_unchanged.last_delta.unchanged_files == ["src/app.py", "tests/test_app.py"]

    # Modify one file, add one file, delete one file
    (tmp_path / "src" / "app.py").write_text("def hello():\n    return 'updated'\n", encoding="utf-8")
    (tmp_path / "src" / "extra.py").write_text("X = 1\n", encoding="utf-8")
    (tmp_path / "tests" / "test_app.py").unlink()

    twin_delta = scanner1.scan(previous_twin=twin_unchanged)
    assert twin_delta.scan_count == 3
    assert twin_delta.last_delta is not None
    assert twin_delta.last_delta.added_files == ["src/extra.py"]
    assert twin_delta.last_delta.modified_files == ["src/app.py"]
    assert twin_delta.last_delta.deleted_files == ["tests/test_app.py"]
    assert twin_delta.deleted_files == ["tests/test_app.py"]
    assert twin_delta.entities["file:tests/test_app.py"].deleted is True
    assert twin_delta.is_entity_verified("file:tests/test_app.py") is False
    assert "tests/test_app.py" not in twin_delta.file_hashes


def test_og_derived_compatibility_and_staleness(tmp_path: Path) -> None:
    md_path = tmp_path / "guide.md"
    md_path.write_text("# Guide\n\n## Intro\n\nHello world.\n", encoding="utf-8")
    og_path = tmp_path / "guide.og"
    compile_markdown_file(md_path, output_og_path=og_path, write_file=True)

    scanner = DigitalTwinScanner(tmp_path, project_id="og-demo")
    twin = scanner.scan()

    assert twin.is_verified() is True
    assert len(twin.og_compatibility) == 1
    compat = twin.og_compatibility[0]
    assert compat.compatible is True
    assert compat.freshness == FreshnessState.CURRENT_RECONCILED
    assert twin.entities["file:guide.og"].is_derived is True
    assert twin.entities["file:guide.og"].derived_from == "guide.md"
    assert len(twin.get_relations(source_id="file:guide.og", target_id="file:guide.md", relation_type=RelationType.SUPPORTS)) == 1

    # Modify canonical .md without recompiling .og -> .og becomes STALE
    md_path.write_text("# Guide\n\n## Intro\n\nChanged content.\n", encoding="utf-8")
    stale_twin = scanner.scan(previous_twin=twin)
    assert stale_twin.freshness == FreshnessState.STALE
    assert stale_twin.is_verified() is False
    assert stale_twin.og_compatibility[0].compatible is False
    assert stale_twin.og_compatibility[0].freshness == FreshnessState.STALE


def test_og_missing_source_hash_is_unknown_and_unverified(tmp_path: Path) -> None:
    (tmp_path / "doc.md").write_text("# Doc\n", encoding="utf-8")
    (tmp_path / "doc.og").write_text(
        "::meta\nversion: 1.0\ndoc_id: doc\nsource_path: doc.md\n\n::node[n1]\ntitle: N1\n",
        encoding="utf-8",
    )

    scanner = DigitalTwinScanner(tmp_path, project_id="og-unknown")
    twin = scanner.scan()
    assert twin.is_verified() is False
    assert twin.freshness == FreshnessState.CURRENT_PARTIAL
    assert twin.og_compatibility[0].freshness == FreshnessState.UNKNOWN
    assert twin.entities["file:doc.og"].is_verified is False


def test_mark_files_stale_and_no_uniforge_imports(tmp_path: Path) -> None:
    (tmp_path / "a.py").write_text("A = 1\n", encoding="utf-8")
    scanner = DigitalTwinScanner(tmp_path, project_id="stale-test")
    twin = scanner.scan()
    assert twin.is_verified() is True

    stale = mark_files_stale(twin, ["a.py"])
    assert stale.freshness == FreshnessState.STALE
    assert stale.is_verified() is False
    assert stale.is_entity_verified("file:a.py") is False

    # Verify strict acyclic DAG (no uniforge imports)
    pkg_dir = Path(__file__).resolve().parents[1] / "src" / "unimemory" / "digital_twin"
    for py_file in pkg_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("uniforge")
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert not node.module.startswith("uniforge")
