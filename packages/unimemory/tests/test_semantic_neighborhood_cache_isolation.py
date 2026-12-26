from __future__ import annotations

from pathlib import Path

import pytest

from unimemory import semantic as semantic_module
from unimemory.db import init_db
from unimemory.semantic import SemanticGraphManager


def test_neighborhood_cache_is_partitioned_by_database_identity(
    tmp_path: Path, monkeypatch
) -> None:
    conn_a = init_db(tmp_path / "project-a.db")
    conn_b = init_db(tmp_path / "project-b.db")
    try:
        SemanticGraphManager(conn_a).add_fact("SharedSeed", "LINKS_TO", "ProjectAOnly")
        SemanticGraphManager(conn_b).add_fact("SharedSeed", "LINKS_TO", "ProjectBOnly")
        active = {"conn": conn_a}
        monkeypatch.setattr(semantic_module, "get_db_connection", lambda: active["conn"])
        manager = SemanticGraphManager()

        first = manager.get_local_neighborhood(["SharedSeed"])
        active["conn"] = conn_b
        second = manager.get_local_neighborhood(["SharedSeed"])

        assert first == [("SharedSeed", "ProjectAOnly", 1.0)]
        assert second == [("SharedSeed", "ProjectBOnly", 1.0)]
    finally:
        conn_a.close()
        conn_b.close()


def test_neighborhood_cache_invalidates_after_external_database_commit(tmp_path: Path) -> None:
    db_path = tmp_path / "shared.db"
    reader_conn = init_db(db_path)
    writer_conn = init_db(db_path)
    try:
        reader = SemanticGraphManager(reader_conn)
        writer = SemanticGraphManager(writer_conn)
        writer.add_fact("SharedSeed", "LINKS_TO", "FirstNode")
        assert reader.get_local_neighborhood(["SharedSeed"]) == [
            ("SharedSeed", "FirstNode", 1.0)
        ]

        writer.add_fact("SharedSeed", "LINKS_TO", "SecondNode")
        refreshed = reader.get_local_neighborhood(["SharedSeed"])

        assert set(refreshed) == {
            ("SharedSeed", "FirstNode", 1.0),
            ("SharedSeed", "SecondNode", 1.0),
        }
    finally:
        reader_conn.close()
        writer_conn.close()


def test_mutating_returned_neighborhood_does_not_poison_cache(tmp_path: Path) -> None:
    conn = init_db(tmp_path / "mutable-cache.db")
    try:
        manager = SemanticGraphManager(conn)
        manager.add_fact("SharedSeed", "LINKS_TO", "StableNode")

        first = manager.get_local_neighborhood(["SharedSeed"])
        first.clear()
        second = manager.get_local_neighborhood(["SharedSeed"])

        assert second == [("SharedSeed", "StableNode", 1.0)]
    finally:
        conn.close()



def test_neighborhood_cache_invalidates_when_default_connection_is_reopened(
    tmp_path: Path, monkeypatch
) -> None:
    db_path = tmp_path / "reopened.db"
    bootstrap = init_db(db_path)
    bootstrap.close()
    opened = []

    def open_reader():
        conn = init_db(db_path)
        opened.append(conn)
        return conn

    monkeypatch.setattr(semantic_module, "get_db_connection", open_reader)
    reader = SemanticGraphManager()
    writer_conn = init_db(db_path)
    try:
        writer = SemanticGraphManager(writer_conn)
        writer.add_fact("SharedSeed", "LINKS_TO", "FirstNode")
        assert reader.get_local_neighborhood(["SharedSeed"]) == [
            ("SharedSeed", "FirstNode", 1.0)
        ]

        writer.add_fact("SharedSeed", "LINKS_TO", "SecondNode")
        refreshed = reader.get_local_neighborhood(["SharedSeed"])

        assert set(refreshed) == {
            ("SharedSeed", "FirstNode", 1.0),
            ("SharedSeed", "SecondNode", 1.0),
        }
    finally:
        writer_conn.close()
        for conn in opened:
            conn.close()



