from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from unimemory.engine import UniMemoryEngine
from unimemory.graph_intelligence.contracts import ProjectionScope, ScopeKind
from unimemory.graph_intelligence.projection.builder import GraphProjectionBuilder
from unimemory.project_intelligence.registry import ProjectRegistry
from unimemory.graph_intelligence.projection.snapshot import GraphSnapshotStore


def test_snapshot_store_publish_load_and_republish_are_idempotent(tmp_path: Path) -> None:
    db_path = tmp_path / "source.db"
    with UniMemoryEngine(db_path=db_path) as engine:
        engine.store_fact("UniMemory", "USES", "SQLite")

    first = GraphProjectionBuilder.build_global(db_path)
    second = GraphProjectionBuilder.build_global(db_path)
    store = GraphSnapshotStore(tmp_path / "derived")

    published = store.publish(first)
    republished = store.publish(second)
    loaded = store.load(first.manifest.snapshot_id)

    assert published == republished
    assert loaded.manifest.snapshot_id == first.manifest.snapshot_id
    assert loaded.manifest.content_digest == first.manifest.content_digest
    assert len(store.list_snapshots()) == 1


def test_snapshot_store_rejects_corrupted_artifact(tmp_path: Path) -> None:
    db_path = tmp_path / "source.db"
    with UniMemoryEngine(db_path=db_path) as engine:
        engine.store_fact("A", "LINKS_TO", "B")

    projection = GraphProjectionBuilder.build_global(db_path)
    store = GraphSnapshotStore(tmp_path / "derived")
    path = store.publish(projection)
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["manifest"]["content_digest"] = "0" * 64
    path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ValidationError):
        store.load(projection.manifest.snapshot_id)


def test_snapshot_prune_is_confined_to_selected_scope(tmp_path: Path) -> None:
    storage = tmp_path / "storage"
    writer = ProjectRegistry(storage)
    writer.register_project("alpha", tmp_path / "alpha-root")
    writer.register_project("beta", tmp_path / "beta-root")

    with writer.open_project_engine("alpha") as engine:
        engine.store_fact("Alpha", "VERSION", "1")
    with writer.open_project_engine("beta") as engine:
        engine.store_fact("Beta", "VERSION", "1")

    reader = ProjectRegistry(storage, read_only=True)
    alpha_scope = ProjectionScope(kind=ScopeKind.PROJECT, project_id="alpha")
    beta_scope = ProjectionScope(kind=ScopeKind.PROJECT, project_id="beta")
    alpha_first = GraphProjectionBuilder.build_project(reader, "alpha")

    with writer.open_project_engine("alpha") as engine:
        engine.store_fact("Alpha", "VERSION", "2")
    alpha_second = GraphProjectionBuilder.build_project(reader, "alpha")
    beta_projection = GraphProjectionBuilder.build_project(reader, "beta")

    store = GraphSnapshotStore(tmp_path / "derived")
    store.publish(alpha_first)
    store.publish(alpha_second)
    store.publish(beta_projection)

    removed = store.prune(scope=alpha_scope, keep_latest=1)
    remaining = store.list_snapshots()

    assert len(removed) == 1
    assert len([item for item in remaining if item.manifest.scope == alpha_scope]) == 1
    assert len([item for item in remaining if item.manifest.scope == beta_scope]) == 1


def test_snapshot_store_rejects_symlinked_artifacts(tmp_path: Path) -> None:
    db_path = tmp_path / "source.db"
    with UniMemoryEngine(db_path=db_path) as engine:
        engine.store_fact("A", "LINKS_TO", "B")

    projection = GraphProjectionBuilder.build_global(db_path)
    store = GraphSnapshotStore(tmp_path / "derived")
    path = store.publish(projection)
    external = tmp_path / "outside.json"
    external.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    path.unlink()
    path.symlink_to(external)

    with pytest.raises(PermissionError, match="symlinked graph snapshot"):
        store.load(projection.manifest.snapshot_id)
    with pytest.raises(PermissionError, match="publish over a symlinked"):
        store.publish(projection)
