from pathlib import Path

import pytest

from unimemory.project_intelligence.registry import ProjectRegistry
from uniforge.memory_routing import open_project_memory_engine, sanitize_project_id


def test_project_memory_helper_opens_registry_bound_database(tmp_path: Path) -> None:
    project_root = tmp_path / "sample-project"
    project_root.mkdir()

    engine = open_project_memory_engine(project_root, register_if_missing=True)
    try:
        assert engine.db_path == (
            project_root / ".uniforge" / "projects" / "sample-project" / "intelligence.db"
        )
        assert engine.semantic.project_scope == "sample-project"
        assert engine.project_intelligence.expected_database_path == engine.db_path.resolve()
    finally:
        engine.close()


def test_project_memory_helper_rejects_project_id_bound_to_another_root(tmp_path: Path) -> None:
    root_a = tmp_path / "root-a"
    root_b = tmp_path / "root-b"
    root_a.mkdir()
    root_b.mkdir()
    registry = ProjectRegistry(storage_root=tmp_path / "registry")
    registry.register_project("shared-id", root_a)

    with pytest.raises(PermissionError, match="registered to"):
        open_project_memory_engine(
            root_b,
            "shared-id",
            project_registry=registry,
        )


def test_project_memory_helper_does_not_silently_register_missing_project(tmp_path: Path) -> None:
    root = tmp_path / "unregistered"
    root.mkdir()
    registry = ProjectRegistry(storage_root=tmp_path / "registry")

    with pytest.raises(PermissionError, match="refusing global UniMemory fallback"):
        open_project_memory_engine(
            root,
            "missing-project",
            project_registry=registry,
        )


def test_project_memory_helper_sanitizes_spaces_in_folder_name(tmp_path: Path) -> None:
    project_root = tmp_path / "UniCalculator V2"
    project_root.mkdir()

    assert sanitize_project_id("UniCalculator V2") == "UniCalculator-V2"
    assert sanitize_project_id("  ___My App!!  ") == "My-App"

    engine = open_project_memory_engine(project_root, register_if_missing=True)
    try:
        assert engine.db_path == (
            project_root / ".uniforge" / "projects" / "UniCalculator-V2" / "intelligence.db"
        )
        assert engine.semantic.project_scope == "UniCalculator-V2"
    finally:
        engine.close()