def test_registry_scoped_semantic_manager_rejects_foreign_database(tmp_path: Path) -> None:
    from unimemory.project_intelligence.registry import ProjectRegistry

    registry = ProjectRegistry(tmp_path / "storage")
    project_root = tmp_path / "project-root"
    project_root.mkdir()
    registry.register_project("project-a", project_root)

    wrong_conn = init_db(tmp_path / "foreign.db")
    try:
        with registry.open_project_semantic_manager("project-a") as manager:
            assert manager.project_scope == "project-a"
            manager.add_fact("ScopedSeed", "LINKS_TO", "ProjectAOnly")
            assert manager.get_local_neighborhood(["ScopedSeed"]) == [
                ("ScopedSeed", "ProjectAOnly", 1.0)
            ]

            manager._conn = wrong_conn
            with pytest.raises(PermissionError, match="bound to a different database"):
                manager.get_local_neighborhood(["ScopedSeed"])
    finally:
        wrong_conn.close()



def test_registry_open_project_engine_binds_all_semantic_retrieval_managers(
    tmp_path: Path,
) -> None:
    from unimemory.project_intelligence.registry import ProjectRegistry

    registry = ProjectRegistry(tmp_path / "storage")
    project_root = tmp_path / "project-root"
    project_root.mkdir()
    registry.register_project("project-a", project_root)

    wrong_conn = init_db(tmp_path / "foreign-engine.db")
    engine = registry.open_project_engine("project-a")
    try:
        expected_path = registry.get_project_db_path("project-a").resolve()
        assert engine.semantic.project_scope == "project-a"
        assert engine.semantic._expected_database_path == expected_path
        assert engine.retriever.semantic_mgr.project_scope == "project-a"
        assert engine.retriever.semantic_mgr._expected_database_path == expected_path

        engine.semantic.add_fact("ScopedSeed", "LINKS_TO", "ProjectAOnly")
        assert engine.semantic.get_local_neighborhood(["ScopedSeed"]) == [
            ("ScopedSeed", "ProjectAOnly", 1.0)
        ]

        engine.semantic._conn = wrong_conn
        with pytest.raises(PermissionError, match="bound to a different database"):
            engine.semantic.get_local_neighborhood(["ScopedSeed"])

        engine.retriever.semantic_mgr._conn = wrong_conn
        with pytest.raises(PermissionError, match="bound to a different database"):
            engine.retriever.semantic_mgr.get_local_neighborhood(["ScopedSeed"])
    finally:
        engine.close()
        wrong_conn.close()


def test_project_scoped_engine_rejects_mismatched_expected_database_path(
    tmp_path: Path,
) -> None:
    from unimemory.engine import UniMemoryEngine

    actual_path = tmp_path / "project-a.db"
    wrong_path = tmp_path / "project-b.db"
    with pytest.raises(ValueError, match="must use its expected database path"):
        UniMemoryEngine(
            db_path=actual_path,
            project_scope="project-a",
            expected_database_path=wrong_path,
        )


def test_registry_rejects_symlinked_project_directory(tmp_path: Path) -> None:
    from unimemory.project_intelligence.registry import ProjectRegistry

    storage = tmp_path / "storage"
    registry = ProjectRegistry(storage)
    project_root = tmp_path / "project-root"
    project_root.mkdir()
    registry.register_project("project-a", project_root)

    project_dir = registry.projects_dir / "project-a"
    outside_dir = tmp_path / "outside-project"
    outside_dir.mkdir()
    outside_db = init_db(outside_dir / "intelligence.db")
    outside_db.close()

    import shutil

    shutil.rmtree(project_dir)
    project_dir.symlink_to(outside_dir, target_is_directory=True)

    with pytest.raises(PermissionError, match="outside its isolated scope"):
        registry.open_project_engine("project-a")


def test_registry_rejects_symlinked_project_database(tmp_path: Path) -> None:
    from unimemory.project_intelligence.registry import ProjectRegistry

    registry = ProjectRegistry(tmp_path / "storage")
    project_root = tmp_path / "project-root"
    project_root.mkdir()
    registry.register_project("project-a", project_root)

    database_path = registry.get_project_db_path("project-a")
    outside_db_path = tmp_path / "outside.db"
    outside_db = init_db(outside_db_path)
    outside_db.close()
    database_path.unlink()
    database_path.symlink_to(outside_db_path)

    with pytest.raises(PermissionError, match="outside its isolated scope"):
        registry.open_project_engine("project-a")


def test_registry_project_intelligence_factories_preserve_scope_binding(
    tmp_path: Path,
) -> None:
    from unimemory.project_intelligence.registry import ProjectRegistry

    registry = ProjectRegistry(tmp_path / "storage")
    project_root = tmp_path / "project-root"
    project_root.mkdir()
    registry.register_project("project-a", project_root)

    engine = registry.open_project_engine("project-a")
    wrong_conn = init_db(tmp_path / "foreign-project-intelligence.db")
    try:
        expected_path = registry.get_project_db_path("project-a").resolve()
        project_intelligence = engine.project_intelligence
        assert project_intelligence.project_scope == "project-a"
        assert project_intelligence.expected_database_path == expected_path

        reconciler = project_intelligence._new_reconciler(engine.conn)
        proposal_manager = project_intelligence._new_proposal_manager()
        for manager in (reconciler.semantic, proposal_manager.semantic):
            assert manager.project_scope == "project-a"
            assert manager._expected_database_path == expected_path
            manager._conn = wrong_conn
            with pytest.raises(PermissionError, match="bound to a different database"):
                manager.get_local_neighborhood(["ScopedSeed"])
    finally:
        engine.close()
        wrong_conn.close()


def test_neighborhood_cache_refreshes_after_wal_checkpoint(tmp_path: Path) -> None:
    db_path = tmp_path / "checkpoint.db"
    reader_conn = init_db(db_path)
    writer_conn = init_db(db_path)
    try:
        reader = SemanticGraphManager(reader_conn)
        writer = SemanticGraphManager(writer_conn)
        writer.add_fact("CheckpointSeed", "LINKS_TO", "BeforeCheckpoint")
        assert reader.get_local_neighborhood(["CheckpointSeed"]) == [
            ("CheckpointSeed", "BeforeCheckpoint", 1.0)
        ]

        writer.add_fact("CheckpointSeed", "LINKS_TO", "AfterCheckpoint")
        checkpoint = writer_conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        assert checkpoint is not None and int(checkpoint[0]) == 0

        assert set(reader.get_local_neighborhood(["CheckpointSeed"])) == {
            ("CheckpointSeed", "BeforeCheckpoint", 1.0),
            ("CheckpointSeed", "AfterCheckpoint", 1.0),
        }
    finally:
        reader_conn.close()
        writer_conn.close()


def test_neighborhood_cache_does_not_survive_database_file_replacement(
    tmp_path: Path, monkeypatch
) -> None:
    db_path = tmp_path / "replaceable.db"
    bootstrap = init_db(db_path)
    bootstrap.close()

    opened = []

    def open_database():
        conn = init_db(db_path)
        opened.append(conn)
        return conn

    monkeypatch.setattr(semantic_module, "get_db_connection", open_database)
    manager = SemanticGraphManager()

    original_writer = init_db(db_path)
    original_writer_manager = SemanticGraphManager(original_writer)
    original_writer_manager.add_fact("ReplacementSeed", "LINKS_TO", "OldDatabase")
    original_writer.close()
    assert manager.get_local_neighborhood(["ReplacementSeed"]) == [
        ("ReplacementSeed", "OldDatabase", 1.0)
    ]
    opened[-1].close()

    replacement_path = tmp_path / "replacement.db"
    replacement_writer = init_db(replacement_path)
    SemanticGraphManager(replacement_writer).add_fact(
        "ReplacementSeed", "LINKS_TO", "NewDatabase"
    )
    replacement_writer.close()

    for suffix in ("-wal", "-shm"):
        sidecar = Path(f"{db_path}{suffix}")
        if sidecar.exists():
            sidecar.unlink()
    db_path.unlink()
    replacement_path.replace(db_path)

    assert manager.get_local_neighborhood(["ReplacementSeed"]) == [
        ("ReplacementSeed", "NewDatabase", 1.0)
    ]
    opened[-1].close()


def test_project_intelligence_engine_rejects_foreign_database_connection(
    tmp_path: Path,
) -> None:
    from unimemory.project_intelligence.engine import ProjectIntelligenceEngine

    expected_path = tmp_path / "expected-project.db"
    expected_bootstrap = init_db(expected_path)
    expected_bootstrap.close()
    foreign_conn = init_db(tmp_path / "foreign-project.db")
    try:
        engine = ProjectIntelligenceEngine(
            foreign_conn,
            project_scope="project-a",
            expected_database_path=expected_path,
        )
        with pytest.raises(PermissionError, match="bound to a different database"):
            engine._get_conn()
    finally:
        foreign_conn.close()


def test_project_intelligence_engine_accepts_its_bound_database_connection(
    tmp_path: Path,
) -> None:
    from unimemory.project_intelligence.engine import ProjectIntelligenceEngine

    expected_path = tmp_path / "expected-project.db"
    conn = init_db(expected_path)
    try:
        engine = ProjectIntelligenceEngine(
            conn,
            project_scope="project-a",
            expected_database_path=expected_path,
        )
        assert engine._get_conn() is conn
    finally:
        conn.close()


def test_upis_event_adapter_rejects_foreign_project_event(tmp_path):
    from unimemory.models import UpisEventEnvelope
    from unimemory.project_intelligence.adapters import UniVerifyAdapter
    from unimemory.project_intelligence.registry import ProjectRegistry

    registry = ProjectRegistry(storage_root=tmp_path / ".uniforge")
    registry.register_project("project-a", tmp_path / "project-a")
    engine = registry.open_project_engine("project-a")
    try:
        adapter = UniVerifyAdapter(
            engine.conn,
            project_scope="project-a",
            expected_database_path=engine.db_path,
        )
        envelope = UpisEventEnvelope(
            event_id="evt-foreign",
            event_type="verify.passed",
            source_module="univerify",
            source_instance="test",
            project_id="project-b",
            occurred_at="2026-12-19T00:00:00+00:00",
            emitted_at="2026-12-19T00:00:00+00:00",
            idempotency_key="evt-foreign",
            payload={"verification_id": "v-1", "target": "T", "decision_status": "PASS"},
        )
        with pytest.raises(PermissionError, match="does not match adapter scope"):
            adapter.handle_event(envelope)
    finally:
        engine.close()


def test_upis_event_adapter_rejects_mismatched_database_binding(tmp_path):
    import sqlite3

    from unimemory.project_intelligence.adapters import UniVerifyAdapter

    actual = tmp_path / "actual.db"
    expected = tmp_path / "expected.db"
    conn = sqlite3.connect(actual)
    try:
        with pytest.raises(PermissionError, match="does not match its expected project database"):
            UniVerifyAdapter(
                conn,
                project_scope="project-a",
                expected_database_path=expected,
            )
    finally:
        conn.close()


def test_unigov_ingestion_rejects_foreign_intelligence_connection(tmp_path):
    import sqlite3

    from unimemory.project_intelligence.unigov_adapter import UniGovReadOnlyAdapter

    actual = tmp_path / "actual-intelligence.db"
    expected = tmp_path / "expected-intelligence.db"
    conn = sqlite3.connect(actual)
    try:
        adapter = UniGovReadOnlyAdapter()
        with pytest.raises(PermissionError, match="bound to a different database"):
            adapter.sync_into_project_intelligence(
                intelligence_conn=conn,
                project_root=tmp_path / "source-project",
                project_scope="project-a",
                expected_database_path=expected,
            )
    finally:
        conn.close()


def test_registry_bound_engine_defaults_and_enforces_project_scope(tmp_path):
    from unimemory.project_intelligence.registry import ProjectRegistry

    registry = ProjectRegistry(storage_root=tmp_path / ".uniforge")
    registry.register_project("project-a", tmp_path / "project-a")
    engine = registry.open_project_engine("project-a")
    try:
        engine.set_working("bound-key", {"ok": True})
        row = engine.conn.execute(
            "SELECT project_scope FROM working_context WHERE key = ?",
            ("bound-key",),
        ).fetchone()
        assert row["project_scope"] == "project-a"
        assert engine._resolve_project_scope(None) == "project-a"
        with pytest.raises(PermissionError, match="cannot access project_scope"):
            engine.recall("bound-key", project_scope="project-b")
        with pytest.raises(PermissionError, match="cannot access project_scope"):
            engine.get_project_state("project-b")
    finally:
        engine.close()


def test_registry_bound_engine_rejects_foreign_workspace_root(tmp_path):
    from unimemory.project_intelligence.registry import ProjectRegistry

    root_a = tmp_path / "project-a"
    root_b = tmp_path / "project-b"
    root_a.mkdir()
    root_b.mkdir()
    registry = ProjectRegistry(storage_root=tmp_path / ".uniforge")
    registry.register_project("project-a", root_a)
    engine = registry.open_project_engine("project-a")
    try:
        with pytest.raises(PermissionError, match="cannot operate on workspace"):
            engine.sync_project_knowledge(root_b, project_scope="project-a")
        with pytest.raises(PermissionError, match="cannot operate on workspace"):
            engine.sync_unigov_plan(root_b, project_scope="project-a")
        with pytest.raises(PermissionError, match="cannot record episode"):
            engine.record_episode(
                project="project-b",
                goal="foreign workspace",
                steps_taken=[],
                errors_encountered=[],
                root_cause_lesson="must be rejected",
            )
    finally:
        engine.close()
